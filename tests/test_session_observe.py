"""Isolated offline unit & contract tests for plugins/session/skills/session-observe."""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "plugins" / "session" / "skills" / "session-observe" / "scripts"
CLI_BIN = SCRIPTS_DIR / "session-observe"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from session_observe.approve import execute_verified_approval  # noqa: E402
from session_observe.done import (  # noqa: E402
    check_pr_merge_readiness,
    collect_brot_db,
    evaluate_window_done,
    inspect_git_dir,
    match_brot_objects_for_window,
    mine_pr_refs,
    parse_transcript_summary,
)
from session_observe.prompts import (  # noqa: E402
    classify_capture,
    evaluate_approval_policy,
    is_narrow_bookkeeping_tool,
    parse_menu_options,
)
from session_observe.rex_io import (  # noqa: E402
    check_observer_cwd_hazard,
    detect_tool_name,
    parse_process_rpc,
    redact,
)
from session_observe.wait import wait_for_transcript_activity  # noqa: E402


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(cwd), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip()


def _make_git_repo_with_worktree(tmp_path: Path) -> tuple[Path, Path, Path]:
    origin = tmp_path / "origin.git"
    _git(tmp_path, "init", "--bare", str(origin))
    main_repo = tmp_path / "demo"
    _git(tmp_path, "clone", str(origin), str(main_repo))
    _git(main_repo, "config", "user.name", "Test User")
    _git(main_repo, "config", "user.email", "test@example.com")
    _git(main_repo, "checkout", "-b", "main")
    (main_repo / "README.md").write_text("# demo\n", encoding="utf-8")
    _git(main_repo, "add", "README.md")
    _git(main_repo, "commit", "-m", "chore: init")
    _git(main_repo, "push", "-u", "origin", "main")
    _git(origin, "symbolic-ref", "HEAD", "refs/heads/main")
    _git(main_repo, "remote", "set-head", "origin", "main")

    wt = tmp_path / "demo-feat"
    _git(main_repo, "worktree", "add", str(wt), "-b", "feat/demo", "origin/main")
    return origin, main_repo, wt


# ---------------------------------------------------------------------------
# 1. CLI contract tests (Small-CLI minimal tier)
# ---------------------------------------------------------------------------


def test_cli_version_and_help() -> None:
    p_ver = subprocess.run([sys.executable, str(CLI_BIN), "--version"], capture_output=True, text=True)
    assert p_ver.returncode == 0
    assert "session-observe 0.1.0" in p_ver.stdout

    p_help = subprocess.run([sys.executable, str(CLI_BIN), "--help"], capture_output=True, text=True)
    assert p_help.returncode == 0
    for cmd in ("resolve", "scan", "approve", "check-done", "status", "wait"):
        assert cmd in p_help.stdout


def test_cli_usage_error_emits_structured_json() -> None:
    p = subprocess.run([sys.executable, str(CLI_BIN), "scan", "--unknown-flag"], capture_output=True, text=True)
    assert p.returncode == 2
    payload = json.loads(p.stdout)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "USAGE_ERROR"


# ---------------------------------------------------------------------------
# 2. Rex RPC normalization, redaction, and CWD hazard detection (O4)
# ---------------------------------------------------------------------------


def test_parse_process_rpc_and_tool_detection() -> None:
    rpc = {
        "last_exit": None,
        "child": {"pid": 100, "name": "login", "path": "/usr/bin/login"},
        "foreground": {
            "pid": 200,
            "name": "agy",
            "path": "/opt/local/bin/agy",
            "argv0": "agy",
            "cwd": "/tmp/demo",
        },
        "ancestors": [{"pid": 150, "name": "zsh", "cwd": "/tmp"}],
    }
    parsed = parse_process_rpc(rpc)
    assert parsed["cwd"] == "/tmp/demo"
    assert parsed["fg_pid"] == 200
    assert parsed["ch_pid"] == 100
    assert parsed["tool"] == "agy"
    assert detect_tool_name({"argv0": "-zsh"}) == "shell"
    assert detect_tool_name({"path": "/usr/local/bin/claude"}) == "claude"
    assert detect_tool_name({"path": "/usr/local/bin/borg1"}) == "borg1"


