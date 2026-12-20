"""Isolated offline unit & contract tests for plugins/session/skills/session-sweep."""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "plugins" / "session" / "skills" / "session-sweep" / "scripts"
CLI_BIN = SCRIPTS_DIR / "session-sweep"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from session_sweep.collect import (  # noqa: E402
    build_clusters,
    classify_tier0,
    collect_brot_db,
    compute_collisions_and_churn,
    detect_tool_name,
    detect_unsent_prompt_draft,
    filter_agy_uuids,
    inspect_git_dir,
    is_blank_shell_capture,
    mine_existing_git_dirs,
    parse_etime_seconds,
    parse_transcript_summary,
)
from session_sweep.fresh import backup_dirty, check_fresh, render_tables_markdown  # noqa: E402
from session_sweep.verify import verify_verdicts  # noqa: E402


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(cwd), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip()


def _make_git_repo_with_worktree(tmp_path: Path) -> tuple[Path, Path, Path]:
    """Create bare origin + main clone + linked feature worktree in tmp_path."""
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
    assert "session-sweep 0.1.0" in p_ver.stdout

    p_help = subprocess.run([sys.executable, str(CLI_BIN), "--help"], capture_output=True, text=True)
    assert p_help.returncode == 0
    for cmd in ("collect", "clusters", "verify", "render-tables", "check-fresh", "backup-dirty"):
        assert cmd in p_help.stdout


def test_cli_usage_error_emits_structured_json() -> None:
    p = subprocess.run([sys.executable, str(CLI_BIN), "verify", "--unknown-flag"], capture_output=True, text=True)
    assert p.returncode == 2
    payload = json.loads(p.stdout)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "USAGE_ERROR"


# ---------------------------------------------------------------------------
# 2. Collector primitives & anomaly/transcript helpers
# ---------------------------------------------------------------------------


def test_parse_etime_seconds() -> None:
    assert parse_etime_seconds("05:30") == 330
    assert parse_etime_seconds("02:10:05") == 7805
    assert parse_etime_seconds("30-23:23:00") == 30 * 86400 + 23 * 3600 + 23 * 60
    assert parse_etime_seconds("bad") == 0


def test_detect_tool_name() -> None:
    assert detect_tool_name({"argv0": "claude", "name": "2.1.325"}) == "claude"
    assert detect_tool_name({"argv0": "/opt/bin/codex"}) == "codex"
    assert detect_tool_name({"argv0": "agy"}) == "agy"
    assert detect_tool_name({"argv0": "borg1"}) == "borg1"
    assert detect_tool_name({"argv0": "/opt/bin/herdr"}) == "herdr"
    assert detect_tool_name({"argv0": "-zsh"}) == "shell"


def test_unsent_prompt_draft_and_blank_shell() -> None:
    tui_with_draft = "\n".join(
        [
            "Some assistant answer.",
            "────────────────────────",
            "❯ Can nix run without root daemon?",
            "────────────────────────",
            "? for shortcuts",
        ]
    )
    assert detect_unsent_prompt_draft(tui_with_draft) == "Can nix run without root daemon?"

    tui_empty = "\n".join(["Answer done.", "────────", "> ", "────────"])
    assert detect_unsent_prompt_draft(tui_empty) is None

    assert is_blank_shell_capture("Last login: Fri Dec 18 07:28:46 on ttys095\ndev@host repo %\n") is True
    assert is_blank_shell_capture("dev@host repo % git status\nOn branch main\ndev@host repo %\n") is False


def test_filter_agy_uuids_drops_crash_logs(tmp_path: Path) -> None:
    brain = tmp_path / "brain"
    real_id = "11111111-2222-3333-4444-555555555555"
    crash_id = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    (brain / real_id).mkdir(parents=True)
    assert filter_agy_uuids([crash_id, real_id], agy_brain_dir=brain) == [real_id]


