"""Automatic cleanup of finished session-chain links (P85).

Built from a real chain in which five merged links kept their agents, worktrees
and tabs until someone removed them by hand: nothing ever told a finished agent
to exit, and nested `__pycache__` folders blocked removal once it had.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest

from test_session_chain import _git, base_spec, chain_ctl, run_cli
from test_session_chain_sturdiness import Chain

BOX = "────────\n> @\n────────"


class CleanupChain(Chain):
    """P01 is merged with its agent open; P01-CI has started, and its worker is the one calling `prune`."""

    def __init__(self, tmp_path: Path, *, ack_next: bool = True, **spec_extra: Any) -> None:
        super().__init__(tmp_path, **spec_extra)
        self.wt, att, first = self.finish_first()
        self.old = first["rex"]
        code, second, err = self.cli("next", "--no-watch")
        assert code == 0, (second, err)
        self.new, self.new_att, self.new_wt = second["rex"], second["attempt_id"], Path(second["worktree"])
        if ack_next:
            assert self.cli("ack", "--link", "P01-CI", "--attempt", self.new_att)[0] == 0
        self.evidence = self.dir / "runs" / "P01" / att
        self.env |= {"REX_SESSION": self.new["session_id"], "REX_BLOCK": self.new["block_id"]}
        self.tui()

    def rex(self) -> dict[str, Any]:
        return json.loads(self.rex_state.read_text())

    def tui(self, **fields: Any) -> None:
        st = self.rex()
        base = {"log": "P01 merged. Shall I delete the remote branch?", "box": BOX, "draft": "", "hint": "Auto mode: tips change here", "chain_dir": str(self.dir), "marker": str(self.evidence / "exited")}
        st.setdefault("tui", {})[self.old["block_id"]] = {**st.get("tui", {}).get(self.old["block_id"], base), **fields}
        self.rex_state.write_text(json.dumps(st))

    def foreground(self, **fg: Any) -> None:
        st = self.rex()
        st["process"][self.old["block_id"]] = {"foreground": fg}
        self.rex_state.write_text(json.dumps(st))

    def sent(self) -> list[str]:
        st = self.rex()
        assert all(bid == self.old["block_id"] for bid, _ in st.get("sent", []))
        return [text for _, text in st.get("sent", [])]

    def prune(self, **env: str) -> dict[str, Any]:
        code, out, err = self.cli("prune", cwd=self.new_wt, **env)
        assert code == 0, (out, err)
        return out

    def tab_open(self) -> bool:
        return any(w["window_id"] == self.old["window_id"] for w in self.rex()["windows"][self.old["session_id"]])

    def assert_untouched(self, out: dict[str, Any], reason: str) -> None:
        skip = next(sk for sk in out["skipped"] if sk["link_id"] == "P01")
        assert skip["agent_exit"]["ended"] is False and reason in skip["agent_exit"]["reason"], skip
        assert self.wt.exists() and self.tab_open() and out["ended_agents"] == [] and "\r" not in self.sent()


# ── 1. the whole sweep ───────────────────────────────────────────────────


def test_next_worker_ends_saves_removes_and_closes_the_finished_link(tmp_path: Path):
    ch = CleanupChain(tmp_path)
    out = ch.prune()
    history = ch.evidence / "tab-history.txt"
    assert out["ended_agents"] == [{"link_id": "P01", "history": str(history)}]
    assert [p["link_id"] for p in out["pruned"]] == ["P01"] and out["skipped"] == []
    assert out["tabs"][0]["closed"] is True and not ch.tab_open() and not ch.wt.exists()
    assert _git(ch.repo, "branch", "--list", "feat/p01") == ""
    # The closing question and the way back into the conversation both survive the tab.
    assert "Shall I delete the remote branch?" in history.read_text() and "--conversation=conv-1" in history.read_text()
    assert history.stat().st_mode & 0o777 == 0o600
    link = ch.state()["links"][0]
    assert link["worktree_pruned"] and link["tab_closed"]
    verbs = [json.loads(ln)["verb"] for ln in (ch.dir / "events.jsonl").read_text().splitlines()]
    assert {"agent_ended", "prune", "tab_closed"} <= set(verbs)
    # The running worker's own tab and worktree are never candidates.
    assert ch.new_wt.exists() and ch.sent() == ["/exit", "\r"]
    assert ch.prune()["tabs"] == []


def test_a_draft_is_put_back_exactly(tmp_path: Path):
    ch = CleanupChain(tmp_path)
    ch.tui(draft="please also check")
    ch.assert_untouched(ch.prune(), "unsent text")
    assert ch.rex()["tui"][ch.old["block_id"]]["draft"] == "please also check"


@pytest.mark.parametrize(
    ("fields", "reason"),
    [
        ({"busy": True}, "busy"),
        ({"footer": "esc to cancel"}, "busy"),
        ({"footer": "● [12:45:38] 1m 30s timer running"}, "busy"),
        ({"box": "› 1. Trust and continue\n  2. Quit"}, "not at its input box"),
        ({"box": "⟩ 1  Trust and continue\n  2  Quit"}, "not at its input box"),
        ({"box": "Loading"}, "not at its input box"),
        ({"box": "Do you want to proceed?\n❯ 1. Yes\n  2. No"}, "STALLED_PROMPT"),
    ],
)
def test_nothing_is_typed_unless_the_agent_is_idle_at_its_input_box(tmp_path: Path, fields: dict[str, Any], reason: str):
    ch = CleanupChain(tmp_path)
    ch.tui(**fields)
    ch.assert_untouched(ch.prune(), reason)
    assert ch.sent() == []


def test_unsaved_work_keeps_the_agent_running(tmp_path: Path):
    ch = CleanupChain(tmp_path)
    (ch.wt / "notes.txt").write_text("wip\n")
    ch.assert_untouched(ch.prune(), "worktree_not_clean")
    assert ch.sent() == []


def test_agent_is_not_ended_when_the_caller_blocks_removal(tmp_path: Path):
    ch = CleanupChain(tmp_path)
    code, out, _ = ch.cli("prune", cwd=ch.wt.parent)
    assert code == 0
    ch.assert_untouched(out, "caller_cwd_contains_worktree")
    assert ch.sent() == []


def test_nothing_happens_before_a_later_link_acknowledges(tmp_path: Path):
    ch = CleanupChain(tmp_path, ack_next=False)
    ch.assert_untouched(ch.prune(), "no later link")
    assert ch.cli("ack", "--link", "P01-CI", "--attempt", ch.new_att)[0] == 0
    assert ch.prune()["tabs"][0]["closed"] is True


def test_history_that_cannot_be_saved_stops_the_sweep(tmp_path: Path):
    ch = CleanupChain(tmp_path)
    (ch.evidence / "tab-history.txt").symlink_to(tmp_path / "elsewhere")
    ch.assert_untouched(ch.prune(), "history could not be saved")
    assert ch.sent() == []


def test_agent_that_ignores_exit_is_left_open(tmp_path: Path):
    ch = CleanupChain(tmp_path)
    ch.tui(ignores_exit=True)
    out = ch.prune()
    skip = out["skipped"][0]
    assert "did not exit" in skip["agent_exit"]["reason"] and ch.wt.exists() and ch.tab_open()


def test_callers_that_cannot_be_identified_send_no_input(tmp_path: Path):
    ch = CleanupChain(tmp_path)
    ch.assert_untouched(ch.prune(CODEX_THREAD_ID="thr-1"), "caller window unidentifiable")
    ch.assert_untouched(ch.prune(REX_BLOCK=ch.old["block_id"]), "caller's own tab")
    assert ch.sent() == []


def test_split_tabs_and_other_programs_are_left_alone(tmp_path: Path):
    ch = CleanupChain(tmp_path)
    ch.foreground(argv0="vim", pid=1)
    ch.assert_untouched(ch.prune(), "not in the foreground")
    ch.foreground(argv0="agy", pid=2)
    st = ch.rex()
    st["blocks"][ch.old["session_id"]].append({"block_id": "blk-extra", "window_id": ch.old["window_id"]})
    ch.rex_state.write_text(json.dumps(st))
    ch.assert_untouched(ch.prune(), "more than one pane")
    assert ch.sent() == []


# ── 2. policy ────────────────────────────────────────────────────────────


@pytest.mark.parametrize("how", ["flag", "spec", "older_chain", "monitor_only"])
def test_cleanup_can_be_off(tmp_path: Path, how: str):
    ch = CleanupChain(tmp_path, **({"cleanup_finished": False} if how == "spec" else {}))
    st = ch.state()
    assert st["rex"]["cleanup_finished"] is (how != "spec")
    if how == "flag":
        spec = base_spec(ch.repo, tmp_path / "wt2", chain_id="other", links=[{"id": "Q1", "kind": "implement", "title": "Q", "branch": "feat/q1"}])
        code, out, err = run_cli(["init", "--spec", "-", "--dir", str(tmp_path / "c2"), "--dry-run", "--keep-finished"], env=ch.env, stdin_text=json.dumps(spec), cwd=tmp_path)
        assert code == 0 and out["effective_policy"]["rex"]["cleanup_finished"] is False, (out, err)
        return
    if how == "older_chain":
        del st["rex"]["cleanup_finished"]
    if how == "monitor_only":
        st["execution"]["monitor_only"] = True
    (ch.dir / "chain.json").write_text(json.dumps(st, indent=2) + "\n")
    out = ch.prune()
    assert ch.sent() == [] and ch.tab_open() and ch.wt.exists() and out["tabs"] == []
    assert out["reclaimed_bytes"] > 0  # Build output is still reclaimed, as before.


def test_closeout_sweeps_the_last_link(tmp_path: Path):
    ch = CleanupChain(tmp_path)
    assert ch.prune()["tabs"][0]["closed"]
    (ch.new_wt / "ci.py").write_text("CI = 1\n")
    _git(ch.new_wt, "add", "ci.py")
    _git(ch.new_wt, "commit", "-m", "ci")
    _git(ch.new_wt, "push", "origin", "HEAD:refs/heads/main")
    code, out, err = ch.cli("complete", "--link", "P01-CI", "--attempt", ch.new_att, "--outcome", "merged")
    assert code == 0, (out, err)
    code, last, err = ch.cli("next", "--no-watch")
    assert code == 0, (last, err)
    assert ch.cli("ack", "--link", "CLOSEOUT", "--attempt", last["attempt_id"])[0] == 0
    ch.old, ch.evidence = ch.new, ch.dir / "runs" / "P01-CI" / ch.new_att
    ch.tui()
    code, out, err = ch.cli("closeout", REX_SESSION=last["rex"]["session_id"], REX_BLOCK=last["rex"]["block_id"])
    assert code == 0, (out, err)
    assert [e["link_id"] for e in out["prune"]["ended_agents"]] == ["P01-CI"]
    assert [(t["link_id"], t["closed"]) for t in out["tabs"]] == [("P01-CI", True)] and not ch.new_wt.exists()


# ── 3. nested tool caches ────────────────────────────────────────────────


def test_nested_caches_are_disposable_but_nothing_else_is(tmp_path: Path):
    ch = Chain(tmp_path)
    _, wt, _ = ch.start()
    (wt / ".gitignore").write_text(".env\n__pycache__/\n/target\ntarget/\nbaml_sdk/\n")
    for rel in ("a/b/__pycache__/m.pyc", "__pycache__/m.pyc", "a/target/x", "a/.env", "x/baml_sdk/y", "crates/baml_sdk/z", "node/__pycache__x/.env"):
        (wt / rel).parent.mkdir(parents=True, exist_ok=True)
        (wt / rel).write_text("x")
    listed = ["__pycache__", "target", "crates/baml_sdk"]
    st = chain_ctl.git_status_classified(wt, disposable_ignored=listed)
    assert sorted(st["disposable_ignored"]) == ["__pycache__/", "a/b/__pycache__/", "crates/baml_sdk/"]
    assert sorted(st["unexpected_ignored"]) == ["a/.env", "a/target/", "node/__pycache__x/.env", "x/baml_sdk/"]
    # Only caches the chain itself lists.
    assert "a/b/__pycache__/" in chain_ctl.git_status_classified(wt, disposable_ignored=["target"])["unexpected_ignored"]


# ── 4. what real agents look like ────────────────────────────────────────


@pytest.mark.parametrize(
    ("agent", "fg"),
    [
        ("agy", {"argv0": "agy", "name": "agy.1798010762066229000.old"}),
        ("muse", {"argv0": "/opt/bin/muse-bin-1.5.5-R11585.1"}),
        ("codex", {"argv0": "/opt/homebrew/lib/node_modules/@openai/codex/vendor/bin/codex"}),
        ("claude", {"name": "claude"}),
        ("borg1", {"argv0": "borg1"}),
    ],
)
def test_installed_agent_names_are_recognised(agent: str, fg: dict[str, str]):
    assert chain_ctl._foreground_is_agent({"foreground": fg}, agent)
    assert not chain_ctl._foreground_is_agent({"foreground": {"argv0": agent + "x"}}, agent)
    assert not chain_ctl._foreground_is_agent({"foreground": {"argv0": "vim"}}, agent)


@pytest.mark.parametrize(
    ("screen", "typed"),
    [
        ("  ❯ /exit      Exit the CLI\n────\n❯ /exit\n────\n  auto mode on", True),  # claude
        ("────\n> /exit\n────\n> /exit  Exit the CLI\n  esc to cancel", True),  # agy
        ("› /exit  exit Codex\n› /exit\n  GPT", True),  # codex
        ("── Voice input ──\n❯ /exit\n  /exit  Quit when idle", True),  # muse
        ("┌ Input (Enter: send) ──\n│/exit          │\n└────", True),  # borg1
        ("❯ my draft/exit", False),
        ("❯ first line\n  /exit", False),
        ("┌ Input (Enter: send) ──\n│first line │\n│/exit │\n└────", False),
        ("  ❯ /exit      Exit the CLI", False),
        ("❯ /exit now", False),
    ],
)
def test_only_an_input_box_holding_exactly_exit_is_submitted(screen: str, typed: bool):
    assert bool(chain_ctl.EXIT_TYPED_RE.search(screen)) is typed


def test_truncated_history_is_not_accepted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    fake = tmp_path / "rex"
    fake.write_text("#!/bin/sh\nyes line | head -c 5000\n")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    att = {"rex_session_id": "s", "rex_block_id": "b", "evidence_dir": str(tmp_path)}
    assert chain_ctl._save_tab_history(att) == str(tmp_path / "tab-history.txt")
    (tmp_path / "tab-history.txt").unlink()
    monkeypatch.setattr(chain_ctl, "TAB_HISTORY_MAX_BYTES", 1000)
    assert chain_ctl._save_tab_history(att) is None and not (tmp_path / "tab-history.txt").exists()