def test_redact_strips_tokens_and_keys() -> None:
    sample = "Authorization: Bearer abcdef1234567890abcdef123456 token=supersecretvalue123 ghp_1234567890abcdefghij123456"
    cleaned = redact(sample)
    assert "abcdef1234567890" not in cleaned
    assert "supersecretvalue123" not in cleaned
    assert "ghp_1234567890" not in cleaned
    assert cleaned.count("[REDACTED]") == 3


def test_observer_cwd_hazard_detects_watched_worktree(tmp_path: Path) -> None:
    _, main_repo, wt = _make_git_repo_with_worktree(tmp_path)
    # Inside watched linked worktree -> hazard True
    h_bad = check_observer_cwd_hazard([str(wt)], observer_cwd=str(wt))
    assert h_bad["hazard"] is True
    assert h_bad["matching_worktree"] == os.path.realpath(str(wt))

    # Inside canonical main repo -> hazard False (not a removable linked worktree)
    h_main = check_observer_cwd_hazard([str(wt)], observer_cwd=str(main_repo))
    assert h_main["hazard"] is False

    # Outside any watched worktree -> hazard False
    h_ok = check_observer_cwd_hazard([str(wt)], observer_cwd=str(tmp_path))
    assert h_ok["hazard"] is False


# ---------------------------------------------------------------------------
# 3. Prompt classification & Hybrid / Option 1 / Option 2 policy (O2)
# ---------------------------------------------------------------------------


SHELL_CMD_PROMPT = """\
Requesting permission for:
   cargo test --workspace --locked

Run this command?
> 1. Yes, run command
  2. Yes, and always allow in this conversation for commands that start with 'cargo test'
  3. Yes, and always allow for commands that start with 'cargo test' (Persist to settings.json)
  4. No, tell the model what to do instead
"""

BOOKKEEPING_TOOL_PROMPT = """\
Requesting permission for:
   tool:update_steps

Grant requested permission?
> 1. Yes, grant permission
  2. Yes, and always grant permission for 'tool:update_steps' in this conversation
  3. Yes, and always grant permission for 'tool:update_steps' (Persist to settings.json)
  4. No, deny permission
"""

RECOMMENDED_QUESTION_PROMPT = """\
How should we proceed with the local benchmark?
> 1. Run focused unit tests first (Recommended)
  2. Run full slow integration matrix
  3. Skip tests
"""

PR_MERGE_PROMPT = """\
Requesting permission for:
   gh pr merge 42 --merge --match-head-commit abc1234

Run this command?
> 1. Yes, run command
  2. Yes, and always allow in this conversation for commands that start with 'gh pr merge'
  3. Yes, and always allow (Persist to settings.json)
  4. No, cancel
"""

DESTRUCTIVE_PROMPT = """\
Requesting permission for:
   rm -rf ./build && git reset --hard origin/main

Run this command?
> 1. Yes, run command
  2. Yes, and always allow in this conversation for commands that start with 'rm'
  3. No, cancel
"""


def test_hybrid_policy_selects_opt1_for_shell_and_opt2_for_bookkeeping() -> None:
    cl_shell = classify_capture(SHELL_CMD_PROMPT)
    assert cl_shell["state"] == "blocked_permission_cmd"
    assert "cargo test --workspace --locked" in cl_shell["subject"]
    pol_shell = evaluate_approval_policy(cl_shell, option_mode="hybrid")
    assert pol_shell["decision"] == "APPROVE"
    assert pol_shell["target_option"] == 1

    cl_tool = classify_capture(BOOKKEEPING_TOOL_PROMPT)
    assert cl_tool["state"] == "blocked_permission_tool"
    assert is_narrow_bookkeeping_tool(cl_tool["subject"], cl_tool["options"])
    pol_tool = evaluate_approval_policy(cl_tool, option_mode="hybrid")
    assert pol_tool["decision"] == "APPROVE"
    assert pol_tool["target_option"] == 2
    assert "in this conversation" in pol_tool["target_option_text"]