def test_parse_transcript_summary_extracts_turns_prs_and_unreadable(tmp_path: Path) -> None:
    tfile = tmp_path / "transcript.jsonl"
    lines = [
        json.dumps(
            {
                "source": "USER_EXPLICIT",
                "type": "USER_INPUT",
                "timestamp": "2026-12-19T05:00:00Z",
                "content": "<USER_REQUEST>\nFix PR https://github.com/org/repo/pull/42\n</USER_REQUEST>",
            }
        ),
        json.dumps(
            {
                "source": "MODEL",
                "type": "PLANNER_RESPONSE",
                "timestamp": "2026-12-19T05:05:00Z",
                "content": "Merged https://github.com/org/repo/pull/42 and token gho_1234567890123456789012345.",
            }
        ),
    ]
    tfile.write_text("\n".join(lines) + "\n", encoding="utf-8")
    summary = parse_transcript_summary(str(tfile), now_ts=time.time() + 10)
    assert summary["present"] is True
    assert summary["unreadable"] is False
    assert summary["mined_prs"] == ["org/repo#42"]
    assert "[REDACTED]" in summary["tail_turns"][-1]["text"]
    assert "gho_1234567890123456789012345" not in summary["tail_turns"][-1]["text"]

    bad = tmp_path / "corrupt.jsonl"
    bad.write_text("{not valid json\nstill broken\n", encoding="utf-8")
    bad_sum = parse_transcript_summary(str(bad))
    assert bad_sum["unreadable"] is True


def test_inspect_git_dir_and_mine_existing_git_dirs(tmp_path: Path) -> None:
    _, main_repo, wt = _make_git_repo_with_worktree(tmp_path)
    mig_dir = wt / "src" / "migrations"
    mig_dir.mkdir(parents=True)
    (mig_dir / "011_feature.sql").write_text("SELECT 1;\n", encoding="utf-8")
    _git(wt, "add", ".")
    _git(wt, "commit", "-m", "feat: add migration")
    (wt / "untracked.txt").write_text("draft\n", encoding="utf-8")

    gi = inspect_git_dir(str(wt))
    assert gi["is_git"] is True
    assert gi["is_worktree"] is True
    assert gi["branch"] == "feat/demo"
    assert gi["ahead"] == 1
    assert gi["dirty_count"] == 1
    assert gi["is_ancestor_of_origin_default"] is False
    assert "src/migrations/011_feature.sql" in gi["migration_files"]

    mined = mine_existing_git_dirs(f"Working inside {wt} and ignoring {tmp_path / 'nonexistent'}")
    assert mined == [os.path.realpath(wt)]


def test_collect_brot_db_read_only(tmp_path: Path) -> None:
    wt_exists = tmp_path / "live-wt"
    wt_exists.mkdir()
    wt_gone = tmp_path / "gone-wt"
    db_path = tmp_path / "brot.db"
    con = sqlite3.connect(db_path)
    con.execute(
        "CREATE TABLE objects (id INTEGER PRIMARY KEY, type TEXT, subtype TEXT, locator_key TEXT, status TEXT, orphaned INTEGER)"
    )
    con.execute("INSERT INTO objects VALUES (1, 'worktree', NULL, ?, 'active', 0)", (f"worktree:{wt_exists}?repo=/tmp/r/.git",))
    con.execute("INSERT INTO objects VALUES (2, 'worktree', NULL, ?, 'active', 1)", (f"worktree:{wt_gone}?repo=/tmp/r/.git",))
    con.execute("INSERT INTO objects VALUES (3, 'branch', NULL, 'branch:/tmp/r/.git#refs/heads/done', 'cleaned', 0)")
    con.commit()
    con.close()

    objs, probe = collect_brot_db(db_path)
    assert probe["status"] == "ok"
    assert len(objs) == 2
    assert objs[0]["exists_on_disk"] is True
    assert objs[1]["exists_on_disk"] is False

    absent_objs, absent_probe = collect_brot_db(tmp_path / "missing.db")
    assert absent_objs == []
    assert absent_probe["status"] == "absent"


# ---------------------------------------------------------------------------
# 3. Tier-0, Clustering, and Hard Accuracy Guarantees (G1–G5)
# ---------------------------------------------------------------------------


