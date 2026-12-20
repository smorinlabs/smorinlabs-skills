"""Read-only deterministic Fact Engine for session-sweep.

Collects Rex topology, process/socket anomalies, agent transcript bindings,
git/worktree/remote state, batched GitHub GraphQL PR state, global brot.db
objects, cross-window collisions, and Tier-0 pre-classifications in one pass.
Never mutates Rex, git, GitHub, or brot state.
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
GH_PR_URL_RE = re.compile(r"https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/pull/(\d+)")
GH_REMOTE_RE = re.compile(r"github\.com[:/]([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?$")
LOCAL_DIR_RE = re.compile(r"(?:(?<=[\s`'\"(])|^)((?:~/|/[A-Za-z0-9_.-]+/)[A-Za-z0-9_./~-]{2,180})")
MIGRATION_PATH_RE = re.compile(r"(?:^|/)(?:migrations?/|alembic/versions/|prisma/migrations/|[^/]*\.sql$)", re.I)
PROMPT_DRAFT_RE = re.compile(r"^\s*[>❯]\s+(\S.{1,200})$")
TOKEN_REDACT_RE = re.compile(r"(?:gh[opsu]_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|Bearer\s+[A-Za-z0-9._-]{20,})")
USER_REQUEST_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.DOTALL)
SHELL_NAMES = {"zsh", "-zsh", "bash", "-bash", "fish", "-fish", "sh", "-sh", "tcsh", "-tcsh"}
POLLER_RE = re.compile(r"\b(?:sleep\s+\d+|until\s+|while\s+true|watch\s+)\b")
GIT_ENV_SCRUB_KEYS = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_COMMON_DIR",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
)
MAX_UNTRACKED_HASH_BYTES = 2 * 1024 * 1024  # 2 MiB cap per untracked file for dirty_hash


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def redact(text: str) -> str:
    return TOKEN_REDACT_RE.sub("[REDACTED]", text)


def clean_git_env() -> dict[str, str]:
    """Scrub inherited git repo-selector env vars so git -C always targets its path."""
    return {k: v for k, v in os.environ.items() if k not in GIT_ENV_SCRUB_KEYS}


def mine_existing_git_dirs(text: str, *, limit: int = 8) -> list[str]:
    """Extract existing local git directory paths mentioned in scrollback or transcript text."""
    found: list[str] = []
    seen: set[str] = set()
    home = str(Path.home())
    for m in LOCAL_DIR_RE.finditer(text):
        raw = m.group(1).rstrip(".,;:)]}'\"")
        cand = os.path.join(home, raw[2:]) if raw.startswith("~/") else raw
        if cand in seen or cand in ("/", home, "/tmp", "/var", "/etc", "/usr", "/opt"):
            continue
        if os.path.isdir(cand) and os.path.exists(os.path.join(cand, ".git")):
            real = os.path.realpath(cand)
            if real not in seen:
                seen.add(real)
                found.append(real)
                if len(found) >= limit:
                    break
    return found


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def run_cmd(
    argv: list[str],
    *,
    cwd: str | None = None,
    timeout: int = 20,
    scrub_git_env: bool = False,
) -> tuple[int, str, str]:
    try:
        env = clean_git_env() if scrub_git_env else None
        proc = subprocess.run(
            argv,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, "", str(exc)


def run_cmd_bytes(
    argv: list[str],
    *,
    cwd: str | None = None,
    timeout: int = 20,
    scrub_git_env: bool = False,
) -> tuple[int, bytes, bytes]:
    try:
        env = clean_git_env() if scrub_git_env else None
        proc = subprocess.run(
            argv,
            cwd=cwd,
            env=env,
            capture_output=True,
            timeout=timeout,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, b"", str(exc).encode("utf-8", errors="replace")


def parse_etime_seconds(etime: str) -> int:
    """Parse ps etime formats: MM:SS, HH:MM:SS, DD-HH:MM:SS."""
    s = etime.strip()
    if not s:
        return 0
    days = 0
    if "-" in s:
        d_part, s = s.split("-", 1)
        try:
            days = int(d_part)
        except ValueError:
            return 0
    parts = s.split(":")
    try:
        nums = [int(p) for p in parts]
    except ValueError:
        return 0
    if len(nums) == 2:
        return days * 86400 + nums[0] * 60 + nums[1]
    if len(nums) == 3:
        return days * 86400 + nums[0] * 3600 + nums[1] * 60 + nums[2]
    return 0


def detect_tool_name(proc: dict[str, Any]) -> str:
    text = " ".join(str(proc.get(k, "")) for k in ("path", "argv0", "name", "script")).lower()
    for tool in ("claude", "codex", "muse", "opencode", "herdr", "tmux", "borg1"):
        if tool in text:
            return tool
    tokens = [Path(tok.lstrip("-")).name for tok in text.split() if tok]
    if any(tok == "agy" or tok.startswith("agy-bin") or "antigravity" in tok for tok in tokens):
        return "agy"
    for tok in tokens:
        if tok in SHELL_NAMES or f"-{tok}" in SHELL_NAMES:
            return "shell"
    return tokens[0] if tokens else "unknown"


def detect_unsent_prompt_draft(capture_text: str) -> str | None:
    """Detect non-empty unsent text sitting in an agent input box near the screen tail."""
    lines = [strip_ansi(ln).rstrip() for ln in capture_text.splitlines()[-25:]]
    for idx, line in enumerate(lines):
        m = PROMPT_DRAFT_RE.match(line)
        if not m:
            continue
        candidate = m.group(1).strip()
        if idx < max(0, len(lines) - 10):
            continue
        if candidate.lower().startswith(("type ", "ask ", "enter ", "press ", "?", "your steps")):
            continue
        window_slice = "\n".join(lines[max(0, idx - 2) : min(len(lines), idx + 3)])
        if any(ch in window_slice for ch in ("─", "━", "╭", "╰", "│")) or line.lstrip().startswith("❯"):
            return redact(candidate[:200])
    return None


def is_blank_shell_capture(capture_text: str) -> bool:
    """True when a plain shell capture shows only login banner + empty prompt (zero commands)."""
    lines = [strip_ansi(ln).strip() for ln in capture_text.splitlines() if strip_ansi(ln).strip()]
    if not lines:
        return True
    if len(lines) > 4:
        return False
    non_banner = [ln for ln in lines if not ln.startswith("Last login:")]
    if len(non_banner) != 1:
        return False
    prompt = non_banner[0]
    return prompt.endswith(("%", "$", "#", "❯")) and len(prompt) < 120


def resolve_inventory_script() -> Path | None:
    sibling = Path(__file__).resolve().parents[3] / "session-agent-list" / "scripts" / "session-inventory"
    candidates: list[Path] = [sibling]
    on_path = shutil.which("session-inventory")
    if on_path:
        candidates.append(Path(on_path))
    home = Path.home()
    for root in (".agents/skills", ".claude/skills", ".borg1/skills"):
        candidates.append(home / root / "session-agent-list" / "scripts" / "session-inventory")
    return next((p for p in candidates if p.is_file()), None)


def parse_transcript_summary(
    path_str: str | None,
    *,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Read bounded head+tail of an agent JSONL transcript without loading whole files."""
    if not path_str:
        return {"present": False, "unreadable": False}
    now_epoch = time.time() if now_ts is None else now_ts
    p = Path(path_str)
    if not p.is_file():
        return {"present": False, "unreadable": False, "path": path_str}
    try:
        st = p.stat()
        mtime_iso = datetime.fromtimestamp(st.st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        age_s = max(0.0, now_epoch - st.st_mtime)
        with p.open("rb") as fh:
            head = fh.read(24576)
            offset = max(0, st.st_size - 163840)
            fh.seek(offset)
            tail = fh.read(163840)
        raw_lines = head.splitlines() + (tail.splitlines()[1:] if offset else [])
        if not offset:
            raw_lines = tail.splitlines()
        messages: list[dict[str, str]] = []
        pr_refs: set[str] = set()
        parsed_any = False
        last_ts = ""
        for raw in raw_lines:
            if not raw.strip():
                continue
            try:
                item = json.loads(raw)
            except ValueError:
                continue
            parsed_any = True
            if not isinstance(item, dict):
                continue
            ts_val = item.get("timestamp") or item.get("ts") or item.get("created_at") or ""
            if isinstance(ts_val, (int, float)):
                sec = ts_val / 1000.0 if ts_val > 1e11 else float(ts_val)
                try:
                    ts_val = datetime.fromtimestamp(sec, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                except (OSError, OverflowError, ValueError):
                    ts_val = ""
            if isinstance(ts_val, str) and ts_val:
                last_ts = ts_val

            payload = item.get("payload") or item.get("message") or item
            if not isinstance(payload, dict):
                continue
            item_type = item.get("type")
            role = ""
            content: Any = ""
            if item.get("source") == "USER_EXPLICIT" and item_type == "USER_INPUT":
                role = "user"
                raw_c = item.get("content", "")
                if isinstance(raw_c, str):
                    m = USER_REQUEST_RE.search(raw_c)
                    content = m.group(1).strip() if m else raw_c
            elif item.get("source") == "MODEL" and item_type == "PLANNER_RESPONSE":
                role = "assistant"
                content = item.get("content", "")
            elif item_type in ("user_message", "steering"):
                role = "user"
                content = item.get("text", "")
            elif item_type == "assistant_message":
                role = "assistant"
                content = item.get("blocks", [])
            else:
                r = payload.get("role") or item_type
                if r in ("user", "assistant"):
                    role = str(r)
                    content = payload.get("content", "")

            if isinstance(content, list):
                content = "\n".join(
                    b.get("text", "") for b in content if isinstance(b, dict) and isinstance(b.get("text"), str)
                )
            if isinstance(content, str) and content.strip():
                cleaned = redact(content.strip())
                for m_pr in GH_PR_URL_RE.finditer(cleaned):
                    pr_refs.add(f"{m_pr.group(1)}/{m_pr.group(2)}#{m_pr.group(3)}")
                if role:
                    messages.append({"role": role, "text": cleaned[:1600]})

        unreadable = st.st_size > 0 and not parsed_any
        head_prompt = next((m["text"][:400] for m in messages if m["role"] == "user"), "")
        tail_turns = messages[-4:]
        last_role = messages[-1]["role"] if messages else ""
        return {
            "present": True,
            "path": path_str,
            "size_bytes": st.st_size,
            "mtime": mtime_iso,
            "mtime_ns": st.st_mtime_ns,
            "ino": st.st_ino,
            "age_seconds": round(age_s, 1),
            "last_turn_at": last_ts or mtime_iso,
            "last_role": last_role,
            "unreadable": unreadable,
            "head_prompt": head_prompt,
            "tail_turns": tail_turns,
            "mined_prs": sorted(pr_refs),
        }
    except OSError as exc:
        return {"present": True, "path": path_str, "unreadable": True, "error": str(exc)}


def filter_agy_uuids(uuids: list[str], agy_brain_dir: Path | None = None) -> list[str]:
    """Filter out Antigravity crash-log UUIDs by verifying brain/<uuid> exists."""
    brain = agy_brain_dir or (
        Path(os.environ["ANTIGRAVITY_APP_DATA_DIR"]) / "brain"
        if os.environ.get("ANTIGRAVITY_APP_DATA_DIR")
        else Path.home() / ".gemini" / "antigravity-cli" / "brain"
    )
    if not brain.is_dir():
        return uuids
    real = [u for u in uuids if (brain / u).is_dir()]
    return real if real else uuids


def _collect_ps_table(timeout: int = 10) -> dict[int, dict[str, Any]]:
    rc, out, _ = run_cmd(["ps", "-axo", "pid=,ppid=,pgid=,tty=,stat=,etime=,command="], timeout=timeout)
    if rc != 0:
        return {}
    table: dict[int, dict[str, Any]] = {}
    for line in out.splitlines():
        m = re.match(r"^\s*(\d+)\s+(\d+)\s+(\d+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(.*)$", line)
        if not m:
            continue
        pid = int(m.group(1))
        table[pid] = {
            "pid": pid,
            "ppid": int(m.group(2)),
            "pgid": int(m.group(3)),
            "tty": m.group(4),
            "stat": m.group(5),
            "etime": m.group(6),
            "etime_seconds": parse_etime_seconds(m.group(6)),
            "cmd": redact(m.group(7)),
        }
    return table


def _collect_lsof_for_pids(pids: set[int], timeout: int = 15) -> tuple[dict[int, list[str]], dict[int, list[str]]]:
    if not pids:
        return {}, {}
    pid_arg = ",".join(str(p) for p in sorted(pids))
    rc, out, _ = run_cmd(["lsof", "-n", "-P", "-p", pid_arg], timeout=timeout)
    files_by_pid: dict[int, list[str]] = {}
    listen_by_pid: dict[int, list[str]] = {}
    if rc != 0 and not out:
        return files_by_pid, listen_by_pid
    for line in out.splitlines()[1:]:
        parts = line.split(None, 8)
        if len(parts) < 9:
            continue
        try:
            pid = int(parts[1])
        except ValueError:
            continue
        name = parts[8]
        if "(LISTEN)" in name:
            listen_by_pid.setdefault(pid, []).append(name)
        elif any(
            tok in name
            for tok in (".codex", ".claude", "muse", "opencode", "antigravity-cli", ".borg1", "rollout-", ".jsonl", ".session.lock")
        ):
            files_by_pid.setdefault(pid, []).append(name)
    return files_by_pid, listen_by_pid


def _load_pid_registries() -> tuple[dict[int, dict[str, Any]], dict[int, dict[str, Any]]]:
    claude_map: dict[int, dict[str, Any]] = {}
    cdir = Path.home() / ".claude" / "sessions"
    if cdir.is_dir():
        for p in cdir.glob("*.json"):
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                if not isinstance(d, dict):
                    continue
                pid = int(d.get("pid") or p.stem)
                claude_map[pid] = d
            except (OSError, ValueError, TypeError):
                continue
    borg1_map: dict[int, dict[str, Any]] = {}
    bdir = Path.home() / ".borg1" / "run"
    if bdir.is_dir():
        for p in bdir.glob("*.json"):
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                if not isinstance(d, dict):
                    continue
                pid = int(d.get("pid") or p.stem)
                borg1_map[pid] = d
            except (OSError, ValueError, TypeError):
                continue
    return claude_map, borg1_map


def _descendant_pids(root_pids: list[int], ps_table: dict[int, dict[str, Any]]) -> list[int]:
    children_map: dict[int, list[int]] = {}
    for pid, info in ps_table.items():
        children_map.setdefault(info["ppid"], []).append(pid)
    seen: list[int] = []
    stack = list(root_pids)
    seen_set: set[int] = set()
    while stack:
        cur = stack.pop()
        if cur in seen_set:
            continue
        seen_set.add(cur)
        seen.append(cur)
        for ch in children_map.get(cur, []):
            if ch not in seen_set:
                stack.append(ch)
    return seen


def _inspect_herdr_counts(timeout: int = 10) -> dict[str, Any] | None:
    exe = shutil.which("herdr")
    if not exe:
        return None
    rc, out, err = run_cmd([exe, "status"], timeout=timeout)
    if rc != 0:
        return {"status": "degraded", "error": (err or out)[:200]}
    rc_w, out_w, _ = run_cmd([exe, "workspace", "list"], timeout=timeout)
    rc_a, out_a, _ = run_cmd([exe, "agent", "list"], timeout=timeout)
    return {
        "status": "ok",
        "status_excerpt": "\n".join(out.splitlines()[:10]),
        "workspace_lines": len([l for l in out_w.splitlines() if l.strip()]) if rc_w == 0 else None,
        "agent_lines": len([l for l in out_a.splitlines() if l.strip()]) if rc_a == 0 else None,
    }


def _compute_content_dirty_hash(
    path_str: str,
    toplevel: str,
    dirty_lines: list[str],
    *,
    has_head: bool,
    timeout: int = 15,
) -> tuple[str | None, bool]:
    """Compute content-sensitive fingerprint over tracked diffs and untracked file bytes."""
    h = hashlib.sha256()
    h.update("\n".join(dirty_lines).encode("utf-8"))
    if not dirty_lines:
        return h.hexdigest()[:16], True

    complete = True
    if has_head:
        rc_d, diff_bytes, _ = run_cmd_bytes(
            ["git", "--no-optional-locks", "-C", toplevel, "diff", "--binary", "HEAD"],
            timeout=timeout,
            scrub_git_env=True,
        )
        if rc_d != 0:
            return None, False
        h.update(b"\x00DIFF_HEAD\x00")
        h.update(diff_bytes)
    else:
        for extra_args in (["diff", "--binary", "--cached"], ["diff", "--binary"]):
            rc_d, diff_bytes, _ = run_cmd_bytes(
                ["git", "--no-optional-locks", "-C", toplevel, *extra_args],
                timeout=timeout,
                scrub_git_env=True,
            )
            if rc_d != 0:
                return None, False
            h.update(b"\x00DIFF_UNBORN\x00")
            h.update(diff_bytes)

    rc_u, unt_bytes, _ = run_cmd_bytes(
        ["git", "--no-optional-locks", "-C", toplevel, "ls-files", "--others", "--exclude-standard", "-z"],
        timeout=timeout,
        scrub_git_env=True,
    )
    if rc_u != 0:
        return None, False
    for raw_rel in sorted(p for p in unt_bytes.split(b"\x00") if p):
        rel = raw_rel.decode("utf-8", errors="surrogateescape")
        full = os.path.join(toplevel, rel)
        h.update(b"\x00UNTRACKED\x00")
        h.update(raw_rel)
        try:
            st = os.lstat(full)
            h.update(f":{st.st_mode}:{st.st_size}:{st.st_mtime_ns}:".encode("ascii"))
            if os.path.islink(full):
                h.update(os.readlink(full).encode("utf-8", errors="surrogateescape"))
            elif os.path.isfile(full):
                if st.st_size <= MAX_UNTRACKED_HASH_BYTES:
                    with open(full, "rb") as fh:
                        h.update(fh.read())
                else:
                    complete = False
        except OSError:
            complete = False
            h.update(b":UNREADABLE")

    return h.hexdigest()[:16], complete


def inspect_git_dir(path_str: str, *, timeout: int = 15) -> dict[str, Any]:
    """Read-only, env-isolated git & worktree inspection for one directory."""
    info: dict[str, Any] = {
        "path": path_str,
        "exists": os.path.isdir(path_str),
        "is_git": False,
        "status_ok": False,
    }
    if not info["exists"]:
        return info

    rc, out, _ = run_cmd(
        ["git", "--no-optional-locks", "-C", path_str, "rev-parse", "--show-toplevel", "--git-dir", "--git-common-dir"],
        timeout=timeout,
        scrub_git_env=True,
    )
    if rc != 0:
        return info
    lines = out.strip().splitlines()
    if len(lines) < 3:
        return info
    toplevel = os.path.realpath(lines[0])
    git_dir = os.path.realpath(os.path.join(path_str, lines[1]))
    common_dir = os.path.realpath(os.path.join(path_str, lines[2]))
    is_worktree = git_dir != common_dir

    # Read branch name and commit OID separately (git --abbrev-ref applies to all subsequent args).
    rc_br, out_br, _ = run_cmd(
        ["git", "--no-optional-locks", "-C", path_str, "symbolic-ref", "--short", "HEAD"],
        timeout=timeout,
        scrub_git_env=True,
    )
    if rc_br == 0 and out_br.strip():
        branch = out_br.strip()
    else:
        rc_ab, out_ab, _ = run_cmd(
            ["git", "--no-optional-locks", "-C", path_str, "rev-parse", "--abbrev-ref", "HEAD"],
            timeout=timeout,
            scrub_git_env=True,
        )
        branch = out_ab.strip() if rc_ab == 0 and out_ab.strip() else "HEAD"

    rc_oid, out_oid, _ = run_cmd(
        ["git", "--no-optional-locks", "-C", path_str, "rev-parse", "--verify", "HEAD^{commit}"],
        timeout=timeout,
        scrub_git_env=True,
    )
    has_head = rc_oid == 0 and bool(out_oid.strip())
    head_oid = out_oid.strip() if has_head else ""

    rc_st, out_st, err_st = run_cmd(
        ["git", "--no-optional-locks", "-C", path_str, "status", "--porcelain=v2", "--branch"],
        timeout=timeout,
        scrub_git_env=True,
    )
    status_ok = rc_st == 0
    if status_ok:
        headers = [l for l in out_st.splitlines() if l.startswith("#")]
        dirty_lines = [l for l in out_st.splitlines() if not l.startswith("#")]
        dirty_hash, dirty_fp_complete = _compute_content_dirty_hash(
            path_str, toplevel, dirty_lines, has_head=has_head, timeout=timeout
        )
        if dirty_hash is None:
            status_ok = False
    else:
        headers = []
        dirty_lines = []
        dirty_hash = None
        dirty_fp_complete = False

    dirty_files: list[dict[str, Any]] = []
    migration_files: list[str] = []
    for dl in dirty_lines[:80]:
        rel = ""
        if dl.startswith("? ") or dl.startswith("! "):
            rel = dl[2:].strip()
        else:
            parts = dl.split(" ", 8)
            if len(parts) >= 9:
                rel = parts[8].split("\t", 1)[0].strip()
        if not rel:
            continue
        full = Path(toplevel) / rel
        mtime_iso = ""
        try:
            if full.exists():
                mtime_iso = datetime.fromtimestamp(full.stat().st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except OSError:
            pass
        dirty_files.append({"path": rel, "mtime": mtime_iso})
        if MIGRATION_PATH_RE.search(rel):
            migration_files.append(rel)

    # Determine default branch & ahead/behind without mutating refs
    default_ref = ""
    rc_sym, out_sym, _ = run_cmd(
        ["git", "--no-optional-locks", "-C", path_str, "symbolic-ref", "refs/remotes/origin/HEAD"],
        timeout=timeout,
        scrub_git_env=True,
    )
    if rc_sym == 0 and out_sym.strip():
        default_ref = out_sym.strip().replace("refs/remotes/", "")
    else:
        for cand in ("origin/main", "origin/master"):
            rc_c, _, _ = run_cmd(
                ["git", "--no-optional-locks", "-C", path_str, "rev-parse", "--verify", cand],
                timeout=timeout,
                scrub_git_env=True,
            )
            if rc_c == 0:
                default_ref = cand
                break

    ahead, behind = 0, 0
    is_ancestor = False
    if default_ref and has_head:
        rc_ab2, out_ab2, _ = run_cmd(
            ["git", "--no-optional-locks", "-C", path_str, "rev-list", "--left-right", "--count", f"{default_ref}...HEAD"],
            timeout=timeout,
            scrub_git_env=True,
        )
        if rc_ab2 == 0 and len(out_ab2.strip().split()) == 2:
            behind, ahead = (int(x) for x in out_ab2.strip().split())
        rc_anc, _, _ = run_cmd(
            ["git", "--no-optional-locks", "-C", path_str, "merge-base", "--is-ancestor", "HEAD", default_ref],
            timeout=timeout,
            scrub_git_env=True,
        )
        is_ancestor = rc_anc == 0
        if ahead > 0:
            rc_mf, out_mf, _ = run_cmd(
                ["git", "--no-optional-locks", "-C", path_str, "diff", "--name-only", f"{default_ref}...HEAD"],
                timeout=timeout,
                scrub_git_env=True,
            )
            if rc_mf == 0:
                for fn in out_mf.splitlines():
                    if MIGRATION_PATH_RE.search(fn) and fn not in migration_files:
                        migration_files.append(fn)

    rc_sh, out_sh, _ = run_cmd(
        ["git", "--no-optional-locks", "-C", path_str, "stash", "list"],
        timeout=timeout,
        scrub_git_env=True,
    )
    stashes = [l for l in out_sh.splitlines() if l.strip()] if rc_sh == 0 else []

    rc_rem, out_rem, _ = run_cmd(
        ["git", "--no-optional-locks", "-C", path_str, "remote", "get-url", "origin"],
        timeout=timeout,
        scrub_git_env=True,
    )
    origin_url = out_rem.strip() if rc_rem == 0 else ""
    gh_slug = ""
    m_gh = GH_REMOTE_RE.search(origin_url)
    if m_gh:
        gh_slug = f"{m_gh.group(1)}/{m_gh.group(2)}"

    info.update(
        {
            "is_git": True,
            "status_ok": status_ok,
            "status_error": "" if status_ok else (err_st.strip()[:200] or "git status/diff failed"),
            "toplevel": toplevel,
            "git_common_dir": common_dir,
            "is_worktree": is_worktree,
            "branch": branch,
            "has_head": has_head,
            "head_oid": head_oid,
            "default_ref": default_ref,
            "ahead": ahead,
            "behind": behind,
            "is_ancestor_of_origin_default": is_ancestor,
            "dirty_count": len(dirty_lines) if status_ok else None,
            "dirty_hash": dirty_hash,
            "dirty_fingerprint_complete": dirty_fp_complete,
            "dirty_files": dirty_files[:30],
            "status_headers": headers,
            "stash_count": len(stashes),
            "stashes": stashes[:10],
            "migration_files": sorted(set(migration_files)),
            "github_slug": gh_slug,
        }
    )
    return info


def collect_repo_shared_git(common_dir: str, toplevel: str, *, timeout: int = 20) -> dict[str, Any]:
    """Repo-level read-only git facts (worktree list + ls-remote heads)."""
    rc_wt, out_wt, _ = run_cmd(
        ["git", "--no-optional-locks", "-C", toplevel, "worktree", "list", "--porcelain"],
        timeout=timeout,
        scrub_git_env=True,
    )
    worktrees: list[dict[str, str]] = []
    cur: dict[str, str] = {}
    for line in out_wt.splitlines():
        if not line.strip():
            if cur:
                worktrees.append(cur)
                cur = {}
            continue
        k, _, v = line.partition(" ")
        cur[k] = v
    if cur:
        worktrees.append(cur)

    rc_ls, out_ls, err_ls = run_cmd(
        ["git", "--no-optional-locks", "-C", toplevel, "ls-remote", "--heads", "origin"],
        timeout=timeout,
        scrub_git_env=True,
    )
    remote_heads: dict[str, str] = {}
    ls_ok = rc_ls == 0
    if ls_ok:
        for line in out_ls.splitlines():
            parts = line.split("\t")
            if len(parts) == 2 and parts[1].startswith("refs/heads/"):
                remote_heads[parts[1][len("refs/heads/") :]] = parts[0]

    return {
        "git_common_dir": common_dir,
        "toplevel": toplevel,
        "worktrees": worktrees,
        "remote_heads": remote_heads,
        "ls_remote_ok": ls_ok,
        "ls_remote_error": "" if ls_ok else err_ls.strip()[:200],
    }


GH_REPO_PRS_QUERY = """
query($owner:String!, $repo:String!) {
  repository(owner:$owner, name:$repo) {
    pullRequests(first:40, orderBy:{field:UPDATED_AT, direction:DESC}) {
      pageInfo { hasNextPage }
      nodes {
        number title state isDraft url headRefName headRefOid baseRefName
        isCrossRepository
        headRepository { nameWithOwner }
        mergeable mergeStateStatus reviewDecision updatedAt mergedAt closedAt
        files(first:50) { pageInfo { hasNextPage endCursor } nodes { path } }
        reviewThreads(first:50) {
          pageInfo { hasNextPage endCursor }
          nodes { isResolved isOutdated path line }
        }
        commits(last:1) {
          nodes {
            commit {
              statusCheckRollup {
                state
                contexts(first:40) {
                  pageInfo { hasNextPage endCursor }
                  nodes {
                    __typename
                    ... on CheckRun { name status conclusion }
                    ... on StatusContext { context state }
                  }
                }
              }
            }
          }
        }
      }
    }
  }
}
"""

GH_SINGLE_PR_QUERY = """
query($owner:String!, $repo:String!, $num:Int!) {
  repository(owner:$owner, name:$repo) {
    pullRequest(number:$num) {
      number title state isDraft url headRefName headRefOid baseRefName
      isCrossRepository
      headRepository { nameWithOwner }
      mergeable mergeStateStatus reviewDecision updatedAt mergedAt closedAt
      files(first:50) { pageInfo { hasNextPage endCursor } nodes { path } }
      reviewThreads(first:50) {
        pageInfo { hasNextPage endCursor }
        nodes { isResolved isOutdated path line }
      }
      commits(last:1) {
        nodes {
          commit {
            statusCheckRollup {
              state
              contexts(first:40) {
                pageInfo { hasNextPage endCursor }
                nodes {
                  __typename
                  ... on CheckRun { name status conclusion }
                  ... on StatusContext { context state }
                }
              }
            }
          }
        }
      }
    }
  }
}
"""


GH_PR_THREADS_PAGE_QUERY = """
query($owner:String!, $repo:String!, $num:Int!, $cursor:String!) {
  repository(owner:$owner, name:$repo) {
    pullRequest(number:$num) {
      reviewThreads(first:100, after:$cursor) {
        pageInfo { hasNextPage endCursor }
        nodes { isResolved isOutdated path line }
      }
    }
  }
}
"""

GH_PR_FILES_PAGE_QUERY = """
query($owner:String!, $repo:String!, $num:Int!, $cursor:String!) {
  repository(owner:$owner, name:$repo) {
    pullRequest(number:$num) {
      files(first:100, after:$cursor) {
        pageInfo { hasNextPage endCursor }
        nodes { path }
      }
    }
  }
}
"""

GH_PR_CHECKS_PAGE_QUERY = """
query($owner:String!, $repo:String!, $num:Int!, $cursor:String!) {
  repository(owner:$owner, name:$repo) {
    pullRequest(number:$num) {
      commits(last:1) {
        nodes {
          commit {
            statusCheckRollup {
              contexts(first:100, after:$cursor) {
                pageInfo { hasNextPage endCursor }
                nodes {
                  __typename
                  ... on CheckRun { name status conclusion }
                  ... on StatusContext { context state }
                }
              }
            }
          }
        }
      }
    }
  }
}
"""


def paginate_pr_node(
    node: dict[str, Any],
    repo_slug: str,
    *,
    include_files: bool = True,
    timeout: int = 20,
    runner: Any = None,
) -> dict[str, Any]:
    """Fetch remaining pages for open PRs so >50 files/threads or >40 checks never permanently fail."""
    if node.get("state") != "OPEN":
        return node
    owner, _, repo = repo_slug.partition("/")
    num = node.get("number")
    if not owner or not repo or not isinstance(num, int):
        return node
    run_fn = runner or run_cmd

    # 1. Review threads pagination
    rt_obj = node.get("reviewThreads")
    if isinstance(rt_obj, dict):
        pi = rt_obj.get("pageInfo") or {}
        pages = 0
        while pi.get("hasNextPage") and pi.get("endCursor") and pages < 20:
            pages += 1
            rc, out, _ = run_fn(
                [
                    "gh", "api", "graphql",
                    "-f", f"query={GH_PR_THREADS_PAGE_QUERY}",
                    "-F", f"owner={owner}", "-F", f"repo={repo}", "-F", f"num={num}",
                    "-F", f"cursor={pi['endCursor']}",
                ],
                timeout=timeout,
            )
            if rc != 0 or not out.strip():
                break
            try:
                nxt = (((json.loads(out).get("data") or {}).get("repository") or {}).get("pullRequest") or {}).get("reviewThreads")
            except ValueError:
                break
            if not isinstance(nxt, dict):
                break
            rt_obj["nodes"] = list(rt_obj.get("nodes") or []) + list(nxt.get("nodes") or [])
            pi = nxt.get("pageInfo") or {}
            rt_obj["pageInfo"] = pi

    # 2. Files pagination (only when requested, e.g. collect migration detection)
    files_obj = node.get("files")
    if include_files and isinstance(files_obj, dict):
        pi = files_obj.get("pageInfo") or {}
        pages = 0
        while pi.get("hasNextPage") and pi.get("endCursor") and pages < 20:
            pages += 1
            rc, out, _ = run_fn(
                [
                    "gh", "api", "graphql",
                    "-f", f"query={GH_PR_FILES_PAGE_QUERY}",
                    "-F", f"owner={owner}", "-F", f"repo={repo}", "-F", f"num={num}",
                    "-F", f"cursor={pi['endCursor']}",
                ],
                timeout=timeout,
            )
            if rc != 0 or not out.strip():
                break
            try:
                nxt = (((json.loads(out).get("data") or {}).get("repository") or {}).get("pullRequest") or {}).get("files")
            except ValueError:
                break
            if not isinstance(nxt, dict):
                break
            files_obj["nodes"] = list(files_obj.get("nodes") or []) + list(nxt.get("nodes") or [])
            pi = nxt.get("pageInfo") or {}
            files_obj["pageInfo"] = pi

    # 3. Status check contexts pagination
    rollup_nodes = (node.get("commits") or {}).get("nodes") or []
    rollup = ((rollup_nodes[-1].get("commit") or {}).get("statusCheckRollup") or {}) if rollup_nodes else {}
    ctx_obj = rollup.get("contexts")
    if isinstance(ctx_obj, dict):
        pi = ctx_obj.get("pageInfo") or {}
        pages = 0
        while pi.get("hasNextPage") and pi.get("endCursor") and pages < 10:
            pages += 1
            rc, out, _ = run_fn(
                [
                    "gh", "api", "graphql",
                    "-f", f"query={GH_PR_CHECKS_PAGE_QUERY}",
                    "-F", f"owner={owner}", "-F", f"repo={repo}", "-F", f"num={num}",
                    "-F", f"cursor={pi['endCursor']}",
                ],
                timeout=timeout,
            )
            if rc != 0 or not out.strip():
                break
            try:
                pr_d = (((json.loads(out).get("data") or {}).get("repository") or {}).get("pullRequest") or {})
                cnodes = (pr_d.get("commits") or {}).get("nodes") or []
                nxt = (((cnodes[-1].get("commit") or {}).get("statusCheckRollup") or {}).get("contexts")) if cnodes else None
            except ValueError:
                break
            if not isinstance(nxt, dict):
                break
            ctx_obj["nodes"] = list(ctx_obj.get("nodes") or []) + list(nxt.get("nodes") or [])
            pi = nxt.get("pageInfo") or {}
            ctx_obj["pageInfo"] = pi

    return node


def _summarize_gh_pr_node(
    node: dict[str, Any],
    repo_slug: str,
    *,
    check_files_completeness: bool = True,
) -> dict[str, Any]:
    rt_obj = node.get("reviewThreads") or {}
    threads = rt_obj.get("nodes") or []
    unresolved = [t for t in threads if not t.get("isResolved")]
    files_obj = node.get("files") or {}
    files = [f.get("path", "") for f in (files_obj.get("nodes") or []) if f.get("path")]
    mig_files = [f for f in files if MIGRATION_PATH_RE.search(f)]
    rollup_nodes = (node.get("commits") or {}).get("nodes") or []
    rollup = ((rollup_nodes[-1].get("commit") or {}).get("statusCheckRollup") or {}) if rollup_nodes else {}
    rollup_state = rollup.get("state") or ""
    ctx_obj = rollup.get("contexts") or {}
    contexts = ctx_obj.get("nodes") or []
    checks: dict[str, int] = {}
    failing_checks: list[str] = []
    pending_checks: list[str] = []
    for ctx in contexts:
        if ctx.get("__typename") == "CheckRun":
            name = ctx.get("name") or "?"
            concl = ctx.get("conclusion") or ctx.get("status") or "UNKNOWN"
        else:
            name = ctx.get("context") or "?"
            concl = ctx.get("state") or "UNKNOWN"
        concl_u = str(concl).upper()
        checks[concl_u] = checks.get(concl_u, 0) + 1
        if concl_u in ("FAILURE", "ERROR", "TIMED_OUT", "ACTION_REQUIRED"):
            failing_checks.append(name)
        elif concl_u in ("PENDING", "IN_PROGRESS", "QUEUED", "EXPECTED"):
            pending_checks.append(name)

    incomplete_reasons: list[str] = []
    if node.get("state") == "OPEN":
        if (rt_obj.get("pageInfo") or {}).get("hasNextPage"):
            incomplete_reasons.append("reviewThreads truncated (>50)")
        if check_files_completeness and (files_obj.get("pageInfo") or {}).get("hasNextPage"):
            incomplete_reasons.append("files truncated (>50)")
        if (ctx_obj.get("pageInfo") or {}).get("hasNextPage"):
            incomplete_reasons.append("status checks truncated (>40)")

    head_repo = ((node.get("headRepository") or {}).get("nameWithOwner")) or ""
    is_cross_repo = bool(node.get("isCrossRepository")) or (bool(head_repo) and head_repo.lower() != repo_slug.lower())

    return {
        "repo": repo_slug,
        "number": node.get("number"),
        "title": node.get("title", ""),
        "state": node.get("state", ""),
        "isDraft": bool(node.get("isDraft")),
        "url": node.get("url", ""),
        "headRefName": node.get("headRefName", ""),
        "headRefOid": node.get("headRefOid", ""),
        "headRepository": head_repo,
        "isCrossRepository": is_cross_repo,
        "baseRefName": node.get("baseRefName", ""),
        "mergeable": node.get("mergeable", ""),
        "mergeStateStatus": node.get("mergeStateStatus", ""),
        "reviewDecision": node.get("reviewDecision"),
        "updatedAt": node.get("updatedAt"),
        "mergedAt": node.get("mergedAt"),
        "closedAt": node.get("closedAt"),
        "unresolved_thread_count": len(unresolved),
        "unresolved_threads": [
            {"path": t.get("path"), "line": t.get("line"), "outdated": t.get("isOutdated")}
            for t in unresolved[:15]
        ],
        "checks_rollup_state": rollup_state,
        "checks_summary": checks,
        "failing_checks": failing_checks,
        "pending_checks": pending_checks,
        "migration_files": sorted(set(mig_files)),
        "incomplete_evidence": bool(incomplete_reasons),
        "incomplete_reasons": incomplete_reasons,
    }


def collect_github_prs(
    repo_slugs: set[str],
    extra_pr_refs: set[str],
    *,
    inspected_branches_by_repo: dict[str, set[str]] | None = None,
    timeout: int = 25,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    """Batch-collect GitHub PR state via GraphQL (one query per repo + targeted lookups)."""
    if not shutil.which("gh"):
        return {}, {"status": "degraded", "reason": "gh CLI not found on PATH", "errors": {}}
    prs_by_repo: dict[str, list[dict[str, Any]]] = {}
    errors: dict[str, str] = {}
    truncated_repos: set[str] = set()

    def fetch_repo(slug: str) -> tuple[str, list[dict[str, Any]] | None, bool, str]:
        owner, _, repo = slug.partition("/")
        if not owner or not repo:
            return slug, None, False, "invalid repo slug"
        rc, out, err = run_cmd(
            ["gh", "api", "graphql", "-f", f"query={GH_REPO_PRS_QUERY}", "-F", f"owner={owner}", "-F", f"repo={repo}"],
            timeout=timeout,
        )
        if rc != 0:
            return slug, None, False, (err or out).strip()[:300]
        try:
            data = json.loads(out)
            pr_conn = ((data.get("data") or {}).get("repository") or {}).get("pullRequests") or {}
            nodes = pr_conn.get("nodes") or []
            has_more = bool((pr_conn.get("pageInfo") or {}).get("hasNextPage"))
            summarized: list[dict[str, Any]] = []
            for n in nodes:
                if not isinstance(n, dict):
                    continue
                n = paginate_pr_node(n, slug, include_files=True, timeout=timeout)
                summarized.append(_summarize_gh_pr_node(n, slug))
            return slug, summarized, has_more, ""
        except ValueError as exc:
            return slug, None, False, str(exc)

    all_slugs = set(repo_slugs)
    for ref in extra_pr_refs:
        slug, _, _ = ref.partition("#")
        if "/" in slug:
            all_slugs.add(slug)

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for slug, items, has_more, err in ex.map(fetch_repo, sorted(all_slugs)):
            if items is not None:
                prs_by_repo[slug] = items
                if has_more:
                    truncated_repos.add(slug)
            else:
                errors[slug] = err

    def fetch_single_pr_graphql(slug: str, num: int) -> dict[str, Any] | None:
        owner, _, repo = slug.partition("/")
        rc, out, _ = run_cmd(
            [
                "gh",
                "api",
                "graphql",
                "-f",
                f"query={GH_SINGLE_PR_QUERY}",
                "-F",
                f"owner={owner}",
                "-F",
                f"repo={repo}",
                "-F",
                f"num={num}",
            ],
            timeout=timeout,
        )
        if rc != 0 or not out.strip():
            return None
        try:
            node = ((json.loads(out).get("data") or {}).get("repository") or {}).get("pullRequest")
            if not isinstance(node, dict):
                return None
            node = paginate_pr_node(node, slug, include_files=True, timeout=timeout)
            return _summarize_gh_pr_node(node, slug)
        except ValueError:
            return None

    seen_refs = {f"{slug}#{pr['number']}" for slug, plist in prs_by_repo.items() for pr in plist}

    # For truncated repos (>40 PRs), query open PRs for any inspected non-default branch without a known open PR.
    if inspected_branches_by_repo:
        for slug in sorted(truncated_repos):
            if slug in errors:
                continue
            seen_open_branches = {
                pr.get("headRefName")
                for pr in prs_by_repo.get(slug, [])
                if pr.get("state") == "OPEN" and not pr.get("isCrossRepository")
            }
            for br in sorted(inspected_branches_by_repo.get(slug, set())):
                if not br or br in ("main", "master", "HEAD") or br in seen_open_branches:
                    continue
                rc, out, err = run_cmd(
                    ["gh", "pr", "list", "-R", slug, "--state", "open", "--head", br, "--json", "number"],
                    timeout=timeout,
                )
                if rc != 0:
                    errors[slug] = f"branch PR lookup failed for {br}: {(err or out).strip()[:160]}"
                    continue
                try:
                    found = json.loads(out) if out.strip() else []
                except ValueError:
                    errors[slug] = f"invalid JSON from branch PR lookup for {br}"
                    continue
                for row in found:
                    num = row.get("number")
                    if num is None or f"{slug}#{num}" in seen_refs:
                        continue
                    pr_obj = fetch_single_pr_graphql(slug, int(num))
                    if pr_obj:
                        prs_by_repo.setdefault(slug, []).append(pr_obj)
                        seen_refs.add(f"{slug}#{num}")
                    else:
                        errors[slug] = f"failed GraphQL lookup for {slug}#{num}"

    # Fetch any specifically referenced PR number that fell outside the 40 most recent via GraphQL.
    missing = sorted(r for r in extra_pr_refs if r not in seen_refs)
    if len(missing) > 20:
        for extra_ref in missing[20:]:
            eslug, _, _ = extra_ref.partition("#")
            if eslug and eslug not in errors:
                errors[eslug] = f"referenced PR lookup cap exceeded (skipped {extra_ref})"
    for ref in missing[:20]:
        slug, _, num_s = ref.partition("#")
        if slug in errors or not num_s.isdigit():
            continue
        pr_obj = fetch_single_pr_graphql(slug, int(num_s))
        if pr_obj:
            prs_by_repo.setdefault(slug, []).append(pr_obj)
            seen_refs.add(ref)
        else:
            # Never fabricate zero blockers on fallback; mark incomplete_evidence explicitly.
            prs_by_repo.setdefault(slug, []).append(
                {
                    "repo": slug,
                    "number": int(num_s),
                    "state": "UNKNOWN",
                    "incomplete_evidence": True,
                    "incomplete_reasons": ["GraphQL lookup failed for referenced PR"],
                    "unresolved_thread_count": None,
                    "unresolved_threads": [],
                    "checks_rollup_state": "",
                    "checks_summary": {},
                    "failing_checks": [],
                    "pending_checks": [],
                    "migration_files": [],
                }
            )
            errors[slug] = f"GraphQL lookup failed for {ref}"

    probe = {
        "status": "ok" if not errors else ("degraded" if prs_by_repo else "error"),
        "repos_queried": len(all_slugs),
        "repos_ok": len(prs_by_repo),
        "truncated_repos": sorted(truncated_repos),
        "errors": errors,
    }
    return prs_by_repo, probe


def collect_brot_db(brot_db_path: Path | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Read-only global inspection of ~/.local/share/brot/brot.db (bypasses session scoping)."""
    if brot_db_path is None:
        xdg = os.environ.get("XDG_DATA_HOME")
        base = Path(xdg) if xdg else Path.home() / ".local" / "share"
        brot_db_path = base / "brot" / "brot.db"
    if not brot_db_path.is_file():
        return [], {"status": "absent", "path": str(brot_db_path)}
    try:
        con = sqlite3.connect(f"file:{brot_db_path}?mode=ro", uri=True)
        con.row_factory = sqlite3.Row
        cols = {r[1] for r in con.execute("PRAGMA table_info(objects)").fetchall()}
        if "locator_key" not in cols:
            con.close()
            return [], {"status": "degraded", "reason": "unexpected objects schema", "path": str(brot_db_path)}
        rows = con.execute(
            "SELECT id, type, subtype, locator_key, status, orphaned FROM objects WHERE status NOT IN ('cleaned', 'gone') ORDER BY id"
        ).fetchall()
        objs: list[dict[str, Any]] = []
        for r in rows:
            lkey = r["locator_key"] or ""
            exists_on_disk: bool | None = None
            wt_real: str | None = None
            repo_git_real: str | None = None
            branch_name: str | None = None
            if lkey.startswith("worktree:"):
                wt_part, _, rest = lkey[len("worktree:") :].partition("?")
                wt_real = os.path.realpath(wt_part) if wt_part else None
                exists_on_disk = os.path.isdir(wt_part)
                if rest.startswith("repo="):
                    repo_git_real = os.path.realpath(rest[len("repo=") :])
            elif lkey.startswith("branch:"):
                repo_part, _, ref_part = lkey[len("branch:") :].partition("#")
                repo_git_real = os.path.realpath(repo_part) if repo_part else None
                if ref_part.startswith("refs/heads/"):
                    branch_name = ref_part[len("refs/heads/") :]
            objs.append(
                {
                    "id": r["id"],
                    "type": r["type"],
                    "subtype": r["subtype"],
                    "locator_key": lkey,
                    "status": r["status"],
                    "orphaned": bool(r["orphaned"]),
                    "exists_on_disk": exists_on_disk,
                    "worktree_path": wt_real,
                    "repo_git_dir": repo_git_real,
                    "branch_name": branch_name,
                }
            )
        con.close()
        return objs, {"status": "ok", "path": str(brot_db_path), "active_count": len(objs)}
    except sqlite3.Error as exc:
        return [], {"status": "degraded", "path": str(brot_db_path), "reason": str(exc)}


def compute_collisions_and_churn(
    windows: list[dict[str, Any]],
    git_by_path: dict[str, dict[str, Any]],
    prs_by_repo: dict[str, list[dict[str, Any]]],
    *,
    external_wt_owners: dict[str, list[str]] | None = None,
    external_cwd_owners: dict[str, list[str]] | None = None,
) -> dict[str, Any]:
    """Deterministically detect cross-window hazards and active churn."""
    cwd_owners: dict[str, list[int]] = {}
    wt_owners: dict[str, list[int]] = {}
    for w in windows:
        idx = w["index"]
        seen_cwd: set[str] = set()
        seen_wt: set[str] = set()
        for b in w["blocks"]:
            c = b.get("cwd") or ""
            if c and c not in seen_cwd:
                seen_cwd.add(c)
                cwd_owners.setdefault(c, []).append(idx)
            gi = git_by_path.get(c)
            if gi and gi.get("is_worktree") and gi.get("toplevel"):
                tl = gi["toplevel"]
                if tl not in seen_wt:
                    seen_wt.add(tl)
                    wt_owners.setdefault(tl, []).append(idx)

    shared_cwds: dict[str, list[Any]] = {}
    for c, idxs in cwd_owners.items():
        ext = (external_cwd_owners or {}).get(c, [])
        if len(idxs) + len(ext) > 1:
            shared_cwds[c] = [*idxs, *ext]

    shared_worktrees: dict[str, list[Any]] = {}
    for wt, idxs in wt_owners.items():
        ext = (external_wt_owners or {}).get(wt, [])
        if len(idxs) + len(ext) > 1:
            shared_worktrees[wt] = [*idxs, *ext]

    dirty_shared_checkouts: list[dict[str, Any]] = []
    for c, owners in shared_cwds.items():
        gi = git_by_path.get(c)
        if gi and gi.get("is_git") and (gi.get("dirty_count") or 0) > 0:
            dirty_shared_checkouts.append(
                {
                    "cwd": c,
                    "window_indices": owners,
                    "dirty_count": gi["dirty_count"],
                    "dirty_sample": gi.get("dirty_files", [])[:8],
                }
            )

    migration_collisions: list[dict[str, Any]] = []
    for slug, plist in prs_by_repo.items():
        open_mig_prs = [pr for pr in plist if pr.get("state") == "OPEN" and pr.get("migration_files")]
        if len(open_mig_prs) >= 2:
            migration_collisions.append(
                {
                    "repo": slug,
                    "prs": [
                        {"number": pr["number"], "branch": pr["headRefName"], "migrations": pr["migration_files"]}
                        for pr in open_mig_prs
                    ],
                }
            )

    active_churn_alerts: list[dict[str, Any]] = []
    for w in windows:
        for b in w["blocks"]:
            t_age = (b.get("transcript_summary") or {}).get("age_seconds")
            gi = git_by_path.get(b.get("cwd") or "")
            ahead = gi.get("ahead", 0) if gi and gi.get("is_git") else 0
            etime_s = b.get("fg_etime_seconds", 0)
            if t_age is not None and t_age < 300 and (ahead >= 15 or etime_s >= 14400):
                active_churn_alerts.append(
                    {
                        "index": w["index"],
                        "session_label": w["session_label"],
                        "window_label": w["window_label"],
                        "ahead_commits": ahead,
                        "process_etime_seconds": etime_s,
                        "reason": "Long-running active worker with high commit count or elapsed runtime — check for review churn",
                    }
                )

    return {
        "shared_cwds": shared_cwds,
        "shared_worktrees": shared_worktrees,
        "dirty_shared_checkouts": dirty_shared_checkouts,
        "migration_collisions": migration_collisions,
        "active_churn_alerts": active_churn_alerts,
    }


def classify_tier0(
    window: dict[str, Any],
    *,
    self_block_id: str | None,
    git_by_path: dict[str, dict[str, Any]],
    brot_by_window: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Deterministic zero-LLM pre-classification for unambiguous trivial windows."""
    blocks = window["blocks"]
    if self_block_id and any(b["block_id"] == self_block_id for b in blocks):
        return {
            "bucket": "ACTIVE_IN_PROGRESS",
            "rule": "SELF_WINDOW",
            "reason": "Current session-sweep analysis window",
        }
    if window.get("rex_degraded"):
        return None
    if len(blocks) == 1:
        b = blocks[0]
        if b.get("fg_pid") is None and b.get("ch_pid") is None and not b.get("cwd") and b.get("last_exit") is not None:
            return {
                "bucket": "SAFE_TO_CLOSE",
                "rule": "EXITED_ONESHOT",
                "reason": f"Exited one-shot command block (exit_code={b['last_exit'].get('exit_code')})",
            }
        if b.get("tool") == "shell" and b.get("blank_shell") and not b.get("anomalies") and not brot_by_window:
            gi = git_by_path.get(b.get("cwd") or "")
            if not gi or not gi.get("is_worktree"):
                return {
                    "bucket": "SAFE_TO_CLOSE",
                    "rule": "BLANK_SHELL",
                    "reason": "Idle shell tab with zero commands executed",
                }
        ts = b.get("transcript_summary") or {}
        if (
            b.get("tool") not in ("shell", "unknown")
            and ts.get("present")
            and not ts.get("unreadable")
            and isinstance(ts.get("age_seconds"), (int, float))
            and ts["age_seconds"] < 60
            and b.get("program_state") != "blocked"
        ):
            return {
                "bucket": "ACTIVE_IN_PROGRESS",
                "rule": "LIVE_STREAMING",
                "reason": f"Transcript actively updated {ts['age_seconds']:.0f}s ago",
            }
    return None


def build_clusters(facts: dict[str, Any], *, max_per_cluster: int = 12) -> list[dict[str, Any]]:
    """Shard windows into repo-connected components so any shared repo stays in one cluster."""
    git_by_path = facts.get("git_by_path") or {}
    repo_shared = facts.get("repo_shared") or {}
    prs_by_repo = facts.get("prs_by_repo") or {}
    windows = facts.get("windows") or []

    # Union-find over windows sharing ANY git_common_dir across ANY of their panes.
    parent: dict[int, int] = {int(w["index"]): int(w["index"]) for w in windows}

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    repo_to_first_win: dict[str, int] = {}
    win_repos: dict[int, list[str]] = {}
    for w in windows:
        idx = int(w["index"])
        repos: list[str] = []
        for b in w["blocks"]:
            for path_cand in [b.get("cwd") or "", *(b.get("mined_dirs") or [])]:
                gi = git_by_path.get(path_cand)
                if gi and gi.get("is_git") and gi.get("git_common_dir"):
                    cdir = gi["git_common_dir"]
                    if cdir not in repos:
                        repos.append(cdir)
                    if cdir in repo_to_first_win:
                        union(repo_to_first_win[cdir], idx)
                    else:
                        repo_to_first_win[cdir] = idx
        win_repos[idx] = repos

    # Group non-git windows by session label
    sess_to_first_win: dict[str, int] = {}
    for w in windows:
        idx = int(w["index"])
        if not win_repos[idx]:
            sl = w["session_label"]
            if sl in sess_to_first_win:
                union(sess_to_first_win[sl], idx)
            else:
                sess_to_first_win[sl] = idx

    components: dict[int, list[dict[str, Any]]] = {}
    for w in windows:
        components.setdefault(find(int(w["index"])), []).append(w)

    groups: list[tuple[str, list[dict[str, Any]]]] = []
    for root_idx, comp in components.items():
        all_repos = sorted({r for w in comp for r in win_repos[int(w["index"])]})
        if all_repos:
            key = f"repo:{Path(all_repos[0]).parent.name}:{all_repos[0]}"
        else:
            key = f"session:{comp[0]['session_label']}"
        groups.append((key, comp))
    groups.sort(key=lambda kv: (kv[0], kv[1][0]["index"]))

    clusters: list[dict[str, Any]] = []
    current_batch: list[dict[str, Any]] = []
    current_keys: list[str] = []

    def flush() -> None:
        nonlocal current_batch, current_keys
        if not current_batch:
            return
        cid = len(clusters) + 1
        compact_windows: list[dict[str, Any]] = []
        for w in current_batch:
            w_prs: list[dict[str, Any]] = []
            compact_blocks = []
            for b in w["blocks"]:
                gi = git_by_path.get(b.get("cwd") or "")
                mined_git = [
                    git_by_path[d]
                    for d in (b.get("mined_dirs") or [])
                    if d != b.get("cwd") and d in git_by_path
                ]
                common_dir = gi.get("git_common_dir", "") if gi and gi.get("is_git") else ""
                compact_blocks.append(
                    {
                        "block_id": b["block_id"],
                        "tool": b.get("tool"),
                        "program_state": b.get("program_state"),
                        "program_msg": b.get("program_msg"),
                        "program_updated_at": b.get("program_updated_at"),
                        "title": b.get("title"),
                        "cwd": b.get("cwd"),
                        "unsent_draft": b.get("unsent_draft"),
                        "anomalies": b.get("anomalies"),
                        "matched_agent_ids": b.get("matched_agent_ids"),
                        "transcript_summary": b.get("transcript_summary"),
                        "scrollback_tail": b.get("scrollback_tail"),
                        "git": gi,
                        "mined_git": mined_git,
                        "repo_worktrees": (repo_shared.get(common_dir) or {}).get("worktrees", []) if common_dir else [],
                        "remote_heads_known": bool((repo_shared.get(common_dir) or {}).get("ls_remote_ok")) if common_dir else False,
                        "remote_branch_exists": (
                            bool(gi.get("branch") in ((repo_shared.get(common_dir) or {}).get("remote_heads") or {}))
                            if gi and gi.get("is_git") and common_dir
                            else None
                        ),
                    }
                )
            for pr_ref in w.get("related_pr_refs", []):
                slug, _, num_s = pr_ref.partition("#")
                for pr in prs_by_repo.get(slug, []):
                    if str(pr.get("number")) == num_s:
                        w_prs.append(pr)
            compact_windows.append(
                {
                    "index": w["index"],
                    "session_label": w["session_label"],
                    "window_label": w["window_label"],
                    "rex_degraded": w.get("rex_degraded", False),
                    "tier0": w.get("tier0"),
                    "brot_objects": w.get("brot_objects", []),
                    "related_prs": w_prs,
                    "blocks": compact_blocks,
                }
            )
        clusters.append(
            {
                "cluster_id": cid,
                "keys": list(current_keys),
                "window_indices": [w["index"] for w in current_batch],
                "needs_semantic_audit": [w["index"] for w in current_batch if not w.get("tier0")],
                "collisions": facts.get("collisions", {}),
                "probes": facts.get("probes", {}),
                "windows": compact_windows,
            }
        )
        current_batch = []
        current_keys = []

    for key, g in groups:
        if current_batch and len(current_batch) + len(g) > max_per_cluster:
            flush()
        current_batch.extend(g)
        current_keys.append(key)
        if len(current_batch) >= max_per_cluster:
            flush()
    flush()
    return clusters


def collect_fleet(
    *,
    session_filters: list[str] | None = None,
    use_gh: bool = True,
    use_brot: bool = True,
    timeout: int = 20,
) -> dict[str, Any]:
    """Run the full strictly read-only deterministic collection pass."""
    collected_at = now_iso()
    rex_exe = shutil.which("rex")
    if not rex_exe:
        raise RuntimeError("rex CLI not found on PATH")
    rex_prefix = [rex_exe, "--autostart=false"]

    probes: dict[str, Any] = {}
    rc_who, out_who, _ = run_cmd(rex_prefix + ["whoami", "--json"], timeout=timeout)
    whoami = json.loads(out_who) if rc_who == 0 and out_who.strip() else {}
    self_block_id = os.environ.get("REX_BLOCK") or whoami.get("block_id")

    rc_ls, out_ls, err_ls = run_cmd(rex_prefix + ["ls", "--json"], timeout=timeout)
    if rc_ls != 0:
        raise RuntimeError(f"rex ls failed: {(err_ls or out_ls).strip()[:300]}")
    ls_data = json.loads(out_ls)
    all_sessions = ls_data.get("sessions", ls_data) if isinstance(ls_data, dict) else ls_data
    fset = set(session_filters) if session_filters else None

    # 1. Inspect ALL Rex sessions first (so --session filtering never hides external checkout owners).
    rex_errors: list[str] = []

    def inspect_session(s: dict[str, Any]) -> dict[str, Any]:
        sid = s.get("session_id") or s.get("id")
        slabel = s.get("label") or s.get("name") or sid
        in_scope = True if fset is None else (sid in fset or slabel in fset)
        rc_w, ow, ew = run_cmd(rex_prefix + ["window", "ls", "-s", sid, "--json"], timeout=timeout)
        rc_b, ob, eb = run_cmd(rex_prefix + ["block", "ls", "-s", sid, "--json"], timeout=timeout)
        wlist: list[dict[str, Any]] = []
        blist: list[dict[str, Any]] = []
        errs: list[str] = []
        windows_ok = False
        blocks_ok = False
        if rc_w == 0 and ow.strip():
            try:
                wd = json.loads(ow)
                wlist = wd if isinstance(wd, list) else wd.get("windows", [])
                windows_ok = True
            except ValueError as exc:
                errs.append(f"window ls invalid JSON for {slabel}: {exc}")
        else:
            errs.append(f"window ls failed for {slabel}: {(ew or ow).strip()[:160]}")
        if rc_b == 0 and ob.strip():
            try:
                bd = json.loads(ob)
                blist = bd if isinstance(bd, list) else bd.get("blocks", [])
                blocks_ok = True
            except ValueError as exc:
                errs.append(f"block ls invalid JSON for {slabel}: {exc}")
        else:
            errs.append(f"block ls failed for {slabel}: {(eb or ob).strip()[:160]}")
        return {
            "session_id": sid,
            "session_label": slabel,
            "in_scope": in_scope,
            "windows": wlist,
            "blocks": blist,
            "errors": errs,
            "windows_ok": windows_ok,
            "blocks_ok": blocks_ok,
        }

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        sess_details = list(ex.map(inspect_session, all_sessions))

    for sd in sess_details:
        rex_errors.extend(sd["errors"])

    probes["rex"] = {
        "status": "ok" if not rex_errors else "degraded",
        "session_count_total": len(all_sessions),
        "session_count": sum(1 for sd in sess_details if sd["in_scope"]),
        "degraded_sessions": [sd["session_id"] for sd in sess_details if sd["errors"]],
        "errors": rex_errors,
    }

    # For out-of-scope sessions (when --session is set), inspect only lightweight process/cwd for ownership protection.
    external_cwd_owners: dict[str, list[str]] = {}
    external_wt_owners: dict[str, list[str]] = {}
    ext_tasks: list[tuple[str, str, str]] = []
    if fset is not None:
        for sd in sess_details:
            if not sd["in_scope"]:
                for b in sd["blocks"]:
                    ext_tasks.append((sd["session_id"], sd["session_label"], b["block_id"]))

    def fetch_ext_cwd(task: tuple[str, str, str]) -> tuple[str, str]:
        sid, slabel, bid = task
        rc, out, _ = run_cmd(rex_prefix + ["block", "call", "-s", sid, "-b", bid, "process"], timeout=timeout)
        if rc == 0 and out.strip():
            try:
                proc = json.loads(out)
                fg = proc.get("foreground") or proc.get("child") or {}
                cwd = fg.get("cwd") or ""
                return slabel, cwd
            except ValueError:
                pass
        return slabel, ""

    ext_cwds_to_inspect: set[str] = set()
    if ext_tasks:
        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
            for slabel, cwd in ex.map(fetch_ext_cwd, ext_tasks):
                if cwd:
                    tag = f"external:{slabel}"
                    if tag not in external_cwd_owners.setdefault(cwd, []):
                        external_cwd_owners[cwd].append(tag)
                    ext_cwds_to_inspect.add(cwd)

    # 2. Fetch full block RPCs + bounded capture for in-scope sessions.
    block_tasks: list[tuple[str, str, dict[str, Any], dict[str, Any]]] = []
    in_scope_windows_meta: list[tuple[str, str, dict[str, Any], bool]] = []
    for sd in sess_details:
        if not sd["in_scope"]:
            continue
        wmap = {w["window_id"]: w for w in sd["windows"]}
        for w in sd["windows"]:
            in_scope_windows_meta.append((sd["session_id"], sd["session_label"], w, not sd["blocks_ok"]))
        for b in sd["blocks"]:
            block_tasks.append((sd["session_id"], sd["session_label"], wmap.get(b.get("window_id"), {}), b))

    def fetch_block(task: tuple[str, str, dict[str, Any], dict[str, Any]]) -> dict[str, Any]:
        sid, slabel, winfo, bsum = task
        bid = bsum["block_id"]
        rpc: dict[str, Any] = {}
        rpc_errors: list[str] = []
        for method in ("process", "program_status", "title"):
            rc, out, err = run_cmd(rex_prefix + ["block", "call", "-s", sid, "-b", bid, method], timeout=timeout)
            if rc == 0 and out.strip():
                try:
                    rpc[method] = json.loads(out)
                except ValueError:
                    rpc[method] = {"error": "invalid JSON"}
                    rpc_errors.append(f"{method}: invalid JSON")
            else:
                rpc[method] = {"error": (err or out).strip()[:200]}
                rpc_errors.append(f"{method}: {(err or out).strip()[:120]}")
        rc_c, out_c, err_c = run_cmd(
            rex_prefix + ["capture", "-s", sid, "-b", bid, "--trim", "--unwrap"], timeout=timeout
        )
        cap_raw = out_c if rc_c == 0 else f"[capture error: {err_c.strip()[:200]}]"
        cap_clean = redact(strip_ansi(cap_raw))
        cap_lines = cap_clean.splitlines()
        tail_text = "\n".join(cap_lines[-60:])[-6000:]
        mined_prs = sorted({f"{m.group(1)}/{m.group(2)}#{m.group(3)}" for m in GH_PR_URL_RE.finditer(cap_clean)})
        mined_dirs = mine_existing_git_dirs(cap_clean)
        return {
            "session_id": sid,
            "session_label": slabel,
            "window_id": winfo.get("window_id") or bsum.get("window_id"),
            "window_label": winfo.get("label") or bsum.get("window_id") or "",
            "block_id": bid,
            "block_label": bsum.get("label") or "",
            "rpc": rpc,
            "rpc_errors": rpc_errors,
            "scrollback_tail": tail_text,
            "unsent_draft": detect_unsent_prompt_draft(cap_raw),
            "blank_shell": is_blank_shell_capture(cap_raw),
            "mined_prs": mined_prs,
            "mined_dirs": mined_dirs,
        }

    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
        raw_blocks = list(ex.map(fetch_block, block_tasks))

    # 3. Collect ps table, PID registries, and sibling session-inventory.
    ps_table = _collect_ps_table(timeout=timeout)
    claude_pids, borg1_pids = _load_pid_registries()

    inv_script = resolve_inventory_script()
    inv_by_id: dict[str, dict[str, Any]] = {}
    if inv_script:
        rc_i, out_i, err_i = run_cmd(
            [sys.executable, str(inv_script), "list", "--json", "--include-subagents", "--since", "60d"],
            timeout=timeout,
        )
        if rc_i in (0, 1) and out_i.strip():
            try:
                inv_json = json.loads(out_i)
                for s_rec in inv_json.get("sessions", []):
                    sid_key = s_rec.get("id") or s_rec.get("session_id")
                    if sid_key:
                        inv_by_id[sid_key] = s_rec
                probes["session_inventory"] = {"status": "ok" if rc_i == 0 else "partial", "count": len(inv_by_id)}
            except ValueError as exc:
                probes["session_inventory"] = {"status": "degraded", "reason": str(exc)}
        else:
            probes["session_inventory"] = {"status": "degraded", "reason": (err_i or out_i).strip()[:200]}
    else:
        probes["session_inventory"] = {"status": "absent", "reason": "session-inventory helper not found"}

    all_pids: set[int] = set()
    block_pids_map: dict[str, list[int]] = {}
    for b in raw_blocks:
        proc = b["rpc"].get("process") or {}
        roots: list[int] = []
        for k in ("foreground", "child"):
            if isinstance(proc.get(k), dict) and proc[k].get("pid"):
                roots.append(int(proc[k]["pid"]))
        for anc in proc.get("ancestors") or []:
            if anc.get("pid"):
                roots.append(int(anc["pid"]))
        desc = _descendant_pids(roots, ps_table)
        block_pids_map[b["block_id"]] = desc
        all_pids.update(desc)

    lsof_files, lsof_listen = _collect_lsof_for_pids(all_pids, timeout=timeout)
    herdr_info: dict[str, Any] | None = None

    # 4. Enrich every block.
    all_mined_prs: set[str] = set()
    cwds_to_inspect: set[str] = set(ext_cwds_to_inspect)
    enriched_blocks: list[dict[str, Any]] = []

    for b in raw_blocks:
        proc = b["rpc"].get("process") or {}
        fg = proc.get("foreground") or {}
        ch = proc.get("child") or {}
        ancs = proc.get("ancestors") or []
        fg_pid = fg.get("pid")
        ch_pid = ch.get("pid")
        cwd = fg.get("cwd") or ch.get("cwd") or next((a.get("cwd") for a in ancs if a.get("cwd")), "") or ""
        if cwd:
            cwds_to_inspect.add(cwd)
        tool = detect_tool_name(fg or ch)

        pstat_recs = (b["rpc"].get("program_status") or {}).get("records") or []
        pstat = pstat_recs[-1] if pstat_recs else {}
        title = (b["rpc"].get("title") or {}).get("title", "")

        desc = block_pids_map.get(b["block_id"], [])
        raw_ids: list[str] = []
        anomalies: list[dict[str, Any]] = []
        for p in desc:
            if p in claude_pids and claude_pids[p].get("sessionId"):
                raw_ids.append(str(claude_pids[p]["sessionId"]))
            if p in borg1_pids:
                bsid = borg1_pids[p].get("session_id") or borg1_pids[p].get("sessionId")
                if bsid:
                    raw_ids.append(str(bsid))
            pinfo = ps_table.get(p, {})
            cmd = pinfo.get("cmd", "")
            for pat in (
                r"--resume\s+([0-9a-f-]{8,})",
                r"--conversation(?:=|\s+)([0-9a-f-]{8,})",
                r"--session\s+([A-Za-z0-9_-]{8,})",
                r"codex\s+resume\s+([0-9a-f-]{8,})",
                r"muse\s+resume\s+([0-9a-f-]{8,})",
            ):
                for m in re.finditer(pat, cmd):
                    raw_ids.append(m.group(1))
            for fn in lsof_files.get(p, []):
                if Path(fn).name.startswith("crash_"):
                    continue
                for m in UUID_RE.finditer(fn):
                    raw_ids.append(m.group(0))
            for sock in lsof_listen.get(p, []):
                anomalies.append({"kind": "listening_port", "pid": p, "socket": sock, "cmd": cmd[:120]})
            if p != fg_pid and p != ch_pid and pinfo.get("etime_seconds", 0) >= 3600 and POLLER_RE.search(cmd):
                anomalies.append({"kind": "stuck_poller", "pid": p, "etime": pinfo.get("etime"), "cmd": cmd[:140]})

        if tool == "herdr":
            if herdr_info is None:
                herdr_info = _inspect_herdr_counts(timeout=timeout)
            anomalies.append({"kind": "nested_multiplexer", "tool": "herdr", "details": herdr_info})
        elif tool == "tmux":
            anomalies.append({"kind": "nested_multiplexer", "tool": "tmux"})

        uniq_ids = list(dict.fromkeys(raw_ids))
        if tool == "agy":
            uniq_ids = filter_agy_uuids(uniq_ids)

        transcript_path: str | None = None
        for uid in uniq_ids:
            if uid in inv_by_id and inv_by_id[uid].get("transcript"):
                transcript_path = inv_by_id[uid]["transcript"]
                break
        if not transcript_path and tool == "agy":
            agy_base = (
                Path(os.environ["ANTIGRAVITY_APP_DATA_DIR"])
                if os.environ.get("ANTIGRAVITY_APP_DATA_DIR")
                else Path.home() / ".gemini" / "antigravity-cli"
            )
            for uid in uniq_ids:
                cand = agy_base / "brain" / uid / ".system_generated" / "logs" / "transcript.jsonl"
                if cand.is_file():
                    transcript_path = str(cand)
                    break

        tsum = parse_transcript_summary(transcript_path)
        mined_prs = sorted(set(b["mined_prs"]) | set(tsum.get("mined_prs", [])))
        all_mined_prs.update(mined_prs)
        ts_text = " ".join([tsum.get("head_prompt", "")] + [t.get("text", "") for t in tsum.get("tail_turns", [])])
        mined_dirs = sorted(set(b.get("mined_dirs", [])) | set(mine_existing_git_dirs(ts_text)))
        cwds_to_inspect.update(mined_dirs)

        fg_etime = ps_table.get(fg_pid, {}).get("etime_seconds", 0) if fg_pid else 0
        enriched_blocks.append(
            {
                "session_id": b["session_id"],
                "session_label": b["session_label"],
                "window_id": b["window_id"],
                "window_label": b["window_label"],
                "block_id": b["block_id"],
                "block_label": b["block_label"],
                "tool": tool,
                "fg_pid": fg_pid,
                "ch_pid": ch_pid,
                "fg_etime_seconds": fg_etime,
                "last_exit": proc.get("last_exit"),
                "cwd": cwd,
                "title": title,
                "program_app": pstat.get("app", ""),
                "program_state": pstat.get("state", ""),
                "program_msg": redact(str(pstat.get("msg", "")))[:200],
                "program_updated_at": pstat.get("updated_at", ""),
                "rpc_errors": b["rpc_errors"],
                "matched_agent_ids": uniq_ids,
                "transcript_summary": tsum,
                "scrollback_tail": b["scrollback_tail"],
                "unsent_draft": b["unsent_draft"],
                "blank_shell": b["blank_shell"],
                "anomalies": anomalies,
                "mined_prs": mined_prs,
                "mined_dirs": mined_dirs,
            }
        )

    # 5. Deduplicated git & worktree inspection across all CWDs (including external sessions).
    git_by_path: dict[str, dict[str, Any]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for gi in ex.map(lambda p: inspect_git_dir(p, timeout=timeout), sorted(cwds_to_inspect)):
            git_by_path[gi["path"]] = gi

    for ext_cwd, ext_tags in external_cwd_owners.items():
        gi = git_by_path.get(ext_cwd)
        if gi and gi.get("is_worktree") and gi.get("toplevel"):
            for tag in ext_tags:
                if tag not in external_wt_owners.setdefault(gi["toplevel"], []):
                    external_wt_owners[gi["toplevel"]].append(tag)

    repo_roots: dict[str, str] = {}
    github_slugs: set[str] = set()
    inspected_branches_by_repo: dict[str, set[str]] = {}
    for gi in git_by_path.values():
        if gi.get("is_git"):
            repo_roots.setdefault(gi["git_common_dir"], gi["toplevel"])
            slug = gi.get("github_slug", "")
            if slug:
                github_slugs.add(slug)
                if gi.get("branch"):
                    inspected_branches_by_repo.setdefault(slug, set()).add(gi["branch"])

    repo_shared: dict[str, dict[str, Any]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for rs in ex.map(lambda kv: collect_repo_shared_git(kv[0], kv[1], timeout=timeout), repo_roots.items()):
            repo_shared[rs["git_common_dir"]] = rs

    # 6. Batched GitHub GraphQL PR collection.
    if use_gh:
        prs_by_repo, gh_probe = collect_github_prs(
            github_slugs,
            all_mined_prs,
            inspected_branches_by_repo=inspected_branches_by_repo,
            timeout=timeout,
        )
    else:
        prs_by_repo, gh_probe = {}, {"status": "skipped", "reason": "--no-gh", "errors": {}}
    probes["github"] = gh_probe

    # 7. Global read-only brot.db lookup.
    if use_brot:
        brot_objects, brot_probe = collect_brot_db()
    else:
        brot_objects, brot_probe = [], {"status": "skipped", "reason": "--no-brot"}
    probes["brot"] = brot_probe

    # 8. Build authoritative window list (from window ls + any blocks) so failed block ls never drops windows.
    blocks_by_win: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for b in enriched_blocks:
        blocks_by_win.setdefault((b["session_id"], b["window_id"]), []).append(b)

    windows: list[dict[str, Any]] = []
    seen_win_keys: set[tuple[str, str]] = set()
    widx = 0

    def add_window(sid: str, slabel: str, wid: str, wlabel: str, wblocks: list[dict[str, Any]], degraded: bool) -> None:
        nonlocal widx
        widx += 1
        related_prs: set[str] = set()
        matched_brot: list[dict[str, Any]] = []
        block_rpc_degraded = degraded or not wblocks or any(bool(b.get("rpc_errors")) for b in wblocks)
        for b in wblocks:
            related_prs.update(b["mined_prs"])
            gi = git_by_path.get(b["cwd"])
            if gi and gi.get("is_git"):
                slug = gi.get("github_slug", "")
                br = gi.get("branch", "")
                tl_real = os.path.realpath(gi["toplevel"])
                cdir_real = os.path.realpath(gi["git_common_dir"])
                if slug and br:
                    for pr in prs_by_repo.get(slug, []):
                        if pr.get("headRefName") == br and not pr.get("isCrossRepository"):
                            related_prs.add(f"{slug}#{pr['number']}")
                for bo in brot_objects:
                    matched = False
                    if bo.get("worktree_path") and bo["worktree_path"] == tl_real:
                        matched = True
                    elif (
                        bo.get("repo_git_dir") == cdir_real
                        and bo.get("branch_name")
                        and br not in ("main", "master", "HEAD")
                        and bo["branch_name"] == br
                    ):
                        matched = True
                    if matched and bo not in matched_brot:
                        matched_brot.append(bo)

        win_obj: dict[str, Any] = {
            "index": widx,
            "session_id": sid,
            "session_label": slabel,
            "window_id": wid,
            "window_label": wlabel,
            "rex_degraded": block_rpc_degraded,
            "blocks": wblocks,
            "related_pr_refs": sorted(related_prs),
            "brot_objects": matched_brot,
        }
        win_obj["tier0"] = classify_tier0(
            win_obj,
            self_block_id=self_block_id,
            git_by_path=git_by_path,
            brot_by_window=matched_brot,
        )
        windows.append(win_obj)

    for sid, slabel, winfo, blocks_failed in in_scope_windows_meta:
        wid = winfo["window_id"]
        wlabel = winfo.get("label") or wid
        seen_win_keys.add((sid, wid))
        add_window(sid, slabel, wid, wlabel, blocks_by_win.get((sid, wid), []), blocks_failed)

    degraded_sess_ids = {sd["session_id"] for sd in sess_details if sd["errors"]}
    for (sid, wid), wblocks in blocks_by_win.items():
        if (sid, wid) not in seen_win_keys:
            add_window(sid, wblocks[0]["session_label"], wid, wblocks[0]["window_label"], wblocks, sid in degraded_sess_ids)

    collisions = compute_collisions_and_churn(
        windows,
        git_by_path,
        prs_by_repo,
        external_wt_owners=external_wt_owners,
        external_cwd_owners=external_cwd_owners,
    )

    return {
        "schema_version": 1,
        "collected_at": collected_at,
        "self_block_id": self_block_id,
        "probes": probes,
        "summary": {
            "session_count": probes["rex"]["session_count"],
            "window_count": len(windows),
            "block_count": len(enriched_blocks),
            "tier0_settled": sum(1 for w in windows if w.get("tier0")),
            "needs_semantic_audit": sum(1 for w in windows if not w.get("tier0")),
            "brot_active_total": len(brot_objects),
        },
        "windows": windows,
        "git_by_path": git_by_path,
        "repo_shared": repo_shared,
        "prs_by_repo": prs_by_repo,
        "brot_active_objects": brot_objects,
        "collisions": collisions,
    }