def test_option1_and_option2_override_modes() -> None:
    cl_tool = classify_capture(BOOKKEEPING_TOOL_PROMPT)
    pol_opt1 = evaluate_approval_policy(cl_tool, option_mode="option1")
    assert pol_opt1["decision"] == "APPROVE"
    assert pol_opt1["target_option"] == 1

    cl_shell = classify_capture(SHELL_CMD_PROMPT)
    pol_opt2 = evaluate_approval_policy(cl_shell, option_mode="option2")
    assert pol_opt2["decision"] == "APPROVE"
    assert pol_opt2["target_option"] == 2


def test_option2_refuses_persist_settings_and_falls_back_to_opt1() -> None:
    weird_prompt = """\
Requesting permission for:
   tool:update_steps

Grant requested permission?
> 1. Yes, grant permission
  2. Yes, and always allow (Persist to settings.json)
  3. No, deny
"""
    cl = classify_capture(weird_prompt)
    pol = evaluate_approval_policy(cl, option_mode="option2")
    assert pol["decision"] == "APPROVE"
    assert pol["target_option"] == 1


def test_routine_recommended_question_auto_selects_default() -> None:
    cl = classify_capture(RECOMMENDED_QUESTION_PROMPT)
    assert cl["state"] == "blocked_question_default"
    pol = evaluate_approval_policy(cl, option_mode="hybrid")
    assert pol["decision"] == "APPROVE"
    assert pol["target_option"] == 1
    assert "(Recommended)" in pol["target_option_text"]


def test_open_ended_question_and_destructive_commands_always_held() -> None:
    open_q = """\
Which pricing tier should we ship for customers?
> 1. Starter ($9/mo)
  2. Pro ($29/mo)
"""
    cl_open = classify_capture(open_q)
    assert cl_open["state"] == "blocked_question_open"
    assert evaluate_approval_policy(cl_open)["decision"] == "HOLD"

    cl_dest = classify_capture(DESTRUCTIVE_PROMPT)
    pol_dest = evaluate_approval_policy(cl_dest, allow_merge=True)
    assert pol_dest["decision"] == "HOLD"
    assert any("recursive force delete" in r for r in pol_dest["risk_flags"])


def test_force_worktree_remove_and_branch_force_delete_held_even_with_allow_merge() -> None:
    for cmd in ("git worktree remove --force /tmp/wt", "git branch -D feat/old"):
        cap = f"Requesting permission for:\n   {cmd}\n\nRun this command?\n> 1. Yes, run command\n  2. No, cancel\n"
        cl = classify_capture(cap)
        pol = evaluate_approval_policy(cl, allow_merge=True)
        assert pol["decision"] == "HOLD"


