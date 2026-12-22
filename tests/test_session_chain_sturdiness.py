"""Regression tests for session-chain mechanical fixes (P84 phase 1).

Built from a real stalled chain: finished agents that never exit kept every
build directory on disk until the volume filled, and a merge full of renames
was reviewed as 78 times its real size.
"""

from __future__ import annotations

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


def test_reclaim_refuses_when_rex_cannot_be_read(tmp_path: Path):
    ch = Chain(tmp_path)
    wt, _, _ = ch.finish_first()
    _, out, _ = ch.cli("prune", FAKE_REX_MODE="fail")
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


def test_low_disk_check_does_not_hide_a_paused_or_running_state(tmp_path: Path):
    ch = Chain(tmp_path)
    ch.set_execution(min_free_disk_gib=HUGE_GIB)
    ch.cli("pause", "--reason", "hold")
    code, out, _ = ch.cli("next", "--no-watch")
    assert code == 0 and out["state"] == "PAUSED"


def test_existing_chains_without_the_new_setting_get_the_default():
    assert chain_ctl.normalize_execution_policy({})["min_free_disk_gib"] == chain_ctl.DEFAULT_MIN_FREE_DISK_GIB


# ── 3. a block is easy to clear and hard to miss ──────────────────────────


def test_environment_block_prints_an_unblock_command_that_works(tmp_path: Path):
    ch = Chain(tmp_path)
    att, _, _ = ch.start()
    code, out, _ = ch.cli("block", "--link", "P01", "--attempt", att, "--code", "environment", "--reason", "disk full")
    assert code == 0 and out["code"] == "environment"
    assert set(out["operator_recovery"]) == {"live_tab", "exited_tab"}

    _, status, _ = ch.cli("status")
    link = status["links"][0]
    assert link["operator_recovery"] == {"live_tab": out["operator_recovery"]["live_tab"]}
    assert status["blocked_seconds"] is not None and status["block_alerts_due"] == 1
    _, text, _ = ch.cli("status", "-o", "text")
    assert out["operator_recovery"]["live_tab"] in text

    argv = shlex.split(out["operator_recovery"]["live_tab"])
    assert argv[1] == str(CHAIN_CTL) and argv[argv.index("--attempt") + 1] == att
    res = subprocess.run(argv, capture_output=True, text=True, env=ch.env, cwd=ch.tmp, timeout=30)
    assert res.returncode == 0, res.stdout
    assert ch.state()["links"][0]["status"] == "running"
    assert ch.cli("status")[1]["blocked_seconds"] is None


def test_status_offers_resume_once_the_blocked_agent_has_exited(tmp_path: Path):
    ch = Chain(tmp_path)
    att, _, out = ch.start()
    ch.cli("block", "--link", "P01", "--attempt", att, "--reason", "x")
    mark_worker_exited(ch.rex_state, ch.dir, "P01", att, out["rex"]["block_id"])
    _, status, _ = ch.cli("status")
    assert list(status["links"][0]["operator_recovery"]) == ["exited_tab"]
    argv = shlex.split(status["links"][0]["operator_recovery"]["exited_tab"])
    assert argv[2] == "resume"


@pytest.mark.parametrize("hours,due", [(0, 1), (0.9, 1), (1.1, 2), (3.1, 3), (7.1, 4), (15.1, 5), (31.1, 6), (500, 6)])
def test_block_alerts_repeat_at_growing_gaps_up_to_a_limit(hours: float, due: int):
    assert chain_ctl.block_alerts_due(int(hours * 3600)) == due


# ── 4. diffs are measured and delivered correctly ─────────────────────────


def _review_chain(tmp_path: Path) -> tuple[Chain, str, Path, Path]:
    ch = Chain(tmp_path, reviewers=[{"cli": "claude"}], links=[{"id": "P01", "kind": "implement", "title": "One", "branch": "feat/p01"}])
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


def test_a_move_out_of_a_fenced_path_is_still_visible_to_the_reviewer(tmp_path: Path):
    ch, att, wt, prompt = _review_chain(tmp_path)
    _git(wt, "mv", "README.md", "MOVED.md")
    _git(wt, "commit", "-m", "move readme")
    code, out, _ = ch.cli("review", "--link", "P01", "--attempt", att, "--prompt-file", str(prompt))
    art = out["receipt"]["artifacts"]
    for name in ("changed_files_path", "diff_patch_path"):
        text = Path(art[name]).read_text()
        assert code == 0 and "README.md" in text and "MOVED.md" in text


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


def test_truncation_and_coverage_instructions_agree():
    tmpl = (SKILL_DIR / "templates" / "review-prompt.md.tmpl").read_text()
    source = CHAIN_CTL.read_text()
    assert "was truncated or you could not inspect" not in tmpl
    for text in (tmpl, source):
        assert "COVERAGE measures files inspected" in text
        assert "Not being able to run tests" in text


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