def _base_window(
    idx: int,
    *,
    session: str = "sess-a",
    window: str = "win",
    block_id: str | None = None,
    tool: str = "agy",
    cwd: str = "/tmp/repo",
    program_state: str = "done",
    transcript_age: float | None = 3600.0,
    unreadable: bool = False,
    anomalies: list | None = None,
    brot_objects: list | None = None,
    related_pr_refs: list[str] | None = None,
    fg_pid: int | None = 1000,
    ch_pid: int | None = 900,
    last_exit: dict | None = None,
    blank_shell: bool = False,
    unsent_draft: str | None = None,
) -> dict:
    bid = block_id or f"block:{idx:04d}"
    return {
        "index": idx,
        "session_id": f"session:{session}",
        "session_label": session,
        "window_id": f"window:{idx:04d}",
        "window_label": window,
        "related_pr_refs": related_pr_refs or [],
        "brot_objects": brot_objects or [],
        "tier0": None,
        "blocks": [
            {
                "block_id": bid,
                "tool": tool,
                "fg_pid": fg_pid,
                "ch_pid": ch_pid,
                "fg_etime_seconds": 600,
                "last_exit": last_exit,
                "cwd": cwd,
                "title": window,
                "program_state": program_state,
                "program_msg": "",
                "program_updated_at": "2026-12-19T00:00:00Z",
                "matched_agent_ids": [],
                "transcript_summary": (
                    {"present": True, "path": f"/tmp/t{idx}.jsonl", "mtime": "2026-12-19T00:00:00Z", "age_seconds": transcript_age, "unreadable": unreadable}
                    if transcript_age is not None or unreadable
                    else {"present": False, "unreadable": False}
                ),
                "scrollback_tail": "",
                "unsent_draft": unsent_draft,
                "blank_shell": blank_shell,
                "anomalies": anomalies or [],
                "mined_prs": [],
                "mined_dirs": [],
            }
        ],
    }


def test_tier0_rules() -> None:
    w_self = _base_window(1, block_id="block:self")
    assert classify_tier0(w_self, self_block_id="block:self", git_by_path={}, brot_by_window=[])["rule"] == "SELF_WINDOW"

    w_exit = _base_window(2, fg_pid=None, ch_pid=None, cwd="", last_exit={"exit_code": 0}, transcript_age=None)
    assert classify_tier0(w_exit, self_block_id=None, git_by_path={}, brot_by_window=[])["rule"] == "EXITED_ONESHOT"

    w_blank = _base_window(3, tool="shell", blank_shell=True, transcript_age=None)
    assert classify_tier0(w_blank, self_block_id=None, git_by_path={}, brot_by_window=[])["rule"] == "BLANK_SHELL"

    w_live = _base_window(4, transcript_age=12.0, program_state="working")
    assert classify_tier0(w_live, self_block_id=None, git_by_path={}, brot_by_window=[])["rule"] == "LIVE_STREAMING"

    w_idle = _base_window(5, transcript_age=900.0, program_state="done")
    assert classify_tier0(w_idle, self_block_id=None, git_by_path={}, brot_by_window=[]) is None