def test_pr_merge_held_by_default_and_gated_by_readiness_when_allowed() -> None:
    cl = classify_capture(PR_MERGE_PROMPT)
    # Default: held
    pol_default = evaluate_approval_policy(cl, allow_merge=False)
    assert pol_default["decision"] == "HOLD"
    assert "gh pr merge" in pol_default["risk_flags"]

    # --allow-merge without verified readiness: held (fail-closed O2)
    pol_no_ready = evaluate_approval_policy(cl, allow_merge=True, pr_merge_readiness=None)
    assert pol_no_ready["decision"] == "HOLD"

    # --allow-merge with failing checks: held
    bad_ready = check_pr_merge_readiness(
        {
            "repo": "acme/demo",
            "number": 42,
            "state": "OPEN",
            "isDraft": False,
            "mergeable": "MERGEABLE",
            "unresolved_thread_count": 0,
            "failing_checks": ["ci/test"],
            "pending_checks": [],
        }
    )
    assert bad_ready["ready"] is False
    assert evaluate_approval_policy(cl, allow_merge=True, pr_merge_readiness=bad_ready)["decision"] == "HOLD"

    # --allow-merge with verified green readiness: approved with Option 1
    good_ready = check_pr_merge_readiness(
        {
            "repo": "acme/demo",
            "number": 42,
            "state": "OPEN",
            "isDraft": False,
            "mergeable": "MERGEABLE",
            "unresolved_thread_count": 0,
            "failing_checks": [],
            "pending_checks": [],
        }
    )
    assert good_ready["ready"] is True
    pol_ok = evaluate_approval_policy(cl, allow_merge=True, pr_merge_readiness=good_ready)
    assert pol_ok["decision"] == "APPROVE"
    assert pol_ok["target_option"] == 1


def test_monitor_only_holds_everything() -> None:
    cl = classify_capture(SHELL_CMD_PROMPT)
    pol = evaluate_approval_policy(cl, monitor_only=True)
    assert pol["decision"] == "HOLD"
    assert "monitor_only" in pol["risk_flags"]


def test_stale_menu_above_idle_prompt_not_misclassified_as_blocked() -> None:
    stale_scrollback = """\
1. First item in report
2. Second item in report
All steps completed cleanly.
>
? for shortcuts
"""
    cl = classify_capture(stale_scrollback, program_state="idle")
    assert cl["state"] == "idle_candidate"
    assert parse_menu_options(stale_scrollback.splitlines()) != [] or cl["state"] == "idle_candidate"


# ---------------------------------------------------------------------------
# 4. Pre-send O1 verification, cursor checks, and O6 receipts
# ---------------------------------------------------------------------------


def test_approve_refuses_caller_self_block() -> None:
    res = execute_verified_approval(
        session_id="session:1",
        session_label="demo",
        window_id="window:1",
        window_label="self",
        block_id="block:self",
        expected_fingerprint="abc",
        caller_identity={"excluded_blocks": ["block:self"]},
    )
    assert res["ok"] is False
    assert res["status"] == "REFUSED_SELF"
    assert res["keys_sent"] == []


def test_approve_aborts_on_fingerprint_drift_o1() -> None:
    keys: list[str] = []
    res = execute_verified_approval(
        session_id="session:1",
        session_label="demo",
        window_id="window:2",
        window_label="worker",
        block_id="block:worker",
        expected_fingerprint="stale-fingerprint-000",
        capture_fn=lambda sid, bid: (True, SHELL_CMD_PROMPT, ""),
        send_key_fn=lambda sid, bid, k: (keys.append(k) or True, ""),
        sleep_fn=lambda _: None,
        caller_identity={"excluded_blocks": ["block:self"]},
    )
    assert res["ok"] is False
    assert res["status"] == "DRIFTED"
    assert keys == []


def test_approve_navigates_and_verifies_option2_for_hybrid_bookkeeping() -> None:
    cl = classify_capture(BOOKKEEPING_TOOL_PROMPT)
    moved_prompt = BOOKKEEPING_TOOL_PROMPT.replace("> 1. Yes, grant permission", "  1. Yes, grant permission").replace(
        "  2. Yes, and always grant", "> 2. Yes, and always grant"
    )
    cleared_screen = "⠋ Updating steps...\nesc to cancel\n"
    captures = [BOOKKEEPING_TOOL_PROMPT, moved_prompt, cleared_screen]
    sent: list[str] = []

    res = execute_verified_approval(
        session_id="session:1",
        session_label="T3-brot-reqs",
        window_id="window:2",
        window_label="pi-harness",
        block_id="block:worker",
        expected_fingerprint=cl["fingerprint"],
        option_mode="hybrid",
        capture_fn=lambda sid, bid: (True, captures.pop(0), ""),
        send_key_fn=lambda sid, bid, k: (sent.append(k) or True, ""),
        sleep_fn=lambda _: None,
        caller_identity={"excluded_blocks": ["block:self"]},
    )
    assert res["ok"] is True
    assert res["status"] == "APPROVED"
    assert sent == ["down", "enter"]
    assert res["option_number"] == 2
    assert res["verified_cleared"] is True
    assert "T3-brot-reqs" in res["receipt_markdown"]
    assert "pi-harness" in res["receipt_markdown"]
    assert "tool:update_steps" in res["receipt_markdown"]
    assert "2. Yes, and always grant permission for 'tool:update_steps' in this conversation" in res["receipt_markdown"]


