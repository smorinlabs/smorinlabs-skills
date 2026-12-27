"""Regression tests for session-chain mechanical fixes (P84 phase 1).

Built from a real stalled chain: finished agents that never exit kept every
build directory on disk until the volume filled, and a merge full of renames
was reviewed as 78 times its real size.
"""

from __future__ import annotations

import errno
import json
import os
import re
import shlex
import subprocess
from pathlib import Path
from typing import Any

import pytest

from test_session_chain import (
    CHAIN_CTL,
    SKILL_DIR,
    _git,
    _install_configurable_reviewers,
    _make_verdict_header,
    base_spec,
    chain_ctl,
    clean_env,
    make_base_shims,
    make_repo_with_origin,
    mark_worker_exited,
    run_cli,
)

HUGE_GIB = 1_000_000


class Chain:
    """A demo chain whose repository ignores `target/`, driven through the real CLI."""

    def __init__(self, tmp_path: Path, **spec_extra: Any) -> None:
        self.tmp = tmp_path
        self.repo, self.origin = make_repo_with_origin(tmp_path)
        (self.repo / ".gitignore").write_text(".env\n.pytest_cache/\n/target\n", encoding="utf-8")
        _git(self.repo, "commit", "-am", "ignore build output")
        _git(self.repo, "push", "origin", "main")
        self.bin_dir, self.rex_state = make_base_shims(tmp_path)
        self.env = clean_env(tmp_path, bin_dir=self.bin_dir)
        self.dir = tmp_path / "chain"
        spec = base_spec(self.repo, tmp_path / "wt", **spec_extra)
        code, out, err = self.cli("init", "--spec", "-", stdin_text=json.dumps(spec))
        assert code == 0, (out, err)

    def cli(self, verb: str, *args: str, cwd: Path | None = None, stdin_text: str | None = None, **env: str):
        return run_cli([verb, "--dir", str(self.dir), *args], env={**self.env, **env}, cwd=cwd or (self.dir if self.dir.exists() else self.tmp), stdin_text=stdin_text)

    def start(self) -> tuple[str, Path, dict[str, Any]]:
        code, out, err = self.cli("next", "--no-watch")
        assert code == 0, (out, err)
        assert self.cli("ack", "--link", out["link_id"], "--attempt", out["attempt_id"])[0] == 0
        return out["attempt_id"], Path(out["worktree"]), out

    def finish_first(self) -> tuple[Path, str, dict[str, Any]]:
        """Merge and complete P01 while its agent stays open at its prompt."""
        att, wt, out = self.start()
        (wt / "feat.py").write_text("OK = 1\n", encoding="utf-8")
        _git(wt, "add", "feat.py")
        _git(wt, "commit", "-m", "feat")
        _git(wt, "push", "origin", "HEAD:refs/heads/main")
        code, res, err = self.cli("complete", "--link", "P01", "--attempt", att, "--outcome", "merged")
        assert code == 0, (res, err)
        build = wt / "target" / "debug"
        build.mkdir(parents=True)
        (build / "app.bin").write_bytes(b"x" * 300_000)
        return wt, att, out

    def state(self) -> dict[str, Any]:
        return json.loads((self.dir / "chain.json").read_text())

    def set_execution(self, **values: Any) -> None:
        st = self.state()
        st["execution"].update(values)
        (self.dir / "chain.json").write_text(json.dumps(st, indent=2) + "\n")
        (self.dir / "chain.json").chmod(0o600)


def _only_skip(out: dict[str, Any]) -> dict[str, Any]:
    assert out["pruned"] == [] and len(out["skipped"]) == 1, out
    return out["skipped"][0]


# ── 1. build output is reclaimed without waiting for the agent to exit ────


def test_prune_reclaims_target_while_finished_agent_is_still_open(tmp_path: Path):
    ch = Chain(tmp_path)
    wt, _, _ = ch.finish_first()
    (wt / ".pytest_cache").mkdir()
    (wt / ".pytest_cache" / "keep").write_text("x")

    code, out, _ = ch.cli("prune")
    skip = _only_skip(out)
    assert code == 0 and skip["reason"].startswith("pane_not_exited")
    assert skip["reclaim"]["paths"] == ["target"]
    assert out["reclaimed_bytes"] == skip["reclaim"]["bytes"] >= 300_000

    # Only build output went: worktree, source, branch and other caches stay.
    assert not (wt / "target").exists()
    assert (wt / "feat.py").exists() and (wt / ".pytest_cache" / "keep").exists()
    assert "feat/p01" in _git(ch.repo, "branch", "--list", "feat/p01")
    assert ch.state()["links"][0]["worktree_pruned"] is False
    assert any(json.loads(ln)["verb"] == "reclaim" for ln in (ch.dir / "events.jsonl").read_text().splitlines())

    # Nothing left to do is reported as such, without another event.
    revision = ch.state()["revision"]
    _, again, _ = ch.cli("prune")
    assert again["reclaimed_bytes"] == 0 and ch.state()["revision"] == revision


def test_prune_reclaims_from_the_callers_own_finished_worktree(tmp_path: Path):
    ch = Chain(tmp_path)
    wt, _, _ = ch.finish_first()
    _, out, _ = ch.cli("prune", cwd=wt)
    assert _only_skip(out)["reason"] == "caller_cwd_inside_worktree"
    assert out["reclaimed_bytes"] > 0 and wt.exists() and not (wt / "target").exists()


def _new_commit(wt: Path, ch: Chain) -> None:
    (wt / "more.py").write_text("X = 1\n")
    _git(wt, "add", "more.py")
    _git(wt, "commit", "-m", "later work")


def _dirty(wt: Path, ch: Chain) -> None:
    (wt / "feat.py").write_text("OK = 2\n")


def _untracked(wt: Path, ch: Chain) -> None:
    (wt / "notes.txt").write_text("wip\n")


def _secret(wt: Path, ch: Chain) -> None:
    (wt / ".env").write_text("SECRET=1\n")