def test_verify_g1_fail_closed_safe_to_close() -> None:
    git_by_path = {
        "/tmp/wt-open-pr": {
            "path": "/tmp/wt-open-pr",
            "exists": True,
            "is_git": True,
            "is_worktree": True,
            "toplevel": "/tmp/wt-open-pr",
            "git_common_dir": "/tmp/r/.git",
            "branch": "feat/open",
            "head_oid": "aaa1111",
            "ahead": 1,
            "behind": 0,
            "is_ancestor_of_origin_default": False,
            "dirty_count": 0,
            "dirty_hash": "clean",
            "github_slug": "org/r",
        },
        "/tmp/wt-merged-still-on-disk": {
            "path": "/tmp/wt-merged-still-on-disk",
            "exists": True,
            "is_git": True,
            "is_worktree": True,
            "toplevel": "/tmp/wt-merged-still-on-disk",
            "git_common_dir": "/tmp/r/.git",
            "branch": "feat/merged",
            "head_oid": "bbb2222",
            "ahead": 0,
            "behind": 0,
            "is_ancestor_of_origin_default": True,
            "dirty_count": 0,
            "dirty_hash": "clean",
            "github_slug": "org/r",
        },
        "/tmp/shared-dirty": {
            "path": "/tmp/shared-dirty",
            "exists": True,
            "is_git": True,
            "is_worktree": False,
            "toplevel": "/tmp/shared-dirty",
            "git_common_dir": "/tmp/shared-dirty/.git",
            "branch": "main",
            "head_oid": "ccc3333",
            "ahead": 0,
            "behind": 0,
            "is_ancestor_of_origin_default": True,
            "dirty_count": 4,
            "dirty_hash": "dirty4",
            "dirty_files": [{"path": "a.md", "mtime": "2026-12-19T00:00:00Z"}],
            "github_slug": "org/shared",
        },
    }
    prs_by_repo = {
        "org/r": [
            {
                "repo": "org/r",
                "number": 10,
                "state": "OPEN",
                "isDraft": False,
                "headRefName": "feat/open",
                "headRefOid": "aaa1111",
                "mergeable": "MERGEABLE",
                "mergeStateStatus": "CLEAN",
                "unresolved_thread_count": 0,
                "failing_checks": [],
                "pending_checks": [],
                "migration_files": [],
            }
        ]
    }
    windows = [
        _base_window(1, cwd="/tmp/wt-open-pr", related_pr_refs=["org/r#10"]),
        _base_window(2, cwd="/tmp/wt-merged-still-on-disk"),
        _base_window(3, cwd="/tmp/shared-dirty"),
        _base_window(4, cwd="/tmp/shared-dirty"),
        _base_window(5, cwd="/tmp/none", program_state="blocked"),
        _base_window(6, cwd="/tmp/none", anomalies=[{"kind": "listening_port", "pid": 55, "socket": "127.0.0.1:8765 (LISTEN)"}]),
    ]
    collisions = compute_collisions_and_churn(windows, git_by_path, prs_by_repo)
    facts = {
        "collected_at": "2026-12-19T12:00:00Z",
        "probes": {"github": {"status": "ok", "errors": {}}},
        "summary": {"brot_active_total": 0},
        "windows": windows,
        "git_by_path": git_by_path,
        "prs_by_repo": prs_by_repo,
        "collisions": collisions,
    }
    # Subagent wrongly labels everything SAFE_TO_CLOSE (except #4 owning dirty files)
    verdicts = [
        {"index": 1, "bucket": "SAFE_TO_CLOSE", "summary": "claimed safe"},
        {"index": 2, "bucket": "SAFE_TO_CLOSE", "summary": "claimed safe"},
        {"index": 3, "bucket": "SAFE_TO_CLOSE", "summary": "non-owner", "dirty_owned_by_other_window": True},
        {"index": 4, "bucket": "BLOCKED_ON_QUESTIONS", "summary": "owns dirty files"},
        {"index": 5, "bucket": "SAFE_TO_CLOSE", "summary": "claimed safe despite modal"},
        {"index": 6, "bucket": "SAFE_TO_CLOSE", "summary": "done report with preview server"},
    ]
    res = verify_verdicts(facts, verdicts)
    assert res["ok"] is True
    by_idx = {i["index"]: i for i in res["items"]}
    # #1 downgraded to 2a ONLY_MERGING_READY because PR #10 is OPEN & green!
    assert by_idx[1]["bucket"] == "ONLY_MERGING_READY"
    # #2 downgraded to ONLY_CLEANUP_LEFT because linked worktree still exists on disk!
    assert by_idx[2]["bucket"] == "ONLY_CLEANUP_LEFT"
    # #3 allowed SAFE_TO_CLOSE because dirty files explicitly owned by #4, with protective caveat!
    assert by_idx[3]["bucket"] == "SAFE_TO_CLOSE"
    assert any("attributed to another window" in c for c in by_idx[3]["caveats"])
    # #5 downgraded to BLOCKED_ON_MANUAL_STEPS due to live blocked modal!
    assert by_idx[5]["bucket"] == "BLOCKED_ON_MANUAL_STEPS"
    # #6 stays SAFE_TO_CLOSE with mandatory listening-server side-effect caveat!
    assert by_idx[6]["bucket"] == "SAFE_TO_CLOSE"
    assert any("8765" in c for c in by_idx[6]["caveats"])