def test_approve_aborts_before_enter_if_cursor_lands_on_persist_settings() -> None:
    cl = classify_capture(BOOKKEEPING_TOOL_PROMPT)
    # Simulate cursor overshooting onto Option 3 (Persist to settings.json)
    overshot = BOOKKEEPING_TOOL_PROMPT.replace("> 1. Yes, grant permission", "  1. Yes, grant permission").replace(
        "  3. Yes, and always grant", "> 3. Yes, and always grant"
    )
    captures = [BOOKKEEPING_TOOL_PROMPT, overshot]
    sent: list[str] = []

    res = execute_verified_approval(
        session_id="session:1",
        session_label="T3-brot-reqs",
        window_id="window:2",
        window_label="pi-harness",
        block_id="block:worker",
        expected_fingerprint=cl["fingerprint"],
        option_mode="hybrid",
        capture_fn=lambda sid, bid: (True, captures.pop(0), ""),
        send_key_fn=lambda sid, bid, k: (sent.append(k) or True, ""),
        sleep_fn=lambda _: None,
        caller_identity={"excluded_blocks": ["block:self"]},
    )
    assert res["ok"] is False
    assert res["status"] == "CURSOR_MISMATCH"
    assert sent == ["down"]  # NEVER pressed enter!


# ---------------------------------------------------------------------------
# 5. Fail-closed O3 completion gate & O5 degraded-probe honesty
# ---------------------------------------------------------------------------


def test_done_gate_refuses_when_open_pr_worktree_dirty_or_brot_remains(tmp_path: Path) -> None:
    _, main_repo, wt = _make_git_repo_with_worktree(tmp_path)
    gi_wt = inspect_git_dir(str(wt))
    assert gi_wt["is_worktree"] is True

    # Open PR + sole worktree -> INCOMPLETE
    res = evaluate_window_done(
        session_label="demo-sess",
        window_label="feat-tab",
        pane_state="idle_candidate",
        transcript_summary={"present": True, "age_seconds": 180.0, "mtime": "2026-12-19T12:00:00Z", "unreadable": False},
        git_infos=[gi_wt],
        related_prs=[{"repo": "acme/demo", "number": 12, "state": "OPEN", "mergeable": "MERGEABLE"}],
        probes={"rex": {"status": "ok"}, "github": {"status": "ok"}, "brot": {"status": "ok"}},
    )
    assert res["done"] is False
    assert res["status"] == "INCOMPLETE"
    assert any("PR acme/demo#12 is still OPEN" in r for r in res["blocking_reasons"])
    assert any("linked worktree still exists" in r for r in res["blocking_reasons"])

    # Active brot.db object -> INCOMPLETE even when git checkout is clean
    gi_main = inspect_git_dir(str(main_repo))
    res_brot = evaluate_window_done(
        session_label="demo-sess",
        window_label="feat-tab",
        pane_state="idle_candidate",
        transcript_summary={"present": True, "age_seconds": 180.0, "mtime": "2026-12-19T12:00:00Z", "unreadable": False},
        git_infos=[gi_main],
        matched_brot=[{"id": "obj_99", "locator_key": f"worktree:{wt}", "exists_on_disk": True}],
        probes={"rex": {"status": "ok"}, "github": {"status": "ok"}, "brot": {"status": "ok"}},
    )
    assert res_brot["done"] is False
    assert any("brot.db" in r for r in res_brot["blocking_reasons"])