def _locked(wt: Path, ch: Chain) -> None:
    _git(ch.repo, "worktree", "lock", str(wt))


def _other_branch(wt: Path, ch: Chain) -> None:
    _git(wt, "checkout", "-b", "feat/reused")


@pytest.mark.parametrize("change", [_new_commit, _dirty, _untracked, _secret, _locked, _other_branch])
def test_reclaim_refuses_a_worktree_that_changed_after_completion(tmp_path: Path, change):
    ch = Chain(tmp_path)
    wt, _, _ = ch.finish_first()
    change(wt, ch)
    code, out, _ = ch.cli("prune")
    skip = _only_skip(out)
    assert code == 0 and out["reclaimed_bytes"] == 0 and skip["reclaim"]["refused"]
    assert (wt / "target" / "debug" / "app.bin").exists()


@pytest.mark.parametrize("above", [False, True])
def test_reclaim_refuses_when_rex_cannot_be_read(tmp_path: Path, above: bool):
    ch = Chain(tmp_path)
    wt, _, _ = ch.finish_first()
    _, out, _ = ch.cli("prune", FAKE_REX_MODE="fail", cwd=wt.parent if above else ch.dir)
    assert out["reclaimed_bytes"] == 0 and (wt / "target").exists()


def test_reclaim_never_follows_a_symlink_or_deletes_tracked_files(tmp_path: Path):
    ch = Chain(tmp_path)
    wt, _, _ = ch.finish_first()
    outside = tmp_path / "precious"
    outside.mkdir()
    (outside / "data").write_text("keep")
    (wt / "target" / "link").symlink_to(outside)
    ch.cli("prune")
    assert not (wt / "target").exists() and (outside / "data").read_text() == "keep"

    (wt / "target").symlink_to(outside)
    _, out, _ = ch.cli("prune")
    assert out["reclaimed_bytes"] == 0 and (outside / "data").exists() and (wt / "target").is_symlink()


def _assert_kept(ch: Chain, wt: Path, why: str) -> None:
    _, out, _ = ch.cli("prune")
    assert why in _only_skip(out)["reclaim"]["refused"] and out["reclaimed_bytes"] == 0
    assert (wt / "target" / "debug" / "app.bin").exists()
    assert not list(wt.parent.glob(".reclaim-*"))


@pytest.mark.parametrize("nested", ["clone", "worktree"])
def test_reclaim_keeps_a_target_that_contains_another_checkout(tmp_path: Path, nested: str):
    ch = Chain(tmp_path)
    wt, _, _ = ch.finish_first()
    inner = wt / "target" / "deep" / "scratch"
    if nested == "clone":
        _git(tmp_path, "clone", str(ch.origin), str(inner))
    else:
        _git(ch.repo, "worktree", "add", "--detach", str(inner))
    (inner / "wip.txt").write_text("unsaved work")
    _assert_kept(ch, wt, "contains a Git checkout")
    assert (inner / "wip.txt").read_text() == "unsaved work"


def test_reclaim_refuses_a_worktree_recreated_at_the_same_path(tmp_path: Path):
    ch = Chain(tmp_path)
    wt, _, _ = ch.finish_first()
    later = (wt / ".git").stat().st_mtime + 3600
    _git(ch.repo, "worktree", "remove", "--force", str(wt))
    _git(ch.repo, "worktree", "add", str(wt), "feat/p01")
    os.utime(wt / ".git", (later, later))
    (wt / "target" / "debug").mkdir(parents=True)
    (wt / "target" / "debug" / "app.bin").write_text("another chain's build")
    _assert_kept(ch, wt, "worktree_created_after_completion")


def test_reclaim_puts_target_back_if_the_worktree_changes_during_the_check(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    ch = Chain(tmp_path)
    wt, _, _ = ch.finish_first()
    _in_process(ch, monkeypatch)
    scan, calls = chain_ctl._scan_build_dir, []

    def change_after_first_scan(root: Path):
        calls.append(root)
        result = scan(root)
        if len(calls) == 1:
            (wt / "feat.py").write_text("EDITED = 1\n")
        return result

    monkeypatch.setattr(chain_ctl, "_scan_build_dir", change_after_first_scan)
    res = chain_ctl._prune_safe_worktrees(
        chain_ctl.ChainStore(ch.dir), caps=chain_ctl.load_sibling_capabilities(), close_tabs_if_auto=False
    )
    assert res["reclaimed_bytes"] == 0 and res["skipped"][0]["reclaim"]["refused"] == "worktree_not_clean"
    assert (wt / "target" / "debug" / "app.bin").exists() and not list(wt.parent.glob(".reclaim-*"))


@pytest.mark.parametrize("swap", ["target", "worktree"])
def test_reclaim_never_deletes_a_replacement_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, swap: str):
    ch = Chain(tmp_path, cleanup_finished=False)
    wt, _, _ = ch.finish_first()
    _in_process(ch, monkeypatch)
    scan, calls = chain_ctl._scan_build_dir, []

    def replace_after_first_scan(root: Path):
        calls.append(root)
        result = scan(root)
        if len(calls) == 1:
            if swap == "target":
                (wt / "target").rename(tmp_path / "old-target")
            else:
                _git(ch.repo, "worktree", "remove", "--force", str(wt))
                _git(ch.repo, "worktree", "add", str(wt), "feat/p01")
            (wt / "target").mkdir()
            (wt / "target" / "someone-elses.txt").write_text("keep")
        return result

    monkeypatch.setattr(chain_ctl, "_scan_build_dir", replace_after_first_scan)
    res = chain_ctl._prune_safe_worktrees(
        chain_ctl.ChainStore(ch.dir), caps=chain_ctl.load_sibling_capabilities(), close_tabs_if_auto=False
    )
    assert res["skipped"][0]["reclaim"]["refused"] == "replaced_during_check"
    assert (wt / "target" / "someone-elses.txt").read_text() == "keep" and res["leftover_dirs"] == []