def test_verify_g2_merge_split_and_g3_phantom_active_and_g5_degraded() -> None:
    git_by_path = {
        "/tmp/wt-ready": {
            "path": "/tmp/wt-ready",
            "exists": True,
            "is_git": True,
            "is_worktree": True,
            "toplevel": "/tmp/wt-ready",
            "git_common_dir": "/tmp/r/.git",
            "branch": "feat/ready",
            "head_oid": "111",
            "ahead": 1,
            "behind": 0,
            "is_ancestor_of_origin_default": False,
            "dirty_count": 0,
            "dirty_hash": "clean",
            "github_slug": "org/r",
        },
        "/tmp/wt-prep": {
            "path": "/tmp/wt-prep",
            "exists": True,
            "is_git": True,
            "is_worktree": True,
            "toplevel": "/tmp/wt-prep",
            "git_common_dir": "/tmp/r/.git",
            "branch": "feat/prep",
            "head_oid": "222",
            "ahead": 1,
            "behind": 5,
            "is_ancestor_of_origin_default": False,
            "dirty_count": 0,
            "dirty_hash": "clean",
            "github_slug": "org/r",
        },
    }
    prs_by_repo = {
        "org/r": [
            {
                "repo": "org/r",
                "number": 1,
                "state": "OPEN",
                "isDraft": False,
                "headRefName": "feat/ready",
                "headRefOid": "111",
                "mergeable": "MERGEABLE",
                "mergeStateStatus": "CLEAN",
                "unresolved_thread_count": 0,
                "failing_checks": [],
                "pending_checks": [],
                "migration_files": [],
            },
            {
                "repo": "org/r",
                "number": 2,
                "state": "OPEN",
                "isDraft": False,
                "headRefName": "feat/prep",
                "headRefOid": "222",
                "mergeable": "CONFLICTING",
                "mergeStateStatus": "DIRTY",
                "unresolved_thread_count": 3,
                "failing_checks": [],
                "pending_checks": [],
                "migration_files": [],
            },
        ]
    }
    windows = [
        _base_window(1, cwd="/tmp/wt-ready"),
        _base_window(2, cwd="/tmp/wt-prep"),
        _base_window(3, cwd="/tmp/idle", transcript_age=7200.0, program_state="idle"),
        _base_window(4, cwd="/tmp/bad", unreadable=True),
    ]
    facts = {
        "collected_at": "2026-12-19T12:00:00Z",
        "probes": {"github": {"status": "ok", "errors": {}}},
        "summary": {"brot_active_total": 0},
        "windows": windows,
        "git_by_path": git_by_path,
        "prs_by_repo": prs_by_repo,
        "collisions": compute_collisions_and_churn(windows, git_by_path, prs_by_repo),
    }
    verdicts = [
        {"index": 1, "bucket": "ONLY_MERGING_LEFT", "summary": "ready"},
        {"index": 2, "bucket": "ONLY_MERGING_READY", "summary": "subagent wrongly claimed 2a"},
        {"index": 3, "bucket": "ACTIVE_IN_PROGRESS", "summary": "heartbeat fooled subagent"},
        {"index": 4, "bucket": "SAFE_TO_CLOSE", "summary": "unreadable transcript"},
    ]
    res = verify_verdicts(facts, verdicts)
    by_idx = {i["index"]: i for i in res["items"]}
    assert by_idx[1]["bucket"] == "ONLY_MERGING_READY"
    assert by_idx[2]["bucket"] == "ONLY_MERGING_PREP"  # G2 override
    assert by_idx[3]["bucket"] == "BLOCKED_ON_QUESTIONS"  # G3 heartbeat downgrade
    assert by_idx[4]["bucket"] == "BLOCKED_ON_QUESTIONS"  # G5 unreadable downgrade

    md = render_tables_markdown(res)
    assert "## 2a. Only Merging Left — Ready Now (1)" in md
    assert "## 2b. Only Merging Left — Rebase / Review-Fix First (1)" in md
    assert "G3_HEARTBEAT_PHANTOM_ACTIVE" in md


