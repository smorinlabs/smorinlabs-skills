"""Isolated offline unit & contract tests for plugins/session/skills/session-sweep."""
from __future__ import annotations

import json
import os
import sqlite3
import stat
import subprocess
import sys
import tarfile
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "plugins" / "session" / "skills" / "session-sweep" / "scripts"
CLI_BIN = SCRIPTS_DIR / "session-sweep"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from session_sweep.collect import (  # noqa: E402
    _load_pid_registries,
    _summarize_gh_pr_node,
    build_clusters,
    classify_tier0,
    clean_git_env,
    collect_brot_db,
    collect_github_prs,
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
from session_sweep.fresh import backup_dirty, check_fresh, render_tables_markdown, write_private_file  # noqa: E402
from session_sweep.verify import verify_verdicts  # noqa: E402


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(cwd), *args],
        env=clean_git_env(),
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
    assert objs[0]["worktree_path"] == os.path.realpath(wt_exists)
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
    assert any("attributed to another surviving window" in c for c in by_idx[3]["caveats"])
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

    res_ok = check_fresh(verified, [1], require_rex=False, require_gh=False)
    assert res_ok["ok"] is True
    assert res_ok["safe_to_act"] == [1]

    # Mutate working tree dirt + transcript mtime
    (wt / "new_file.txt").write_text("changed\n", encoding="utf-8")
    os.utime(tfile, (tfile.stat().st_atime + 60, tfile.stat().st_mtime + 60))

    res_drift = check_fresh(verified, [1], require_rex=False, require_gh=False)
    assert res_drift["ok"] is False
    assert res_drift["safe_to_act"] == []
    assert len(res_drift["drifted"]) == 1
    joined = " ".join(res_drift["drifted"][0]["changes"])
    assert "Working tree dirt changed" in joined
    assert "Transcript updated" in joined


def test_backup_dirty_saves_worktree_and_stash_patches(tmp_path: Path) -> None:
    _, main_repo, wt = _make_git_repo_with_worktree(tmp_path)
    (wt / "README.md").write_text("# modified\n", encoding="utf-8")
    (wt / "scratch.tmp").write_text("extra untracked content\n", encoding="utf-8")

    (main_repo / "README.md").write_text("# stashed\n", encoding="utf-8")
    (main_repo / "stashed_untracked.txt").write_text("secret draft\n", encoding="utf-8")
    _git(main_repo, "stash", "push", "-u", "-m", "test-stash")

    out_dir = tmp_path / "backups"
    res = backup_dirty(out_dir=str(out_dir), worktree=str(wt), stash_repo=str(main_repo))
    assert res["ok"] is True
    assert len(res["backups"]) == 2
    wt_bk, st_bk = res["backups"]
    assert Path(wt_bk["patch_path"]).is_file()
    assert "# modified" in Path(wt_bk["patch_path"]).read_text(encoding="utf-8")
    assert "scratch.tmp" in wt_bk["untracked_files"]
    assert wt_bk["untracked_archive"] and Path(wt_bk["untracked_archive"]).is_file()
    with tarfile.open(wt_bk["untracked_archive"], "r:gz") as tf:
        assert tf.extractfile("scratch.tmp").read().decode("utf-8") == "extra untracked content\n"
    assert Path(st_bk["patch_path"]).is_file()
    stash_patch = Path(st_bk["patch_path"]).read_text(encoding="utf-8")
    assert "# stashed" in stash_patch
    assert "secret draft" in stash_patch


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
    assert stat.S_IMODE(verified_p.stat().st_mode) == 0o600

    p_ren = subprocess.run(
        [sys.executable, str(CLI_BIN), "render-tables", "--verified", str(verified_p), "-o", "md"],
        capture_output=True,
        text=True,
    )
    assert p_ren.returncode == 0
    assert "| **#1** | `demo` | `tab1` |" in p_ren.stdout


# ---------------------------------------------------------------------------
# 5. Hardening regression suite (env isolation, content fingerprints, fail-closed gates)
# ---------------------------------------------------------------------------