def test_a_bind_mount_inside_target_is_detected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    root = tmp_path / "target"
    (root / "my data").mkdir(parents=True)
    info = tmp_path / "mountinfo"
    escaped = os.path.realpath(root / "my data").replace(" ", "\\040")
    monkeypatch.setattr(chain_ctl, "LINUX_MOUNTINFO", info)
    info.write_text("22 1 8:1 / / rw - ext4 /dev/sda1 rw\n")
    assert chain_ctl._scan_build_dir(root)[1] is None
    info.write_text(info.read_text() + f"40 22 8:1 /data {escaped} rw - ext4 /dev/sda1 rw\n")
    assert "mounted volume" in chain_ctl._scan_build_dir(root)[1]


def test_leftovers_are_reported_and_never_deleted(tmp_path: Path):
    ch = Chain(tmp_path)
    wt, _, _ = ch.finish_first()
    left = wt.parent / f".reclaim-{ch.state()['chain_id']}-P01-0badc0de"
    left.mkdir()
    (left / "file").write_text("x")
    _, out, _ = ch.cli("prune")
    assert out["leftover_dirs"] == [str(left)] and (left / "file").exists()


def test_reclaim_keeps_a_target_directory_that_holds_tracked_files(tmp_path: Path):
    ch = Chain(tmp_path)
    att, wt, _ = ch.start()
    (wt / "target").mkdir()
    (wt / "target" / "fixture.txt").write_text("tracked\n")
    _git(wt, "add", "-f", "target/fixture.txt")
    _git(wt, "commit", "-m", "tracked fixture")
    _git(wt, "push", "origin", "HEAD:refs/heads/main")
    assert ch.cli("complete", "--link", "P01", "--attempt", att, "--outcome", "merged")[0] == 0
    (wt / "target" / "app.bin").write_bytes(b"x" * 1000)
    _, out, _ = ch.cli("prune")
    assert out["reclaimed_bytes"] == 0 and (wt / "target" / "fixture.txt").exists() and (wt / "target" / "app.bin").exists()


def test_reclaim_leaves_running_links_and_undeclared_directories_alone(tmp_path: Path):
    ch = Chain(tmp_path, disposable_ignored=[".pytest_cache"])
    wt, _, _ = ch.finish_first()
    _, out, _ = ch.cli("prune")
    assert out["reclaimed_bytes"] == 0 and (wt / "target").exists()

    second = tmp_path / "second"
    second.mkdir()
    ch2 = Chain(second)
    _, wt2, _ = ch2.start()
    (wt2 / "target").mkdir()
    (wt2 / "target" / "a").write_text("building")
    _, out2, _ = ch2.cli("prune")
    assert out2["skipped"] == [] and (wt2 / "target" / "a").exists()


# ── 2. free space is checked on both launch paths ─────────────────────────


@pytest.mark.parametrize("verb", ["next", "resume"])
def test_low_disk_reclaims_then_refuses_launch_and_leaves_link_todo(tmp_path: Path, verb: str):
    ch = Chain(tmp_path)
    wt, _, _ = ch.finish_first()
    ch.set_execution(min_free_disk_gib=HUGE_GIB)

    code, out, _ = ch.cli(verb, "--no-watch", cwd=wt)
    assert code == 2 and out["error"]["code"] == "low_disk_space"
    details = out["error"]["details"]
    assert details["required_gib"] == HUGE_GIB and details["reclaimed_bytes"] > 0
    assert f"{verb} --dir" in details["recovery_command"]
    st = ch.state()
    assert st["links"][1]["status"] == "todo" and st["links"][1]["attempts"] == []
    assert not (wt / "target").exists()

    # `status` explains why a READY chain is not moving.
    _, status, _ = ch.cli("status")
    assert status["state"] == "READY"
    assert any(a["code"] == "LOW_DISK_SPACE" and a["link_id"] == "P01-CI" for a in status["anomalies"])

    ch.set_execution(min_free_disk_gib=0)
    assert ch.cli(verb, "--no-watch")[0] == 0


def test_low_disk_also_refuses_crash_recovery_but_never_closeout(tmp_path: Path):
    ch = Chain(tmp_path)
    att, _, out = ch.start()
    rst = json.loads(ch.rex_state.read_text())
    sid = out["rex"]["session_id"]
    rst["windows"][sid], rst["blocks"][sid] = [], []
    ch.rex_state.write_text(json.dumps(rst))
    ch.set_execution(min_free_disk_gib=HUGE_GIB)
    code, res, _ = ch.cli("resume", "--no-watch")
    assert code == 2 and res["error"]["code"] == "low_disk_space"
    assert ch.state()["links"][0]["current_attempt_id"] == att

    second = tmp_path / "second"
    second.mkdir()
    ch2 = Chain(second, links=[{"id": "CLOSEOUT", "kind": "closeout", "title": "Closeout"}])
    ch2.set_execution(min_free_disk_gib=HUGE_GIB)
    assert ch2.cli("next", "--no-watch")[0] == 0


def test_low_disk_reclaim_runs_from_outside_the_worktree(tmp_path: Path):
    ch = Chain(tmp_path)
    wt, _, _ = ch.finish_first()
    ch.set_execution(min_free_disk_gib=HUGE_GIB)
    code, out, _ = ch.cli("next", "--no-watch", cwd=ch.dir)
    assert code == 2 and out["error"]["details"]["reclaimed_bytes"] > 0 and not (wt / "target").exists()