def test_verify_g4_partition_violation_and_clusters() -> None:
    git_by_path = {
        "/tmp/r": {"path": "/tmp/r", "exists": True, "is_git": True, "git_common_dir": "/tmp/r/.git", "is_worktree": False},
        "/tmp/r-wt": {"path": "/tmp/r-wt", "exists": True, "is_git": True, "git_common_dir": "/tmp/r/.git", "is_worktree": True, "toplevel": "/tmp/r-wt"},
    }
    windows = [_base_window(1, cwd="/tmp/r"), _base_window(2, cwd="/tmp/r-wt")]
    facts = {
        "collected_at": "2026-12-19T12:00:00Z",
        "probes": {"github": {"status": "ok", "errors": {}}},
        "summary": {"brot_active_total": 0},
        "windows": windows,
        "git_by_path": git_by_path,
        "prs_by_repo": {},
        "collisions": {},
    }
    # Both share git_common_dir -> must land in the exact same cluster even with max_per_cluster=1
    clusters = build_clusters(facts, max_per_cluster=1)
    assert len(clusters) == 1
    assert set(clusters[0]["window_indices"]) == {1, 2}

    # Missing index #2 triggers G4 violation
    res = verify_verdicts(facts, [{"index": 1, "bucket": "SAFE_TO_CLOSE"}])
    assert res["ok"] is False
    assert any(v["rule"] == "G4_MISSING" for v in res["violations"])


# ---------------------------------------------------------------------------
# 4. Pre-action freshness lock & reversible patch backup (G6)
# ---------------------------------------------------------------------------


def test_check_fresh_detects_git_and_transcript_drift(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, _, wt = _make_git_repo_with_worktree(tmp_path)
    tfile = tmp_path / "t1.jsonl"
    tfile.write_text('{"role":"assistant","content":"done"}\n', encoding="utf-8")
    gi = inspect_git_dir(str(wt))
    mtime_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(tfile.stat().st_mtime))

    verified = {
        "items": [{"index": 1, "session_label": "s", "window_label": "w"}],
        "fingerprints": {
            "1": {
                "session_id": "session:1",
                "window_id": "window:1",
                "blocks": [
                    {
                        "block_id": "block:1",
                        "program_state": "done",
                        "program_updated_at": "",
                        "transcript_path": str(tfile),
                        "transcript_mtime": mtime_iso,
                        "cwd": str(wt),
                        "git_head": gi["head_oid"],
                        "git_branch": gi["branch"],
                        "git_dirty_hash": gi["dirty_hash"],
                    }
                ],
                "prs": [],
            }
        },
    }
    # Disable rex & gh binaries in PATH for pure offline git+transcript drift check
    monkeypatch.setattr("session_sweep.fresh.shutil.which", lambda _name: None)

    res_ok = check_fresh(verified, [1])
    assert res_ok["ok"] is True
    assert res_ok["safe_to_act"] == [1]

    # Mutate working tree dirt + transcript mtime
    (wt / "new_file.txt").write_text("changed\n", encoding="utf-8")
    os.utime(tfile, (tfile.stat().st_atime + 60, tfile.stat().st_mtime + 60))

    res_drift = check_fresh(verified, [1])
    assert res_drift["ok"] is False
    assert res_drift["safe_to_act"] == []
    assert len(res_drift["drifted"]) == 1
    joined = " ".join(res_drift["drifted"][0]["changes"])
    assert "Working tree dirt changed" in joined
    assert "Transcript updated" in joined