def test_inspect_git_dir_oid_isolation_no_index_mutation_and_content_hash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, main_repo, wt = _make_git_repo_with_worktree(tmp_path)
    sub = wt / "nested"
    sub.mkdir()
    (wt / "README.md").write_text("first edit\n", encoding="utf-8")
    (sub / "note.txt").write_text("alpha\n", encoding="utf-8")

    # Poison environment with main_repo's GIT_DIR/GIT_WORK_TREE — inspect_git_dir must ignore them
    monkeypatch.setenv("GIT_DIR", str(main_repo / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(main_repo))

    gi1 = inspect_git_dir(str(sub))
    assert gi1["is_git"] is True
    assert gi1["status_ok"] is True
    assert gi1["branch"] == "feat/demo"
    assert len(gi1["head_oid"]) == 40
    assert gi1["head_oid"] != gi1["branch"]
    assert gi1["dirty_fingerprint_complete"] is True

    # Editing already-modified tracked file changes content-sensitive dirty_hash
    (wt / "README.md").write_text("second edit\n", encoding="utf-8")
    gi2 = inspect_git_dir(str(sub))
    assert gi2["dirty_hash"] != gi1["dirty_hash"]

    # Editing already-existing untracked file changes content-sensitive dirty_hash
    (sub / "note.txt").write_text("beta\n", encoding="utf-8")
    gi3 = inspect_git_dir(str(sub))
    assert gi3["dirty_hash"] != gi2["dirty_hash"]

    # Committing moves head_oid on same branch
    _git(wt, "add", ".")
    _git(wt, "commit", "-m", "feat: commit edits")
    gi4 = inspect_git_dir(str(wt))
    assert gi4["branch"] == "feat/demo"
    assert gi4["head_oid"] != gi1["head_oid"]

    # Touching tracked file mtime must not refresh .git/index (--no-optional-locks)
    index_path = Path(main_repo / ".git" / "worktrees" / wt.name / "index")
    before_ns = index_path.stat().st_mtime_ns
    readme = wt / "README.md"
    os.utime(readme, (readme.stat().st_atime + 10, readme.stat().st_mtime + 10))
    gi5 = inspect_git_dir(str(wt))
    assert gi5["status_ok"] is True
    assert index_path.stat().st_mtime_ns == before_ns

    # Corrupt index must fail closed (status_ok=False, dirty_hash=None)
    index_path.write_bytes(b"CORRUPT_INDEX_DATA")
    gi_bad = inspect_git_dir(str(wt))
    assert gi_bad["is_git"] is True
    assert gi_bad["status_ok"] is False
    assert gi_bad["dirty_hash"] is None


def test_load_pid_registries_skips_non_dict_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    cdir = tmp_path / ".claude" / "sessions"
    bdir = tmp_path / ".borg1" / "run"
    cdir.mkdir(parents=True)
    bdir.mkdir(parents=True)
    (cdir / "101.json").write_text("null\n", encoding="utf-8")
    (cdir / "102.json").write_text('{"pid": 102, "sessionId": "abc"}\n', encoding="utf-8")
    (bdir / "201.json").write_text("[]\n", encoding="utf-8")
    (bdir / "202.json").write_text('{"pid": 202, "session_id": "xyz"}\n', encoding="utf-8")

    cmap, bmap = _load_pid_registries()
    assert list(cmap.keys()) == [102]
    assert list(bmap.keys()) == [202]


def test_verify_hardening_schema_owners_self_head_and_probes() -> None:
    git_by_path = {
        "/tmp/wt-outofsync": {
            "path": "/tmp/wt-outofsync",
            "exists": True,
            "is_git": True,
            "status_ok": True,
            "is_worktree": True,
            "toplevel": "/tmp/wt-outofsync",
            "git_common_dir": "/tmp/r/.git",
            "branch": "feat/sync",
            "head_oid": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
            "ahead": 2,
            "behind": 0,
            "is_ancestor_of_origin_default": False,
            "dirty_count": 0,
            "dirty_hash": "clean",
            "github_slug": "org/r",
        },
        "/tmp/wt-corrupt": {
            "path": "/tmp/wt-corrupt",
            "exists": True,
            "is_git": True,
            "status_ok": False,
            "is_worktree": False,
            "toplevel": "/tmp/wt-corrupt",
            "git_common_dir": "/tmp/c/.git",
            "branch": "main",
            "head_oid": "cccccccccccccccccccccccccccccccccccccccc",
            "ahead": 0,
            "behind": 0,
            "is_ancestor_of_origin_default": True,
            "dirty_count": None,
            "dirty_hash": None,
            "github_slug": "org/c",
        },
        "/tmp/shared-dirty2": {
            "path": "/tmp/shared-dirty2",
            "exists": True,
            "is_git": True,
            "status_ok": True,
            "is_worktree": False,
            "toplevel": "/tmp/shared-dirty2",
            "git_common_dir": "/tmp/s/.git",
            "branch": "main",
            "head_oid": "dddddddddddddddddddddddddddddddddddddddd",
            "ahead": 0,
            "behind": 0,
            "is_ancestor_of_origin_default": True,
            "dirty_count": 2,
            "dirty_hash": "dirty2",
            "github_slug": "org/s",
        },
        "/tmp/fork-branch": {
            "path": "/tmp/fork-branch",
            "exists": True,
            "is_git": True,
            "status_ok": True,
            "is_worktree": False,
            "toplevel": "/tmp/fork-branch",
            "git_common_dir": "/tmp/f/.git",
            "branch": "fix/login",
            "head_oid": "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
            "ahead": 0,
            "behind": 0,
            "is_ancestor_of_origin_default": True,
            "dirty_count": 0,
            "dirty_hash": "clean",
            "github_slug": "org/f",
        },
        "/tmp/wt-incomplete": {
            "path": "/tmp/wt-incomplete",
            "exists": True,
            "is_git": True,
            "status_ok": True,
            "is_worktree": True,
            "toplevel": "/tmp/wt-incomplete",
            "git_common_dir": "/tmp/i/.git",
            "branch": "feat/inc",
            "head_oid": "ffffffffffffffffffffffffffffffffffffffff",
            "ahead": 1,
            "behind": 0,
            "is_ancestor_of_origin_default": False,
            "dirty_count": 0,
            "dirty_hash": "clean",
            "github_slug": "org/i",
        },
    }
    prs_by_repo = {
        "org/r": [
            {
                "repo": "org/r",
                "number": 7,
                "state": "OPEN",
                "isDraft": False,
                "isCrossRepository": False,
                "headRefName": "feat/sync",
                "headRefOid": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",  # behind local HEAD!
                "mergeable": "MERGEABLE",
                "mergeStateStatus": "CLEAN",
                "unresolved_thread_count": 0,
                "failing_checks": [],
                "pending_checks": [],
                "migration_files": [],
                "incomplete_evidence": False,
            }
        ],
        "org/f": [
            {
                "repo": "org/f",
                "number": 99,
                "state": "OPEN",
                "isDraft": False,
                "isCrossRepository": True,  # fork PR on same branch name!
                "headRefName": "fix/login",
                "headRefOid": "9999999999999999999999999999999999999999",
                "mergeable": "MERGEABLE",
                "mergeStateStatus": "CLEAN",
                "unresolved_thread_count": 0,
                "failing_checks": [],
                "pending_checks": [],
                "migration_files": [],
                "incomplete_evidence": False,
            }
        ],
        "org/i": [
            {
                "repo": "org/i",
                "number": 12,
                "state": "OPEN",
                "isDraft": False,
                "isCrossRepository": False,
                "headRefName": "feat/inc",
                "headRefOid": "ffffffffffffffffffffffffffffffffffffffff",
                "mergeable": "MERGEABLE",
                "mergeStateStatus": "CLEAN",
                "unresolved_thread_count": 0,
                "failing_checks": [],
                "pending_checks": [],
                "migration_files": [],
                "incomplete_evidence": True,
                "incomplete_reasons": ["reviewThreads truncated (>50)"],
            }
        ],
    }

    w_self = _base_window(1, cwd="/tmp/none")
    w_self["tier0"] = {"bucket": "ACTIVE_IN_PROGRESS", "rule": "SELF_WINDOW", "reason": "self"}
    w_outofsync = _base_window(2, cwd="/tmp/wt-outofsync")
    w_corrupt = _base_window(3, cwd="/tmp/wt-corrupt")
    w_rex_deg = _base_window(4, cwd="/tmp/none")
    w_rex_deg["rex_degraded"] = True
    w_d1 = _base_window(5, cwd="/tmp/shared-dirty2")
    w_d2 = _base_window(6, cwd="/tmp/shared-dirty2")
    w_fork = _base_window(7, cwd="/tmp/fork-branch")
    w_inc = _base_window(8, cwd="/tmp/wt-incomplete")
    # Multi-pane window: pane 1 has stale readable transcript; pane 2 has working+fg_pid without transcript
    w_stale_multi = _base_window(9, cwd="/tmp/none", transcript_age=600.0, program_state="done")
    w_stale_multi["blocks"].append(
        {
            "block_id": "block:0009b",
            "tool": "shell",
            "fg_pid": 9999,
            "ch_pid": 9998,
            "cwd": "/tmp/none",
            "program_state": "working",
            "program_updated_at": "",
            "transcript_summary": {"present": False, "unreadable": False},
            "anomalies": [],
        }
    )

    windows = [w_self, w_outofsync, w_corrupt, w_rex_deg, w_d1, w_d2, w_fork, w_inc, w_stale_multi]
    facts = {
        "collected_at": "2026-12-19T12:00:00Z",
        "probes": {"github": {"status": "ok", "errors": {}}, "rex": {"status": "ok", "errors": []}},
        "summary": {"brot_active_total": 0},
        "windows": windows,
        "git_by_path": git_by_path,
        "prs_by_repo": prs_by_repo,
        "collisions": compute_collisions_and_churn(windows, git_by_path, prs_by_repo),
    }

    # Test strict integer index rejection (bool, float, None)
    bad_idx_res = verify_verdicts(
        facts,
        [
            {"index": True, "bucket": "SAFE_TO_CLOSE"},
            {"index": 1.5, "bucket": "SAFE_TO_CLOSE"},
            {"index": None, "bucket": "SAFE_TO_CLOSE"},
        ],
    )
    assert bad_idx_res["ok"] is False
    assert sum(1 for v in bad_idx_res["violations"] if v["rule"] == "G4_SCHEMA") == 3

    verdicts = [
        {"index": 1, "bucket": "ONLY_CLEANUP_LEFT", "summary": "wrongly marked cleanup"},
        {"index": 2, "bucket": "ONLY_MERGING_READY", "summary": "local head ahead of PR"},
        {"index": 3, "bucket": "SAFE_TO_CLOSE", "summary": "corrupt git index"},
        {"index": 4, "bucket": "SAFE_TO_CLOSE", "summary": "rex degraded"},
        {"index": 5, "bucket": "SAFE_TO_CLOSE", "dirty_owned_by_other_window": True, "superseded_by": 999},
        {"index": 6, "bucket": "SAFE_TO_CLOSE", "dirty_owned_by_other_window": True, "superseded_by": 5},
        {"index": 7, "bucket": "SAFE_TO_CLOSE", "summary": "upstream clean branch, ignore fork PR"},
        {"index": 8, "bucket": "ONLY_MERGING_READY", "summary": "truncated github threads"},
        {"index": 9, "bucket": "ACTIVE_IN_PROGRESS", "verified_active_worker": "yes"},
    ]
    res = verify_verdicts(facts, verdicts)
    assert res["ok"] is True
    by_idx = {i["index"]: i for i in res["items"]}

    assert by_idx[1]["bucket"] == "ACTIVE_IN_PROGRESS"  # SELF_WINDOW always protected
    assert by_idx[2]["bucket"] == "ONLY_MERGING_PREP"  # PR head != local HEAD
    assert by_idx[3]["bucket"] == "BLOCKED_ON_QUESTIONS"  # G5_DEGRADED_GIT
    assert by_idx[4]["bucket"] == "BLOCKED_ON_QUESTIONS"  # G5_DEGRADED_REX
    assert by_idx[5]["bucket"] == "ONLY_CLEANUP_LEFT"  # no surviving dirty owner + invalid superseded_by
    assert by_idx[6]["bucket"] == "ONLY_CLEANUP_LEFT"  # mutual disownership rejected
    assert by_idx[7]["bucket"] == "SAFE_TO_CLOSE"  # cross-repo fork PR ignored
    assert by_idx[8]["bucket"] == "ONLY_MERGING_PREP"  # incomplete_evidence blocks Ready Now
    assert by_idx[9]["bucket"] == "BLOCKED_ON_QUESTIONS"  # stale transcript + non-bool verified_active_worker


def test_collisions_dedup_external_owners_and_union_find_clusters() -> None:
    git_by_path = {
        "/tmp/wt-a/src": {
            "path": "/tmp/wt-a/src",
            "exists": True,
            "is_git": True,
            "is_worktree": True,
            "toplevel": "/tmp/wt-a",
            "git_common_dir": "/tmp/repoA/.git",
        },
        "/tmp/wt-a/tests": {
            "path": "/tmp/wt-a/tests",
            "exists": True,
            "is_git": True,
            "is_worktree": True,
            "toplevel": "/tmp/wt-a",
            "git_common_dir": "/tmp/repoA/.git",
        },
        "/tmp/repoB": {
            "path": "/tmp/repoB",
            "exists": True,
            "is_git": True,
            "is_worktree": False,
            "toplevel": "/tmp/repoB",
            "git_common_dir": "/tmp/repoB/.git",
        },
    }
    w1 = _base_window(1, cwd="/tmp/wt-a/src")
    w1["blocks"].append(
        {
            "block_id": "block:0001b",
            "tool": "shell",
            "cwd": "/tmp/wt-a/tests",
            "program_state": "done",
            "transcript_summary": {"present": False, "unreadable": False},
            "anomalies": [],
            "mined_dirs": [],
        }
    )
    w1["blocks"].append(
        {
            "block_id": "block:0001c",
            "tool": "shell",
            "cwd": "/tmp/repoB",
            "program_state": "done",
            "transcript_summary": {"present": False, "unreadable": False},
            "anomalies": [],
            "mined_dirs": [],
        }
    )
    w2 = _base_window(2, cwd="/tmp/repoB")

    # Same window with 2 panes in same worktree must NOT produce duplicate owner [1, 1]
    col_no_ext = compute_collisions_and_churn([w1, w2], git_by_path, {})
    assert "/tmp/wt-a" not in col_no_ext["shared_worktrees"]

    # External session owner from --session filtering protects /tmp/wt-a
    col_ext = compute_collisions_and_churn(
        [w1, w2], git_by_path, {}, external_wt_owners={"/tmp/wt-a": ["external:other-sess"]}
    )
    assert col_ext["shared_worktrees"]["/tmp/wt-a"] == [1, "external:other-sess"]

    # Union-find must cluster w1 (repoA + repoB) and w2 (repoB) together even with max_per_cluster=1
    facts = {"windows": [w1, w2], "git_by_path": git_by_path, "repo_shared": {}, "prs_by_repo": {}}
    clusters = build_clusters(facts, max_per_cluster=1)
    assert len(clusters) == 1
    assert set(clusters[0]["window_indices"]) == {1, 2}


def test_collect_github_prs_truncation_fork_and_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    sample_node = {
        "number": 5,
        "title": "Fork PR",
        "state": "OPEN",
        "isDraft": False,
        "isCrossRepository": True,
        "headRepository": {"nameWithOwner": "someone/repo"},
        "headRefName": "fix/x",
        "headRefOid": "111",
        "mergeable": "MERGEABLE",
        "mergeStateStatus": "CLEAN",
        "files": {"pageInfo": {"hasNextPage": False}, "nodes": []},
        "reviewThreads": {"pageInfo": {"hasNextPage": True}, "nodes": []},
        "commits": {"nodes": []},
    }
    summ = _summarize_gh_pr_node(sample_node, "org/repo")
    assert summ["isCrossRepository"] is True
    assert summ["incomplete_evidence"] is True
    assert any("reviewThreads" in r for r in summ["incomplete_reasons"])

    monkeypatch.setattr("session_sweep.collect.shutil.which", lambda name: "/usr/bin/gh" if name == "gh" else None)

    def fake_run_cmd(argv: list[str], **_kw):
        if argv[:3] == ["gh", "api", "graphql"] and any("pullRequests(first:40" in a for a in argv):
            return (
                0,
                json.dumps({"data": {"repository": {"pullRequests": {"pageInfo": {"hasNextPage": True}, "nodes": []}}}}),
                "",
            )
        if argv[:3] == ["gh", "pr", "list"]:
            return 0, json.dumps([{"number": 77}]), ""
        if argv[:3] == ["gh", "api", "graphql"] and "num=77" in argv:
            node = dict(sample_node, number=77, isCrossRepository=False, headRepository={"nameWithOwner": "org/repo"}, headRefName="feat/old")
            node["reviewThreads"] = {"pageInfo": {"hasNextPage": False}, "nodes": [{"isResolved": False}]}
            return 0, json.dumps({"data": {"repository": {"pullRequest": node}}}), ""
        return 1, "", "lookup failed"

    monkeypatch.setattr("session_sweep.collect.run_cmd", fake_run_cmd)
    prs_by_repo, probe = collect_github_prs(
        {"org/repo"},
        {"org/repo#88"},
        inspected_branches_by_repo={"org/repo": {"feat/old"}},
    )
    by_num = {p["number"]: p for p in prs_by_repo["org/repo"]}
    assert by_num[77]["unresolved_thread_count"] == 1
    assert by_num[77]["incomplete_evidence"] is False
    # Failed fallback for #88 must NEVER fabricate unresolved_thread_count=0
    assert by_num[88]["incomplete_evidence"] is True
    assert by_num[88]["unresolved_thread_count"] is None
    assert probe["status"] == "degraded"


def test_check_fresh_fail_closed_rex_panes_transcript_and_pr(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, _, wt = _make_git_repo_with_worktree(tmp_path)
    tfile = tmp_path / "t.jsonl"
    tfile.write_text('{"a":1}\n', encoding="utf-8")
    st = tfile.stat()
    gi = inspect_git_dir(str(wt))

    verified = {
        "items": [{"index": 1, "session_label": "s", "window_label": "w"}],
        "fingerprints": {
            "1": {
                "session_id": "session:1",
                "window_id": "window:1",
                "block_ids": ["block:1"],
                "blocks": [
                    {
                        "block_id": "block:1",
                        "program_state": "done",
                        "program_updated_at": "2026-12-19T00:00:00Z",
                        "transcript_path": str(tfile),
                        "transcript_mtime_ns": st.st_mtime_ns,
                        "transcript_size": st.st_size,
                        "transcript_ino": st.st_ino,
                        "cwd": str(wt),
                        "git_head": gi["head_oid"],
                        "git_branch": gi["branch"],
                        "git_dirty_hash": gi["dirty_hash"],
                    }
                ],
                "prs": [
                    {
                        "ref": "org/r#1",
                        "state": "OPEN",
                        "isDraft": False,
                        "head_oid": gi["head_oid"],
                        "mergeable": "MERGEABLE",
                        "mergeStateStatus": "CLEAN",
                        "unresolved_thread_count": 0,
                        "failing_checks": [],
                        "pending_checks": [],
                    }
                ],
            }
        },
    }

    # 1. Missing rex & gh fail closed by default
    monkeypatch.setattr("session_sweep.fresh.shutil.which", lambda _n: None)
    r_missing = check_fresh(verified, [1])
    assert r_missing["ok"] is False
    msg_missing = " ".join(r_missing["drifted"][0]["changes"])
    assert "rex CLI unavailable" in msg_missing
    assert "gh CLI unavailable" in msg_missing

    # 2. Live added pane + failed program_status + PR conflict drift all detected
    monkeypatch.setattr("session_sweep.fresh.shutil.which", lambda n: f"/usr/bin/{n}")

    def fake_run(argv: list[str], **_kw):
        if "window" in argv and "ls" in argv:
            return 0, json.dumps([{"window_id": "window:1"}]), ""
        if "block" in argv and "ls" in argv:
            return 0, json.dumps([{"window_id": "window:1", "block_id": "block:1"}, {"window_id": "window:1", "block_id": "block:2"}]), ""
        if "program_status" in argv:
            return 127, "", "timed out"
        if argv[0] == "gh":
            node = {
                "number": 1,
                "state": "OPEN",
                "isDraft": False,
                "headRefOid": gi["head_oid"],
                "mergeable": "CONFLICTING",
                "mergeStateStatus": "DIRTY",
                "files": {"pageInfo": {"hasNextPage": False}, "nodes": []},
                "reviewThreads": {"pageInfo": {"hasNextPage": False}, "nodes": [{"isResolved": False}]},
                "commits": {"nodes": []},
            }
            return 0, json.dumps({"data": {"repository": {"pullRequest": node}}}), ""
        return 1, "", "unexpected"

    monkeypatch.setattr("session_sweep.fresh.run_cmd", fake_run)
    # Also remove transcript to test disappearance detection
    tfile.unlink()

    r_live = check_fresh(verified, [1])
    assert r_live["ok"] is False
    joined = " ".join(r_live["drifted"][0]["changes"])
    assert "Window pane set changed" in joined
    assert "program_status check failed" in joined
    assert "Transcript disappeared" in joined
    assert "mergeable changed" in joined
    assert "unresolved threads changed" in joined


def test_backup_dirty_unborn_binary_unique_and_private_permissions(tmp_path: Path) -> None:
    unborn = tmp_path / "unborn-wt"
    unborn.mkdir()
    _git(unborn, "init")
    (unborn / "staged.txt").write_text("unborn staged work\n", encoding="utf-8")
    (unborn / "bin.dat").write_bytes(b"\x00\x01\x02binary\xff")
    _git(unborn, "add", "staged.txt", "bin.dat")
    (unborn / "extra.txt").write_text("untracked payload\n", encoding="utf-8")

    out_dir = tmp_path / "sec_backups"
    b1 = backup_dirty(out_dir=str(out_dir), worktree=str(unborn))
    b2 = backup_dirty(out_dir=str(out_dir), worktree=str(unborn))
    assert b1["ok"] is True and b2["ok"] is True
    p1 = Path(b1["backups"][0]["patch_path"])
    p2 = Path(b2["backups"][0]["patch_path"])
    # Unique filenames even within the same second
    assert p1 != p2
    patch_text = p1.read_text(encoding="utf-8")
    assert "unborn staged work" in patch_text
    assert "GIT binary patch" in patch_text
    # Mode 0700 dir and 0600 files (CWE-732)
    assert stat.S_IMODE(out_dir.stat().st_mode) == 0o700
    assert stat.S_IMODE(p1.stat().st_mode) == 0o600
    assert stat.S_IMODE(Path(b1["backups"][0]["untracked_archive"]).stat().st_mode) == 0o600


def test_cli_range_bounds_and_private_verified_output(tmp_path: Path) -> None:
    verified_p = tmp_path / "verified.json"
    verified_p.write_text(json.dumps({"items": [{"index": 1}], "fingerprints": {"1": {}}}), encoding="utf-8")
    p_huge = subprocess.run(
        [sys.executable, str(CLI_BIN), "check-fresh", "--verified", str(verified_p), "--indices", "1-1000000000"],
        capture_output=True,
        text=True,
    )
    assert p_huge.returncode == 2
    payload = json.loads(p_huge.stdout)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "USAGE_ERROR"


def test_check_fresh_paginates_large_open_pr_and_allows_large_merged_pr(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("session_sweep.fresh.shutil.which", lambda n: f"/usr/bin/{n}")

    # Case 1: Large MERGED PR (>50 files, >50 threads) must NOT block Bucket 3 check-fresh
    verified_merged = {
        "items": [{"index": 1, "session_label": "s", "window_label": "w"}],
        "fingerprints": {
            "1": {
                "session_id": "session:1",
                "window_id": "window:1",
                "block_ids": ["block:1"],
                "blocks": [
                    {
                        "block_id": "block:1",
                        "program_state": "done",
                        "program_updated_at": "2026-12-19T00:00:00Z",
                        "cwd": "",
                    }
                ],
                "prs": [{"ref": "org/r#50", "state": "MERGED", "head_oid": "abc1234"}],
            }
        },
    }

    def fake_merged(argv: list[str], **_kw):
        if "window" in argv and "ls" in argv:
            return 0, json.dumps([{"window_id": "window:1"}]), ""
        if "block" in argv and "ls" in argv:
            return 0, json.dumps([{"window_id": "window:1", "block_id": "block:1"}]), ""
        if "program_status" in argv:
            return 0, json.dumps({"records": [{"state": "done", "updated_at": "2026-12-19T00:00:00Z"}]}), ""
        if argv[0] == "gh":
            node = {
                "number": 50,
                "state": "MERGED",
                "isDraft": False,
                "headRefOid": "abc1234",
                "files": {"pageInfo": {"hasNextPage": True, "endCursor": "c1"}, "nodes": []},
                "reviewThreads": {"pageInfo": {"hasNextPage": True, "endCursor": "c2"}, "nodes": []},
                "commits": {"nodes": []},
            }
            return 0, json.dumps({"data": {"repository": {"pullRequest": node}}}), ""
        return 1, "", "unexpected"

    monkeypatch.setattr("session_sweep.fresh.run_cmd", fake_merged)
    r_merged = check_fresh(verified_merged, [1])
    assert r_merged["ok"] is True
    assert r_merged["safe_to_act"] == [1]

    # Case 2: Large OPEN PR with >50 review threads paginates cleanly via endCursor
    verified_open = {
        "items": [{"index": 1, "session_label": "s", "window_label": "w"}],
        "fingerprints": {
            "1": {
                "session_id": "session:1",
                "window_id": "window:1",
                "block_ids": ["block:1"],
                "blocks": [
                    {
                        "block_id": "block:1",
                        "program_state": "done",
                        "program_updated_at": "2026-12-19T00:00:00Z",
                        "cwd": "",
                    }
                ],
                "prs": [
                    {
                        "ref": "org/r#51",
                        "state": "OPEN",
                        "isDraft": False,
                        "head_oid": "def5678",
                        "mergeable": "MERGEABLE",
                        "mergeStateStatus": "CLEAN",
                        "unresolved_thread_count": 0,
                        "failing_checks": [],
                        "pending_checks": [],
                    }
                ],
            }
        },
    }

    page2_unresolved = False

    def fake_open_paginated(argv: list[str], **_kw):
        if "window" in argv and "ls" in argv:
            return 0, json.dumps([{"window_id": "window:1"}]), ""
        if "block" in argv and "ls" in argv:
            return 0, json.dumps([{"window_id": "window:1", "block_id": "block:1"}]), ""
        if "program_status" in argv:
            return 0, json.dumps({"records": [{"state": "done", "updated_at": "2026-12-19T00:00:00Z"}]}), ""
        if argv[0] == "gh" and "cursor=rt_p1" in argv:
            rt = {
                "pageInfo": {"hasNextPage": False, "endCursor": None},
                "nodes": [{"isResolved": not page2_unresolved}],
            }
            return 0, json.dumps({"data": {"repository": {"pullRequest": {"reviewThreads": rt}}}}), ""
        if argv[0] == "gh":
            node = {
                "number": 51,
                "state": "OPEN",
                "isDraft": False,
                "headRefOid": "def5678",
                "mergeable": "MERGEABLE",
                "mergeStateStatus": "CLEAN",
                "files": {"pageInfo": {"hasNextPage": True, "endCursor": "f1"}, "nodes": []},
                "reviewThreads": {
                    "pageInfo": {"hasNextPage": True, "endCursor": "rt_p1"},
                    "nodes": [{"isResolved": True}],
                },
                "commits": {"nodes": []},
            }
            return 0, json.dumps({"data": {"repository": {"pullRequest": node}}}), ""
        return 1, "", "unexpected"

    monkeypatch.setattr("session_sweep.fresh.run_cmd", fake_open_paginated)
    assert check_fresh(verified_open, [1])["ok"] is True

    # New unresolved thread on page 2 is detected via pagination!
    page2_unresolved = True
    r_drift = check_fresh(verified_open, [1])
    assert r_drift["ok"] is False
    assert any("unresolved threads changed (0 -> 1)" in c for c in r_drift["drifted"][0]["changes"])


def test_write_private_file_preserves_existing_parent_dir_mode(tmp_path: Path) -> None:
    existing_shared = tmp_path / "shared_parent"
    existing_shared.mkdir(mode=0o755)
    os.chmod(existing_shared, 0o755)
    out_existing = existing_shared / "verified.json"
    write_private_file(out_existing, '{"ok": true}\n')
    assert stat.S_IMODE(existing_shared.stat().st_mode) == 0o755
    assert stat.S_IMODE(out_existing.stat().st_mode) == 0o600

    new_nested = tmp_path / "new_private_root" / "sub" / "facts.json"
    write_private_file(new_nested, '{"ok": true}\n')
    assert stat.S_IMODE((tmp_path / "new_private_root").stat().st_mode) == 0o700
    assert stat.S_IMODE((tmp_path / "new_private_root" / "sub").stat().st_mode) == 0o700
    assert stat.S_IMODE(new_nested.stat().st_mode) == 0o600