def _in_process(ch: Chain, monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in ch.env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.chdir(ch.dir)


def test_an_unreadable_second_disk_reading_does_not_clear_a_low_one(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    ch = Chain(tmp_path)
    _in_process(ch, monkeypatch)
    readings = iter([1.0, None])
    monkeypatch.setattr(chain_ctl, "free_disk_gib", lambda _p: next(readings))
    store = chain_ctl.ChainStore(ch.dir)
    data = store.read_unlocked()
    with pytest.raises(chain_ctl.ChainError) as exc:
        chain_ctl._ensure_launch_disk_space(
            store, data, data["links"][0], caps=chain_ctl.load_sibling_capabilities(), override_gib=10, retry=["next"]
        )
    assert exc.value.code == "low_disk_space"


def test_a_completely_full_disk_still_reports_the_refusal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    ch = Chain(tmp_path)
    wt, _, _ = ch.finish_first()
    _in_process(ch, monkeypatch)
    ch.set_execution(min_free_disk_gib=HUGE_GIB)

    def full(*_a: Any, **_k: Any) -> None:
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(chain_ctl, "atomic_write_text", full)
    args = chain_ctl.build_parser().parse_args(["next", "--dir", str(ch.dir), "--no-watch"])
    with pytest.raises(chain_ctl.ChainError) as exc:
        chain_ctl.cmd_next(args)
    assert exc.value.code == "low_disk_space" and exc.value.details["reclaimed_bytes"] > 0
    assert "next --dir" in exc.value.details["recovery_command"] and not (wt / "target").exists()


def test_next_never_launches_a_link_its_checks_did_not_cover(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    ch = Chain(tmp_path, links=TWO_LINKS)
    _in_process(ch, monkeypatch)

    def chain_moves_on(_data: Any, _link: Any) -> list[Any]:
        assert ch.cli("skip", "--link", "A", "--reason", "not needed")[0] == 0
        return []

    monkeypatch.setattr(chain_ctl, "_check_reviewer_logins", chain_moves_on)
    args = chain_ctl.build_parser().parse_args(["next", "--dir", str(ch.dir), "--no-watch"])
    with pytest.raises(chain_ctl.ChainError) as exc:
        chain_ctl.cmd_next(args)
    assert exc.value.code == "concurrent_state_change"
    assert [l["status"] for l in ch.state()["links"]] == ["skipped", "todo"]


def test_low_disk_check_does_not_hide_a_paused_or_running_state(tmp_path: Path):
    ch = Chain(tmp_path)
    ch.set_execution(min_free_disk_gib=HUGE_GIB)
    ch.cli("pause", "--reason", "hold")
    code, out, _ = ch.cli("next", "--no-watch")
    assert code == 0 and out["state"] == "PAUSED"


def test_existing_chains_without_the_new_setting_get_the_default():
    assert chain_ctl.normalize_execution_policy({})["min_free_disk_gib"] == chain_ctl.DEFAULT_MIN_FREE_DISK_GIB


# ── 3. a block is easy to clear and hard to miss ──────────────────────────


def _recovery(ch: Chain) -> dict[str, Any]:
    return next(l for l in ch.cli("status")[1]["links"] if l["status"] == "blocked")["operator_recovery"]


def _paste(ch: Chain, command: str, *, reason: str | None = None, rounds: str | None = None) -> tuple[int, dict[str, Any]]:
    """Run a printed command exactly as shown, filling only its visible placeholders."""
    if reason:
        command = command.replace("'<your decision>'", shlex.quote(reason))
    if rounds:
        command = command.replace("'<1-4>'", rounds)
    argv = shlex.split(command)
    assert argv[1] == str(CHAIN_CTL)
    if argv[2] == "resume":
        argv.append("--no-watch")
    res = subprocess.run(argv, capture_output=True, text=True, env=ch.env, cwd=ch.tmp, timeout=60)
    return res.returncode, json.loads(res.stdout)


def test_environment_block_prints_an_unblock_command_that_works(tmp_path: Path):
    ch = Chain(tmp_path)
    att, _, _ = ch.start()
    code, out, _ = ch.cli("block", "--link", "P01", "--attempt", att, "--code", "environment", "--reason", "disk full")
    assert code == 0 and out["code"] == "environment"

    _, status, _ = ch.cli("status")
    recovery = status["links"][0]["operator_recovery"]
    assert recovery == out["operator_recovery"] and len(recovery["commands"]) == 1
    assert status["blocked_seconds"] is not None and status["block_alerts_due"] == 1
    assert recovery["commands"][0] in ch.cli("status", "-o", "text")[1]

    assert _paste(ch, recovery["commands"][0])[0] == 0
    link = ch.state()["links"][0]
    assert link["status"] == "running" and link["current_attempt_id"] == att
    assert ch.cli("status")[1]["blocked_seconds"] is None


def test_a_decision_block_cannot_be_cleared_by_pasting_the_command_unedited(tmp_path: Path):
    ch = Chain(tmp_path)
    att, _, out = ch.start()
    ch.cli("block", "--link", "P01", "--attempt", att, "--code", "spec_departure", "--reason", "A or B?")
    live = _recovery(ch)["commands"]
    code, res = _paste(ch, live[0])
    assert code == 2 and res["error"]["code"] == "placeholder_reason"

    mark_worker_exited(ch.rex_state, ch.dir, "P01", att, out["rex"]["block_id"])
    exited = _recovery(ch)["commands"]
    assert shlex.split(exited[0])[2] == "resume"
    code, res = _paste(ch, exited[0])
    assert code == 2 and res["error"]["code"] == "placeholder_reason"
    code, res = _paste(ch, exited[0], reason="use B")
    assert code == 0 and res["link_id"] == "P01"
    link = ch.state()["links"][0]
    assert link["attempts"][-1]["operator_recovery_direction"] == "use B"


def test_recovery_after_the_last_attempt_includes_force_retry(tmp_path: Path):
    ch = Chain(tmp_path)
    ch.set_execution(max_attempts=1)
    att, _, out = ch.start()
    ch.cli("block", "--link", "P01", "--attempt", att, "--code", "environment", "--reason", "x")
    mark_worker_exited(ch.rex_state, ch.dir, "P01", att, out["rex"]["block_id"])
    rec = _recovery(ch)
    assert "--force-retry" in rec["commands"][0] and "attempts are used" in rec["note"]
    assert _paste(ch, rec["commands"][0])[0] == 0


def test_recovery_of_an_unacknowledged_live_worker_says_to_exit_it_and_resume(tmp_path: Path):
    ch = Chain(tmp_path)
    _, out, _ = ch.cli("next", "--no-watch")
    ch.cli("block", "--link", "P01", "--operator", "--code", "environment", "--reason", "x")
    rec = _recovery(ch)
    assert [shlex.split(c)[2] for c in rec["commands"]] == ["resume"] and "Exit the agent" in rec["note"]
    mark_worker_exited(ch.rex_state, ch.dir, "P01", out["attempt_id"], out["rex"]["block_id"])
    assert _paste(ch, _recovery(ch)["commands"][0])[0] == 0


def test_recovery_of_an_ambiguous_launch_reconciles_before_resuming(tmp_path: Path):
    ch = Chain(tmp_path)
    ch.cli("next", "--no-watch", FAKE_REX_MODE="launch_bad_json")
    if ch.state()["links"][0]["status"] != "blocked":
        assert ch.cli("block", "--link", "P01", "--operator", "--code", "environment", "--reason", "x")[0] == 0
    commands = _recovery(ch)["commands"]
    assert [shlex.split(c)[2] for c in commands] == ["block", "resume"]
    for command in commands:
        code, res = _paste(ch, command, reason="retry")
        assert code == 0, res


def test_recovery_offers_nothing_while_rex_cannot_be_read(tmp_path: Path):
    ch = Chain(tmp_path)
    att, _, _ = ch.start()
    ch.cli("block", "--link", "P01", "--attempt", att, "--reason", "x")
    _, status, _ = ch.cli("status", FAKE_REX_MODE="fail")
    rec = status["links"][0]["operator_recovery"]
    assert rec["commands"] == [] and "Rex could not be read" in rec["note"]


def test_recovery_from_review_blocks_lets_the_next_review_run(tmp_path: Path):
    ch, att, _, prompt = _review_chain(tmp_path)
    review = ("review", "--link", "P01", "--attempt", att, "--prompt-file", str(prompt))
    cfg = tmp_path / "rev.json"
    good = cfg.read_text()
    cfg.write_text(json.dumps({"claude": {"mode": "auth_expired"}}))
    assert ch.cli(*review)[0] != 0
    ch.cli("block", "--link", "P01", "--attempt", att, "--code", "review_infra_failure", "--reason", "login expired")
    cfg.write_text(good)
    commands = _recovery(ch)["commands"]
    assert [shlex.split(c)[2] for c in commands] == ["review-budget", "unblock"]
    for command in commands:
        code, res = _paste(ch, command)
        assert code == 0, res

    cfg.write_text(json.dumps({"claude": {"output": _make_verdict_header("FAIL", important=1) + "no\n"}}))
    while ch.cli("status")[1]["links"][0]["review_rounds"] < ch.cli("status")[1]["links"][0]["max_review_rounds"]:
        assert ch.cli(*review)[0] == 0
    assert ch.cli(*review)[0] != 0
    ch.cli("block", "--link", "P01", "--attempt", att, "--code", "review_round_cap_exceeded", "--reason", "cap")
    rec = _recovery(ch)
    assert "--grant-review-rounds" in rec["commands"][0]
    assert _paste(ch, rec["commands"][0], reason="one more", rounds="1")[0] == 0
    assert ch.cli(*review)[0] == 0


TWO_LINKS = [
    {"id": "A", "kind": "implement", "title": "A", "branch": "feat/a", "depends_on": []},
    {"id": "B", "kind": "implement", "title": "B", "branch": "feat/b", "depends_on": []},
]


def test_low_disk_retry_command_keeps_the_requested_link(tmp_path: Path):
    ch = Chain(tmp_path, links=TWO_LINKS)
    ch.set_execution(min_free_disk_gib=HUGE_GIB)
    _, out, _ = ch.cli("next", "--link", "B", "--no-watch")
    ch.set_execution(min_free_disk_gib=0)
    argv = shlex.split(out["error"]["details"]["recovery_command"])
    res = subprocess.run([*argv, "--no-watch"], capture_output=True, text=True, env=ch.env, cwd=ch.tmp, timeout=60)
    assert res.returncode == 0 and json.loads(res.stdout)["link_id"] == "B"


def test_low_disk_retry_command_keeps_the_owners_direction(tmp_path: Path):
    ch = Chain(tmp_path)
    att, _, out = ch.start()
    ch.cli("block", "--link", "P01", "--attempt", att, "--reason", "A or B?")
    mark_worker_exited(ch.rex_state, ch.dir, "P01", att, out["rex"]["block_id"])
    ch.set_execution(min_free_disk_gib=HUGE_GIB)
    _, res, _ = ch.cli("resume", "--no-watch", "--force-retry", "--grant-review-rounds", "2", "--reason", "use option B")
    argv = shlex.split(res["error"]["details"]["recovery_command"])
    assert "--force-retry" in argv and argv[argv.index("--link") + 1] == "P01" and argv[argv.index("--attempt") + 1] == att
    assert argv[argv.index("--grant-review-rounds") + 1] == "2" and argv[argv.index("--reason") + 1] == "use option B"
    # One launch can be allowed through without editing chain.json.
    assert ch.cli("resume", "--no-watch", "--min-free-disk-gib", "0", "--reason", "use option B")[0] == 0


def test_low_disk_retry_command_keeps_a_stricter_minimum(tmp_path: Path):
    ch = Chain(tmp_path)
    _, out, _ = ch.cli("next", "--no-watch", "--min-free-disk-gib", str(HUGE_GIB))
    argv = shlex.split(out["error"]["details"]["recovery_command"])
    assert argv[argv.index("--min-free-disk-gib") + 1] == str(HUGE_GIB)


def test_an_old_recovery_command_cannot_act_on_a_newer_attempt(tmp_path: Path):
    ch = Chain(tmp_path)
    att, _, out = ch.start()
    ch.cli("block", "--link", "P01", "--attempt", att, "--reason", "first question")
    mark_worker_exited(ch.rex_state, ch.dir, "P01", att, out["rex"]["block_id"])
    old = _recovery(ch)["commands"][0]
    assert _paste(ch, old, reason="first answer")[0] == 0
    ch.cli("block", "--link", "P01", "--operator", "--reason", "second question")
    code, res = _paste(ch, old, reason="first answer")
    assert code == 2 and res["error"]["code"] == "stale_attempt"
    for args in (("block", "--reason", "x"), ("review-budget", "--reset-infra-failures", "--reason", "x")):
        code, res, _ = ch.cli(args[0], "--link", "P01", "--attempt", att, "--operator", *args[1:])
        assert code == 2 and res["error"]["code"] == "stale_attempt"


def test_recovery_explains_an_unmet_prerequisite_or_another_active_link(tmp_path: Path):
    ch = Chain(tmp_path)
    ch.cli("block", "--link", "P01-CI", "--operator", "--reason", "hold")
    rec = _recovery(ch)
    assert rec["commands"] == [] and "waits for P01" in rec["note"]

    second = tmp_path / "second"
    second.mkdir()
    ch2 = Chain(second, links=TWO_LINKS)
    ch2.start()
    ch2.cli("block", "--link", "B", "--operator", "--reason", "hold")
    rec = _recovery(ch2)
    assert rec["commands"] == [] and "Link A is active" in rec["note"]


def test_recovery_grants_a_round_when_the_pass_was_for_an_older_commit(tmp_path: Path):
    ch, att, wt, prompt = _review_chain(tmp_path, max_review_rounds=1)
    assert ch.cli("review", "--link", "P01", "--attempt", att, "--prompt-file", str(prompt))[0] == 0
    ch.cli("block", "--link", "P01", "--attempt", att, "--reason", "x")
    assert "--grant-review-rounds" not in _recovery(ch)["commands"][0]
    (wt / "late.py").write_text("A = 1\n")
    _git(wt, "add", "late.py")
    _git(wt, "commit", "-m", "late")
    rec = _recovery(ch)
    assert "--grant-review-rounds" in rec["commands"][0] and "override" not in rec["note"]


def test_a_directed_resume_clears_an_earlier_divergence_stop(tmp_path: Path):
    ch, att, wt, prompt = _review_chain(tmp_path, max_review_rounds=6)
    (tmp_path / "rev.json").write_text(json.dumps({"claude": {"output": _make_verdict_header("FAIL", important=2) + "x\n"}}))
    for n in range(4):
        (wt / "a.py").write_text("".join(f"v{n}_{i} = {i}\n" for i in range(40)))
        _git(wt, "add", "a.py")
        _git(wt, "commit", "-m", f"r{n}")
        _, out, _ = ch.cli("review", "--link", "P01", "--attempt", att, "--prompt-file", str(prompt))
    assert out["convergence"]["early_stop_triggered"] is True
    ch.cli("block", "--link", "P01", "--attempt", att, "--code", "review_divergence_bound", "--reason", "diverging")
    launch = json.loads(ch.rex_state.read_text())["launches"][-1]
    mark_worker_exited(ch.rex_state, ch.dir, "P01", att, launch["block_id"])
    assert _paste(ch, _recovery(ch)["commands"][0], reason="simplify it")[0] == 0
    assert ch.state()["links"][0]["review_early_stop_reset_round"] == 4
    assert not [a for a in ch.cli("status")[1]["anomalies"] if a["code"] == "REVIEW_EARLY_STOP"]


def test_resume_link_recovers_the_named_block_and_refuses_any_other(tmp_path: Path):
    ch = Chain(tmp_path, links=TWO_LINKS)
    for lid in ("A", "B"):
        assert ch.cli("block", "--link", lid, "--operator", "--reason", "hold")[0] == 0
    code, out, _ = ch.cli("resume", "--link", "B", "--no-watch", "--reason", "go")
    assert code == 0 and out["link_id"] == "B"
    code, out, _ = ch.cli("resume", "--link", "A", "--no-watch", "--reason", "go")
    assert code == 2 and out["error"]["code"] == "link_mismatch"


def test_a_failed_resume_keeps_the_age_of_the_block(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    ch = Chain(tmp_path, execution={"single_flight": "repo"})
    att, _, out = ch.start()
    mark_worker_exited(ch.rex_state, ch.dir, "P01", att, out["rex"]["block_id"])
    ch.cli("block", "--link", "P01", "--operator", "--reason", "x")
    before = ch.state()["links"][0]["blocked_at"]

    second = tmp_path / "second"
    second.mkdir()
    store = chain_ctl.ChainStore(ch.dir)

    def held(*_a: Any, **_k: Any) -> None:
        raise chain_ctl.ChainError("held", code="repo_claimed", exit_code=2)

    monkeypatch.setattr(chain_ctl.RepoClaimStore, "acquire", held)
    monkeypatch.setattr(chain_ctl, "rex_json", lambda *_a, **_k: type("R", (), {"ok": False, "data": None})())
    link = store.read_unlocked()["links"][0]
    with store.transaction() as tx:
        _, info = chain_ctl._reserve_attempt_tx(
            tx, mode="resume_recover", chain_dir=ch.dir, recover_link_id="P01", expected_attempt_id=att, expected_status="blocked"
        )
    with pytest.raises(chain_ctl.ChainError):
        chain_ctl._acquire_claim_or_rollback(
            store,
            repo_hash="0" * 16,
            chain_id="x",
            link_id="P01",
            attempt_id=info["attempt_id"],
            prev_status="blocked",
            prev_paused={"active": False, "reason": None, "paused_at": None},
            prev_pause_file_existed=False,
            prev_blocker_reason=link["blocker_reason"],
            prev_blocker_code=link["blocker_code"],
            prev_blocked_at=link["blocked_at"],
        )
    assert ch.state()["links"][0]["status"] == "blocked" and ch.state()["links"][0]["blocked_at"] == before


def test_alerts_follow_the_newest_block(tmp_path: Path):
    ch = Chain(tmp_path, links=TWO_LINKS)
    for lid in ("A", "B"):
        ch.cli("block", "--link", lid, "--operator", "--reason", "hold")
    st = ch.state()
    st["links"][0]["blocked_at"] = "2020-01-01T00:00:00Z"
    (ch.dir / "chain.json").write_text(json.dumps(st, indent=2) + "\n")
    assert ch.cli("status")[1]["block_alerts_due"] == 1


@pytest.mark.parametrize("hours,due", [(0, 1), (0.9, 1), (1.1, 2), (3.1, 3), (7.1, 4), (15.1, 5), (31.1, 6), (500, 6)])
def test_block_alerts_repeat_at_growing_gaps_up_to_a_limit(hours: float, due: int):
    assert chain_ctl.block_alerts_due(int(hours * 3600)) == due


# ── 4. diffs are measured and delivered correctly ─────────────────────────


def _review_chain(tmp_path: Path, **link: Any) -> tuple[Chain, str, Path, Path]:
    ch = Chain(tmp_path, reviewers=[{"cli": "claude"}], links=[{"id": "P01", "kind": "implement", "title": "One", "branch": "feat/p01", **link}])
    cfg = tmp_path / "rev.json"
    _install_configurable_reviewers(ch.bin_dir, cfg)
    cfg.write_text(json.dumps({"claude": {"output": _make_verdict_header("PASS") + "ok\n"}}))
    prompt = tmp_path / "p.md"
    prompt.write_text("Review\n")
    att, wt, _ = ch.start()
    return ch, att, wt, prompt


def test_moved_files_are_not_counted_as_deleted_and_added(tmp_path: Path):
    ch, att, wt, prompt = _review_chain(tmp_path)
    (wt / "big.txt").write_text("".join(f"line {i}\n" for i in range(4000)))
    _git(wt, "add", "big.txt")
    _git(wt, "commit", "-m", "big")
    before = _git(wt, "rev-parse", "HEAD")
    (wt / "moved").mkdir()
    _git(wt, "mv", "big.txt", "moved/big.txt")
    _git(wt, "commit", "-m", "move")
    stats = chain_ctl.compute_git_diff_stats(wt, f"{before}..HEAD")
    assert (stats["files"], stats["insertions"], stats["deletions"]) == (1, 0, 0)

    assert ch.cli("review", "--link", "P01", "--attempt", att, "--prompt-file", str(prompt))[0] == 0


def test_a_fenced_file_moved_and_edited_shows_both_names_and_the_edit(tmp_path: Path):
    ch, att, wt, prompt = _review_chain(tmp_path, out_of_scope=["guard.py"])
    (wt / "guard.py").write_text("".join(f"rule_{i} = {i}\n" for i in range(50)))
    _git(wt, "add", "guard.py")
    _git(wt, "commit", "-m", "guard")
    review = ("review", "--link", "P01", "--attempt", att, "--prompt-file", str(prompt))
    assert ch.cli(*review)[0] == 0
    _git(wt, "mv", "guard.py", "other.py")
    (wt / "other.py").write_text((wt / "other.py").read_text().replace("rule_7 = 7", "rule_7 = None"))
    _git(wt, "commit", "-am", "move and edit")
    code, out, _ = ch.cli(*review)
    art = out["receipt"]["artifacts"]
    patch, listing = Path(art["diff_patch_path"]).read_text(), Path(art["changed_files_path"]).read_text()
    assert code == 0 and "rename from guard.py" in patch and "rename to other.py" in patch
    assert "-rule_7 = 7" in patch and "+rule_7 = None" in patch
    assert re.search(r"R\d+\tguard\.py\tother\.py", listing)
    assert "guard.py" in (Path(art["diff_patch_path"]).parent / "prompt.md").read_text()


def test_small_fixes_after_a_large_move_do_not_look_like_runaway_churn(tmp_path: Path):
    ch, att, wt, prompt = _review_chain(tmp_path)
    (wt / "big.txt").write_text("".join(f"line {i}\n" for i in range(3000)))
    _git(wt, "add", "big.txt")
    _git(wt, "commit", "-m", "big")
    _git(wt, "push", "origin", "HEAD:refs/heads/main")
    st = ch.state()
    head = _git(wt, "rev-parse", "HEAD")
    st["links"][0]["attempts"][-1]["base_sha"] = head
    if "base_sha" in st["links"][0]:
        st["links"][0]["base_sha"] = head
    (ch.dir / "chain.json").write_text(json.dumps(st, indent=2) + "\n")
    _git(wt, "mv", "big.txt", "moved.txt")
    _git(wt, "commit", "-m", "move")
    for round_num, blockers in enumerate((3, 2, 1), start=1):
        (tmp_path / "rev.json").write_text(json.dumps({"claude": {"output": _make_verdict_header("FAIL", important=blockers) + "x\n"}}))
        code, out, _ = ch.cli("review", "--link", "P01", "--attempt", att, "--prompt-file", str(prompt))
        assert code == 0 and out["convergence"]["early_stop_triggered"] is False
        assert out["convergence"]["baseline_changed_lines"] == 6000
        if round_num == 1:
            assert out["convergence"]["net_growth_ratio"] == 0
        (wt / f"fix{round_num}.py").write_text("a = 1\nb = 2\nc = 3\n")
        _git(wt, "add", "-A")
        _git(wt, "commit", "-m", f"fix {round_num}")


def test_oversized_patch_is_split_into_complete_parts(tmp_path: Path):
    ch, att, wt, prompt = _review_chain(tmp_path)
    for n in range(4):
        (wt / f"f{n}.txt").write_text("".join(f"file {n} line {i} é\n" for i in range(12_000)))
    _git(wt, "add", "-A")
    _git(wt, "commit", "-m", "large")
    code, out, _ = ch.cli("review", "--link", "P01", "--attempt", att, "--prompt-file", str(prompt))
    art = out["receipt"]["artifacts"]
    parts = [Path(p) for p in art["diff_patch_paths"]]
    assert code == 0 and art["diff_truncated"] is False and len(parts) >= 2
    assert str(parts[0]) == art["diff_patch_path"]
    assert all(p.stat().st_size <= chain_ctl.REVIEW_DIFF_PATCH_MAX_BYTES for p in parts)
    joined = "".join(p.read_text() for p in parts)
    base = out["receipt"]["audit_target"]["diff_range"]
    assert joined.strip() == _git(wt, "diff", "--find-renames", base)
    prompt_text = (parts[0].parent / "prompt.md").read_text()
    assert all(str(p) in prompt_text for p in parts)


def test_patch_splitter_prefers_file_boundaries_and_never_loses_text():
    a, b = "diff --git a/x b/x\n" + "+a\n" * 20, "diff --git a/y b/y\n" + "+b\n" * 20
    assert chain_ctl.split_patch(a + b, 100) == [a, b]
    long_line = "diff --git a/z b/z\n+" + "é" * 500 + "\n"
    parts = chain_ctl.split_patch(a + long_line, 100)
    assert "".join(parts) == a + long_line and all(len(p.encode()) <= 100 for p in parts)
    assert chain_ctl.split_patch("", 100) == [""]


def test_a_truncated_patch_tells_the_reviewer_to_fail_and_a_complete_one_does_not(tmp_path: Path):
    tmpl = (SKILL_DIR / "templates" / "review-prompt.md.tmpl").read_text()
    assert "remaining changed files directly" not in tmpl and "If the evidence is truncated" in tmpl
    ch, att, wt, prompt = _review_chain(tmp_path)
    warning = "The evidence is TRUNCATED"
    for size, truncated in ((10, False), (90_000, True)):
        (wt / "a.txt").write_text("".join(f"{size} {i} {'x' * 60}\n" for i in range(size)))
        _git(wt, "add", "a.txt")
        _git(wt, "commit", "-m", str(size))
        code, out, _ = ch.cli("review", "--link", "P01", "--attempt", att, "--prompt-file", str(prompt))
        art = out["receipt"]["artifacts"]
        text = (Path(art["diff_patch_path"]).parent / "prompt.md").read_text()
        assert code == 0 and art["diff_truncated"] is truncated and (warning in text) is truncated
        ready = ch.cli("complete", "--check-ready", "--link", "P01", "--attempt", att, "--outcome", "merged")[1]
        assert ("review_verdict_failed" in json.dumps(ready)) is truncated, ready
        assert "Not being able to run tests" in text and "remaining changed files directly" not in text


# ── 5. reviewer logins are re-checked at launch ───────────────────────────


def test_next_reports_an_expired_reviewer_login_without_blocking_launch(tmp_path: Path):
    ch = Chain(
        tmp_path,
        reviewers=[{"cli": "claude"}, {"cli": "codex", "sandbox": "read-only"}],
        links=[{"id": "P01", "kind": "implement", "title": "One", "branch": "feat/p01"}],
    )
    cfg = tmp_path / "rev.json"
    _install_configurable_reviewers(ch.bin_dir, cfg)
    cfg.write_text(json.dumps({"claude": {"mode": "auth_expired"}, "codex": {"output": "OK\n"}}))
    code, out, _ = ch.cli("next", "--no-watch")
    assert code == 0 and len(out["warnings"]) == 1
    assert re.search(r"claude.*auth_expired", out["warnings"][0])

    _, status, _ = ch.cli("status")
    hits = [a for a in status["anomalies"] if a["code"] == "REVIEWER_LOGIN_FAILED"]
    assert len(hits) == 1 and hits[0]["attempt_id"] == out["attempt_id"] and "claude" in hits[0]["detail"]


def test_login_probe_uses_the_reviewers_own_model_and_scrubbed_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    seen: dict[str, Any] = {}

    def fake_run(cmd: list[str], **kw: Any) -> Any:
        seen.update(cmd=cmd, env=kw["env"])
        return type("R", (), {"stdout": "OK", "stderr": "", "returncode": 0})()

    monkeypatch.setattr(chain_ctl, "run_bounded", fake_run)
    monkeypatch.setenv("PROXY_TOKEN", "t")
    res = chain_ctl._probe_reviewer_auth("codex", spec={"cli": "codex", "model": "m-1", "scrub_env": ["PROXY_TOKEN"]})
    assert res["ok"] and seen["cmd"][-2:] == ["-m", "m-1"] and "PROXY_TOKEN" not in seen["env"]


def test_same_family_reviewer_and_closeout_are_not_probed(tmp_path: Path):
    ch = Chain(
        tmp_path,
        execution={"agent": "claude", "trust": True},
        reviewers=[{"cli": "claude"}, {"cli": "codex", "sandbox": "read-only"}],
        links=[{"id": "P01", "kind": "implement", "title": "One", "branch": "feat/p01"}],
    )
    cfg = tmp_path / "rev.json"
    _install_configurable_reviewers(ch.bin_dir, cfg)
    marker = tmp_path / "claude-called"
    cfg.write_text(json.dumps({"claude": {"write_started": str(marker)}, "codex": {"output": "OK\n"}}))
    code, out, err = ch.cli("next", "--no-watch")
    assert code == 0, (out, err)
    assert out["warnings"] == [] and not marker.exists()

    second = tmp_path / "second"
    second.mkdir()
    ch2 = Chain(second, reviewers=[{"cli": "codex", "sandbox": "read-only"}], links=[{"id": "CLOSEOUT", "kind": "closeout", "title": "Closeout"}])
    cfg2, marker2 = second / "rev.json", second / "codex-called"
    _install_configurable_reviewers(ch2.bin_dir, cfg2)
    cfg2.write_text(json.dumps({"codex": {"write_started": str(marker2)}}))
    assert ch2.cli("next", "--no-watch")[0] == 0 and not marker2.exists()