def test_backup_dirty_saves_worktree_and_stash_patches(tmp_path: Path) -> None:
    _, main_repo, wt = _make_git_repo_with_worktree(tmp_path)
    (wt / "README.md").write_text("# modified\n", encoding="utf-8")
    (wt / "scratch.tmp").write_text("extra\n", encoding="utf-8")

    (main_repo / "README.md").write_text("# stashed\n", encoding="utf-8")
    _git(main_repo, "stash", "push", "-m", "test-stash")

    out_dir = tmp_path / "backups"
    res = backup_dirty(out_dir=str(out_dir), worktree=str(wt), stash_repo=str(main_repo))
    assert res["ok"] is True
    assert len(res["backups"]) == 2
    wt_bk, st_bk = res["backups"]
    assert Path(wt_bk["patch_path"]).is_file()
    assert "# modified" in Path(wt_bk["patch_path"]).read_text(encoding="utf-8")
    assert "scratch.tmp" in wt_bk["untracked_files"]
    assert Path(st_bk["patch_path"]).is_file()
    assert "# stashed" in Path(st_bk["patch_path"]).read_text(encoding="utf-8")


def test_verify_brot_live_vs_stale_and_migration_collision_and_retirements() -> None:
    git_by_path = {
        "/tmp/wt-mig1": {
            "path": "/tmp/wt-mig1",
            "exists": True,
            "is_git": True,
            "is_worktree": True,
            "toplevel": "/tmp/wt-mig1",
            "git_common_dir": "/tmp/r/.git",
            "branch": "feat/mig1",
            "head_oid": "aaa",
            "ahead": 1,
            "behind": 0,
            "is_ancestor_of_origin_default": False,
            "dirty_count": 0,
            "dirty_hash": "clean",
            "github_slug": "org/r",
        },
        "/tmp/wt-unpushed": {
            "path": "/tmp/wt-unpushed",
            "exists": True,
            "is_git": True,
            "is_worktree": False,
            "toplevel": "/tmp/wt-unpushed",
            "git_common_dir": "/tmp/u/.git",
            "branch": "feat/local",
            "head_oid": "bbb",
            "ahead": 2,
            "behind": 0,
            "is_ancestor_of_origin_default": False,
            "dirty_count": 0,
            "dirty_hash": "clean",
            "github_slug": "org/u",
        },
    }
    prs_by_repo = {
        "org/r": [
            {
                "repo": "org/r",
                "number": 59,
                "state": "OPEN",
                "isDraft": False,
                "headRefName": "feat/mig1",
                "headRefOid": "aaa",
                "mergeable": "MERGEABLE",
                "mergeStateStatus": "CLEAN",
                "unresolved_thread_count": 0,
                "failing_checks": [],
                "pending_checks": [],
                "migration_files": ["src/migrations/011_a.sql"],
            },
            {
                "repo": "org/r",
                "number": 61,
                "state": "OPEN",
                "isDraft": False,
                "headRefName": "feat/mig2",
                "headRefOid": "ccc",
                "mergeable": "MERGEABLE",
                "mergeStateStatus": "CLEAN",
                "unresolved_thread_count": 0,
                "failing_checks": [],
                "pending_checks": [],
                "migration_files": ["src/migrations/011_b.sql"],
            },
        ]
    }
    windows = [
        _base_window(1, session="retire-now", cwd="/tmp/none", brot_objects=[{"id": 9, "exists_on_disk": False}]),
        _base_window(2, session="retire-clean", cwd="/tmp/none", brot_objects=[{"id": 10, "exists_on_disk": True}]),
        _base_window(3, session="mig-sess", cwd="/tmp/wt-mig1"),
        _base_window(4, session="unpushed-sess", cwd="/tmp/wt-unpushed"),
    ]
    facts = {
        "collected_at": "2026-12-19T12:00:00Z",
        "probes": {"github": {"status": "ok", "errors": {}}},
        "summary": {"brot_active_total": 2},
        "windows": windows,
        "git_by_path": git_by_path,
        "prs_by_repo": prs_by_repo,
        "collisions": compute_collisions_and_churn(windows, git_by_path, prs_by_repo),
    }
    verdicts = [
        {"index": 1, "bucket": "SAFE_TO_CLOSE", "summary": "stale brot only"},
        {"index": 2, "bucket": "SAFE_TO_CLOSE", "summary": "live brot object"},
        {"index": 3, "bucket": "ONLY_MERGING_READY", "summary": "looks clean but collides migration"},
        {"index": 4, "bucket": "SAFE_TO_CLOSE", "summary": "unpushed commits"},
    ]
    res = verify_verdicts(facts, verdicts)
    by_idx = {i["index"]: i for i in res["items"]}
    assert by_idx[1]["bucket"] == "SAFE_TO_CLOSE"  # stale brot (exists_on_disk=False) does not block close
    assert by_idx[2]["bucket"] == "ONLY_CLEANUP_LEFT"  # live brot blocks SAFE_TO_CLOSE
    assert by_idx[3]["bucket"] == "ONLY_MERGING_PREP"  # migration collision forces 2b!
    assert by_idx[4]["bucket"] == "BLOCKED_ON_QUESTIONS"  # unpushed commits block SAFE_TO_CLOSE

    assert [r["session_label"] for r in res["whole_session_retirements"]["immediate"]] == ["retire-now"]
    assert [r["session_label"] for r in res["whole_session_retirements"]["after_cleanup"]] == ["retire-clean"]