def test_done_gate_passes_with_full_evidence_after_merge_and_cleanup(tmp_path: Path) -> None:
    _, main_repo, wt = _make_git_repo_with_worktree(tmp_path)
    # Remove worktree to simulate clean post-merge cleanup
    _git(main_repo, "worktree", "remove", str(wt))
    gi_removed = inspect_git_dir(str(wt))
    gi_main = inspect_git_dir(str(main_repo))

    res = evaluate_window_done(
        session_label="demo-sess",
        window_label="feat-tab",
        pane_state="idle_candidate",
        transcript_summary={"present": True, "age_seconds": 150.0, "mtime": "2026-12-19T12:00:00Z", "unreadable": False},
        git_infos=[gi_removed, gi_main],
        related_prs=[{"repo": "acme/demo", "number": 12, "state": "MERGED", "mergedAt": "2026-12-19T11:55:00Z"}],
        matched_brot=[],
        probes={"rex": {"status": "ok"}, "github": {"status": "ok"}, "brot": {"status": "ok"}},
    )
    assert res["done"] is True
    assert res["status"] == "WORK_COMPLETE"
    assert "acme/demo#12" in res["why_done"]
    assert any("MERGED" in e for e in res["evidence"])
    assert any("removed from disk" in e for e in res["evidence"])
    assert "**Window Done:** `demo-sess` / `feat-tab`" in res["done_markdown"]
    assert "**Why done:**" in res["done_markdown"]
    assert "**Evidence:**" in res["done_markdown"]


def test_done_gate_refuses_on_degraded_probes_and_recent_transcript_o5(tmp_path: Path) -> None:
    _, _, wt = _make_git_repo_with_worktree(tmp_path)
    gi_wt = inspect_git_dir(str(wt))

    # Recent transcript (<60s) -> INCOMPLETE
    res_recent = evaluate_window_done(
        session_label="demo",
        window_label="tab",
        pane_state="idle_candidate",
        transcript_summary={"present": True, "age_seconds": 15.0, "unreadable": False},
        probes={"rex": {"status": "ok"}},
    )
    assert res_recent["done"] is False
    assert any("15s ago" in r for r in res_recent["blocking_reasons"])

    # Unreadable transcript -> DEGRADED (O5)
    res_unreadable = evaluate_window_done(
        session_label="demo",
        window_label="tab",
        pane_state="idle_candidate",
        transcript_summary={"present": True, "unreadable": True},
        probes={"rex": {"status": "ok"}},
    )
    assert res_unreadable["done"] is False
    assert res_unreadable["status"] == "DEGRADED"

    # Degraded GitHub probe on worktree -> DEGRADED (O5)
    res_gh = evaluate_window_done(
        session_label="demo",
        window_label="tab",
        pane_state="idle_candidate",
        transcript_summary={"present": True, "age_seconds": 200.0, "unreadable": False},
        git_infos=[gi_wt],
        probes={"rex": {"status": "ok"}, "github": {"status": "error", "reason": "rate limited"}},
    )
    assert res_gh["done"] is False
    assert res_gh["status"] == "DEGRADED"


def test_done_gate_ignores_stale_tui_working_heartbeat_when_transcript_quiet() -> None:
    res = evaluate_window_done(
        session_label="demo",
        window_label="tab",
        pane_state="idle_candidate",
        program_state="working",  # stale TUI heartbeat
        transcript_summary={"present": True, "age_seconds": 300.0, "mtime": "2026-12-19T12:00:00Z", "unreadable": False},
        probes={"rex": {"status": "ok"}, "github": {"status": "ok"}, "brot": {"status": "absent"}},
    )
    assert res["done"] is True
    assert res["status"] == "WORK_COMPLETE"