def test_verify_g5_degraded_github_blocks_safe_to_close_on_worktree() -> None:
    git_by_path = {
        "/tmp/wt-x": {
            "path": "/tmp/wt-x",
            "exists": True,
            "is_git": True,
            "is_worktree": True,
            "toplevel": "/tmp/wt-x",
            "git_common_dir": "/tmp/x/.git",
            "branch": "feat/x",
            "head_oid": "123",
            "ahead": 0,
            "behind": 0,
            "is_ancestor_of_origin_default": True,
            "dirty_count": 0,
            "dirty_hash": "clean",
            "github_slug": "org/x",
        }
    }
    windows = [_base_window(1, cwd="/tmp/wt-x")]
    facts = {
        "collected_at": "2026-12-19T12:00:00Z",
        "probes": {"github": {"status": "degraded", "errors": {"org/x": "rate limited"}}},
        "summary": {"brot_active_total": 0},
        "windows": windows,
        "git_by_path": git_by_path,
        "prs_by_repo": {},
        "collisions": {},
    }
    res = verify_verdicts(facts, [{"index": 1, "bucket": "SAFE_TO_CLOSE", "summary": "claimed done"}])
    assert res["items"][0]["bucket"] == "BLOCKED_ON_QUESTIONS"
    assert res["items"][0]["overrides"][0]["rule"] == "G5_DEGRADED_GITHUB"


def test_cli_verify_and_render_tables_end_to_end(tmp_path: Path) -> None:
    facts = {
        "collected_at": "2026-12-19T12:00:00Z",
        "probes": {"github": {"status": "ok", "errors": {}}},
        "summary": {"brot_active_total": 0},
        "windows": [_base_window(1, session="demo", window="tab1", cwd="/tmp/none")],
        "git_by_path": {},
        "prs_by_repo": {},
        "collisions": {},
    }
    facts_p = tmp_path / "facts.json"
    verdicts_p = tmp_path / "verdicts.json"
    verified_p = tmp_path / "verified.json"
    facts_p.write_text(json.dumps(facts), encoding="utf-8")
    verdicts_p.write_text(json.dumps({"verdicts": [{"index": 1, "bucket": "SAFE_TO_CLOSE", "summary": "clean"}]}), encoding="utf-8")

    p_ver = subprocess.run(
        [sys.executable, str(CLI_BIN), "verify", "--facts", str(facts_p), "--verdicts", str(verdicts_p), "--out", str(verified_p), "--strict"],
        capture_output=True,
        text=True,
    )
    assert p_ver.returncode == 0
    assert json.loads(p_ver.stdout)["ok"] is True

    p_ren = subprocess.run(
        [sys.executable, str(CLI_BIN), "render-tables", "--verified", str(verified_p), "-o", "md"],
        capture_output=True,
        text=True,
    )
    assert p_ren.returncode == 0
    assert "| **#1** | `demo` | `tab1` |" in p_ren.stdout