def test_done_gate_stop_modes_stop_on_idle_and_until_closed(tmp_path: Path) -> None:
    _, _, wt = _make_git_repo_with_worktree(tmp_path)
    gi_wt = inspect_git_dir(str(wt))

    res_idle = evaluate_window_done(
        session_label="demo",
        window_label="tab",
        pane_state="idle_candidate",
        stop_mode="stop_on_idle",
        transcript_summary={"present": True, "age_seconds": 120.0, "mtime": "2026-12-19T12:00:00Z", "unreadable": False},
        git_infos=[gi_wt],
        probes={"rex": {"status": "ok"}},
    )
    assert res_idle["done"] is True

    res_closed_still_open = evaluate_window_done(
        session_label="demo",
        window_label="tab",
        pane_state="idle_candidate",
        stop_mode="until_closed",
    )
    assert res_closed_still_open["done"] is False

    res_closed_gone = evaluate_window_done(
        session_label="demo",
        window_label="tab",
        window_gone=True,
        stop_mode="until_closed",
    )
    assert res_closed_gone["done"] is True


# ---------------------------------------------------------------------------
# 6. Synthetic PR URL filtering, brot.db matching, transcript parsing, and wait
# ---------------------------------------------------------------------------


def test_mine_pr_refs_filters_placeholders() -> None:
    text = (
        "See https://github.com/o/x/pull/1 and https://github.com/owner/repo/pull/9 "
        "and https://github.com/smorinlabs/demo-app/pull/42"
    )
    assert mine_pr_refs(text) == ["smorinlabs/demo-app#42"]


def test_collect_and_match_brot_db(tmp_path: Path) -> None:
    _, _, wt = _make_git_repo_with_worktree(tmp_path)
    db_path = tmp_path / "brot.db"
    con = sqlite3.connect(str(db_path))
    con.execute(
        "CREATE TABLE objects (id TEXT, type TEXT, subtype TEXT, locator_key TEXT, status TEXT, orphaned INTEGER)"
    )
    con.execute(
        "INSERT INTO objects VALUES (?, 'worktree', 'git', ?, 'active', 0)",
        ("obj_1", f"worktree:{wt}"),
    )
    con.execute(
        "INSERT INTO objects VALUES (?, 'worktree', 'git', ?, 'cleaned', 0)",
        ("obj_2", f"worktree:{wt}"),
    )
    con.commit()
    con.close()

    objs, probe = collect_brot_db(db_path)
    assert probe["status"] == "ok"
    assert len(objs) == 1
    assert objs[0]["id"] == "obj_1"
    assert objs[0]["exists_on_disk"] is True

    gi_wt = inspect_git_dir(str(wt))
    matched = match_brot_objects_for_window(objs, [gi_wt])
    assert [m["id"] for m in matched] == ["obj_1"]


def test_parse_transcript_summary_and_wait_detects_write(tmp_path: Path) -> None:
    tp = tmp_path / "transcript.jsonl"
    tp.write_text('{"role":"assistant","text":"Opened https://github.com/smorinlabs/demo/pull/7"}\n', encoding="utf-8")
    summary = parse_transcript_summary(str(tp))
    assert summary["present"] is True
    assert summary["unreadable"] is False
    assert summary["mined_prs"] == ["smorinlabs/demo#7"]

    def _append_soon() -> None:
        time.sleep(0.15)
        with tp.open("a", encoding="utf-8") as fh:
            fh.write('{"role":"user","text":"continue"}\n')

    t = threading.Thread(target=_append_soon, daemon=True)
    t.start()
    w = wait_for_transcript_activity([str(tp)], timeout_seconds=3.0)
    t.join(timeout=2.0)
    assert w["ok"] is True
    assert w["triggered"] is True
    assert str(tp) in w["changed_paths"]
