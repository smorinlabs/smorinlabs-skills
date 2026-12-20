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


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def redact(text: str) -> str:
    return TOKEN_REDACT_RE.sub("[REDACTED]", text)


def mine_existing_git_dirs(text: str, *, limit: int = 8) -> list[str]:
    """Extract existing local git directory paths mentioned in scrollback or transcript text."""
    found: list[str] = []
    seen: set[str] = set()
    home = str(Path.home())
    for m in LOCAL_DIR_RE.finditer(text):
        raw = m.group(1).rstrip(".,;:)]}'\"")
        if raw.startswith("~/"):
            cand = os.path.join(home, raw[2:])
        else:
            cand = raw
        if cand in seen or cand in ("/", home, "/tmp", "/var", "/etc", "/usr", "/opt"):
            continue
        # Only inspect concrete directories that contain a .git entry (repo root or worktree).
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


def run_cmd(argv: list[str], *, cwd: str | None = None, timeout: int = 20) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            argv,
            cwd=cwd,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, "", str(exc)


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
        # Ignore obvious TUI chrome / hints / markdown blockquotes far above bottom.
        if idx < max(0, len(lines) - 10):
            continue
        if candidate.lower().startswith(("type ", "ask ", "enter ", "press ", "?", "your steps")):
            continue
        # Look for box-drawing border near prompt line (agent TUI input box).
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


def _collect_ps_table() -> dict[int, dict[str, Any]]:
    rc, out, _ = run_cmd(["ps", "-axo", "pid=,ppid=,pgid=,tty=,stat=,etime=,command="], timeout=10)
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


def _collect_lsof_for_pids(pids: set[int]) -> tuple[dict[int, list[str]], dict[int, list[str]]]:
    """Return (session_files_by_pid, listening_sockets_by_pid)."""
    if not pids:
        return {}, {}
    pid_arg = ",".join(str(p) for p in sorted(pids))
    rc, out, _ = run_cmd(["lsof", "-n", "-P", "-p", pid_arg], timeout=15)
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
                d = json.loads(p.read_text())
                pid = int(d.get("pid") or p.stem)
                claude_map[pid] = d
            except (OSError, ValueError):
                continue
    borg1_map: dict[int, dict[str, Any]] = {}
    bdir = Path.home() / ".borg1" / "run"
    if bdir.is_dir():
        for p in bdir.glob("*.json"):
            try:
                d = json.loads(p.read_text())
                pid = int(d.get("pid") or p.stem)
                borg1_map[pid] = d
            except (OSError, ValueError):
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


def _inspect_herdr_counts() -> dict[str, Any] | None:
    exe = shutil.which("herdr")
    if not exe:
        return None
    rc, out, err = run_cmd([exe, "status"], timeout=10)
    if rc != 0:
        return {"status": "degraded", "error": (err or out)[:200]}
    rc_w, out_w, _ = run_cmd([exe, "workspace", "list"], timeout=10)
    rc_a, out_a, _ = run_cmd([exe, "agent", "list"], timeout=10)
    return {
        "status": "ok",
        "status_excerpt": "\n".join(out.splitlines()[:10]),
        "workspace_lines": len([l for l in out_w.splitlines() if l.strip()]) if rc_w == 0 else None,
        "agent_lines": len([l for l in out_a.splitlines() if l.strip()]) if rc_a == 0 else None,
    }


def inspect_git_dir(path_str: str) -> dict[str, Any]:
    """Read-only git & worktree inspection for one directory."""
    info: dict[str, Any] = {
        "path": path_str,
        "exists": os.path.isdir(path_str),
        "is_git": False,
    }
    if not info["exists"]:
        return info
    rc, out, _ = run_cmd(
        ["git", "-C", path_str, "rev-parse", "--show-toplevel", "--git-dir", "--git-common-dir", "--abbrev-ref", "HEAD", "HEAD"],
        timeout=10,
    )
    if rc != 0:
        return info
    lines = out.strip().splitlines()
    if len(lines) < 5:
        return info
    toplevel = os.path.realpath(lines[0])
    git_dir = os.path.realpath(os.path.join(path_str, lines[1]))
    common_dir = os.path.realpath(os.path.join(path_str, lines[2]))
    branch = lines[3]
    head_oid = lines[4]
    is_worktree = git_dir != common_dir

    rc_st, out_st, _ = run_cmd(["git", "-C", path_str, "status", "--porcelain=v2", "--branch"], timeout=10)
    headers = [l for l in out_st.splitlines() if l.startswith("#")]
    dirty_lines = [l for l in out_st.splitlines() if not l.startswith("#")]
    dirty_hash = hashlib.sha256("\n".join(dirty_lines).encode("utf-8")).hexdigest()[:16]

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
    rc_sym, out_sym, _ = run_cmd(["git", "-C", path_str, "symbolic-ref", "refs/remotes/origin/HEAD"], timeout=5)
    if rc_sym == 0 and out_sym.strip():
        default_ref = out_sym.strip().replace("refs/remotes/", "")
    else:
        for cand in ("origin/main", "origin/master"):
            rc_c, _, _ = run_cmd(["git", "-C", path_str, "rev-parse", "--verify", cand], timeout=5)
            if rc_c == 0:
                default_ref = cand
                break

    ahead, behind = 0, 0
    is_ancestor = False
    if default_ref:
        rc_ab, out_ab, _ = run_cmd(["git", "-C", path_str, "rev-list", "--left-right", "--count", f"{default_ref}...HEAD"], timeout=10)
        if rc_ab == 0 and len(out_ab.strip().split()) == 2:
            behind, ahead = (int(x) for x in out_ab.strip().split())
        rc_anc, _, _ = run_cmd(["git", "-C", path_str, "merge-base", "--is-ancestor", "HEAD", default_ref], timeout=5)
        is_ancestor = rc_anc == 0
        if ahead > 0:
            rc_mf, out_mf, _ = run_cmd(["git", "-C", path_str, "diff", "--name-only", f"{default_ref}...HEAD"], timeout=10)
            if rc_mf == 0:
                for fn in out_mf.splitlines():
                    if MIGRATION_PATH_RE.search(fn) and fn not in migration_files:
                        migration_files.append(fn)

    rc_sh, out_sh, _ = run_cmd(["git", "-C", path_str, "stash", "list"], timeout=5)
    stashes = [l for l in out_sh.splitlines() if l.strip()] if rc_sh == 0 else []

    rc_rem, out_rem, _ = run_cmd(["git", "-C", path_str, "remote", "get-url", "origin"], timeout=5)
    origin_url = out_rem.strip() if rc_rem == 0 else ""
    gh_slug = ""
    m_gh = GH_REMOTE_RE.search(origin_url)
    if m_gh:
        gh_slug = f"{m_gh.group(1)}/{m_gh.group(2)}"

    info.update(
        {
            "is_git": True,
            "toplevel": toplevel,
            "git_common_dir": common_dir,
            "is_worktree": is_worktree,
            "branch": branch,
            "head_oid": head_oid,
            "default_ref": default_ref,
            "ahead": ahead,
            "behind": behind,
            "is_ancestor_of_origin_default": is_ancestor,
            "dirty_count": len(dirty_lines),
            "dirty_hash": dirty_hash,
            "dirty_files": dirty_files[:30],
            "status_headers": headers,
            "stash_count": len(stashes),
            "stashes": stashes[:10],
            "migration_files": sorted(set(migration_files)),
            "github_slug": gh_slug,
        }
    )
    return info


def collect_repo_shared_git(common_dir: str, toplevel: str) -> dict[str, Any]:
    """Repo-level read-only git facts (worktree list + ls-remote heads)."""
    rc_wt, out_wt, _ = run_cmd(["git", "-C", toplevel, "worktree", "list", "--porcelain"], timeout=10)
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

    rc_ls, out_ls, err_ls = run_cmd(["git", "-C", toplevel, "ls-remote", "--heads", "origin"], timeout=15)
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
      nodes {
        number title state isDraft url headRefName headRefOid baseRefName
        mergeable mergeStateStatus reviewDecision updatedAt mergedAt closedAt
        files(first:50) { nodes { path } }
        reviewThreads(first:50) {
          nodes { isResolved isOutdated path line }
        }
        commits(last:1) {
          nodes {
            commit {
              statusCheckRollup {
                state
                contexts(first:40) {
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


def _summarize_gh_pr_node(node: dict[str, Any], repo_slug: str) -> dict[str, Any]:
    threads = (node.get("reviewThreads") or {}).get("nodes") or []
    unresolved = [t for t in threads if not t.get("isResolved")]
    files = [f.get("path", "") for f in ((node.get("files") or {}).get("nodes") or []) if f.get("path")]
    mig_files = [f for f in files if MIGRATION_PATH_RE.search(f)]
    rollup_nodes = ((node.get("commits") or {}).get("nodes") or [])
    rollup = ((rollup_nodes[-1].get("commit") or {}).get("statusCheckRollup") or {}) if rollup_nodes else {}
    rollup_state = rollup.get("state") or ""
    contexts = (rollup.get("contexts") or {}).get("nodes") or []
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
    return {
        "repo": repo_slug,
        "number": node.get("number"),
        "title": node.get("title", ""),
        "state": node.get("state", ""),
        "isDraft": bool(node.get("isDraft")),
        "url": node.get("url", ""),
        "headRefName": node.get("headRefName", ""),
        "headRefOid": node.get("headRefOid", ""),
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
    }


def collect_github_prs(repo_slugs: set[str], extra_pr_refs: set[str]) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    """Batch-collect GitHub PR state via GraphQL (one query per repo + alias query for mined refs)."""
    if not shutil.which("gh"):
        return {}, {"status": "degraded", "reason": "gh CLI not found on PATH"}
    prs_by_repo: dict[str, list[dict[str, Any]]] = {}
    errors: dict[str, str] = {}

    def fetch_repo(slug: str) -> tuple[str, list[dict[str, Any]] | None, str]:
        owner, _, repo = slug.partition("/")
        if not owner or not repo:
            return slug, None, "invalid repo slug"
        rc, out, err = run_cmd(
            ["gh", "api", "graphql", "-f", f"query={GH_REPO_PRS_QUERY}", "-F", f"owner={owner}", "-F", f"repo={repo}"],
            timeout=25,
        )
        if rc != 0:
            return slug, None, (err or out).strip()[:300]
        try:
            data = json.loads(out)
            nodes = (((data.get("data") or {}).get("repository") or {}).get("pullRequests") or {}).get("nodes") or []
            return slug, [_summarize_gh_pr_node(n, slug) for n in nodes if isinstance(n, dict)], ""
        except ValueError as exc:
            return slug, None, str(exc)

    all_slugs = set(repo_slugs)
    for ref in extra_pr_refs:
        slug, _, _ = ref.partition("#")
        if "/" in slug:
            all_slugs.add(slug)

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for slug, items, err in ex.map(fetch_repo, sorted(all_slugs)):
            if items is not None:
                prs_by_repo[slug] = items
            else:
                errors[slug] = err

    # Fetch any specifically referenced PR number that fell outside the 40 most recent in its repo.
    seen_refs = {f"{slug}#{pr['number']}" for slug, plist in prs_by_repo.items() for pr in plist}
    missing = sorted(r for r in extra_pr_refs if r not in seen_refs)
    if missing:
        for ref in missing[:20]:
            slug, _, num_s = ref.partition("#")
            if slug in errors:
                continue
            rc, out, err = run_cmd(
                [
                    "gh",
                    "pr",
                    "view",
                    num_s,
                    "-R",
                    slug,
                    "--json",
                    "number,title,state,isDraft,url,headRefName,headRefOid,baseRefName,mergeable,mergeStateStatus,reviewDecision,updatedAt,mergedAt,closedAt",
                ],
                timeout=15,
            )
            if rc == 0 and out.strip():
                try:
                    d = json.loads(out)
                    d["repo"] = slug
                    d.setdefault("unresolved_thread_count", 0)
                    d.setdefault("unresolved_threads", [])
                    d.setdefault("checks_rollup_state", "")
                    d.setdefault("checks_summary", {})
                    d.setdefault("failing_checks", [])
                    d.setdefault("pending_checks", [])
                    d.setdefault("migration_files", [])
                    prs_by_repo.setdefault(slug, []).append(d)
                except ValueError:
                    pass

    probe = {
        "status": "ok" if not errors else ("degraded" if prs_by_repo else "error"),
        "repos_queried": len(all_slugs),
        "repos_ok": len(prs_by_repo),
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
            # Check on-disk existence for worktrees to distinguish live vs stale brot records
            exists_on_disk: bool | None = None
            if lkey.startswith("worktree:"):
                wt_path = lkey[len("worktree:") :].split("?", 1)[0]
                exists_on_disk = os.path.isdir(wt_path)
            objs.append(
                {
                    "id": r["id"],
                    "type": r["type"],
                    "subtype": r["subtype"],
                    "locator_key": lkey,
                    "status": r["status"],
                    "orphaned": bool(r["orphaned"]),
                    "exists_on_disk": exists_on_disk,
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
) -> dict[str, Any]:
    """Deterministically detect cross-window hazards and active churn."""
    cwd_owners: dict[str, list[int]] = {}
    wt_owners: dict[str, list[int]] = {}
    for w in windows:
        idx = w["index"]
        seen_cwd: set[str] = set()
        for b in w["blocks"]:
            c = b.get("cwd") or ""
            if c and c not in seen_cwd:
                seen_cwd.add(c)
                cwd_owners.setdefault(c, []).append(idx)
                gi = git_by_path.get(c)
                if gi and gi.get("is_worktree"):
                    wt_owners.setdefault(gi["toplevel"], []).append(idx)

    shared_cwds = {c: idxs for c, idxs in cwd_owners.items() if len(idxs) > 1}
    shared_worktrees = {wt: idxs for wt, idxs in wt_owners.items() if len(idxs) > 1}

    dirty_shared_checkouts: list[dict[str, Any]] = []
    for c, idxs in shared_cwds.items():
        gi = git_by_path.get(c)
        if gi and gi.get("is_git") and gi.get("dirty_count", 0) > 0:
            dirty_shared_checkouts.append(
                {
                    "cwd": c,
                    "window_indices": idxs,
                    "dirty_count": gi["dirty_count"],
                    "dirty_sample": gi["dirty_files"][:8],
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
    if len(blocks) == 1:
        b = blocks[0]
        # Exited one-shot command block (no foreground/child process, empty CWD, last_exit set)
        if b.get("fg_pid") is None and b.get("ch_pid") is None and not b.get("cwd") and b.get("last_exit") is not None:
            return {
                "bucket": "SAFE_TO_CLOSE",
                "rule": "EXITED_ONESHOT",
                "reason": f"Exited one-shot command block (exit_code={b['last_exit'].get('exit_code')})",
            }
        # Unused blank shell with zero commands run and no local side effects
        if b.get("tool") == "shell" and b.get("blank_shell") and not b.get("anomalies") and not brot_by_window:
            gi = git_by_path.get(b.get("cwd") or "")
            if not gi or not gi.get("is_worktree"):
                return {
                    "bucket": "SAFE_TO_CLOSE",
                    "rule": "BLANK_SHELL",
                    "reason": "Idle shell tab with zero commands executed",
                }
        # Actively streaming transcript right now (< 60s old) + live non-shell agent process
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
    """Shard windows by repo/project cluster into compact Evidence Packets for semantic subagents."""
    git_by_path = facts.get("git_by_path") or {}
    repo_shared = facts.get("repo_shared") or {}
    prs_by_repo = facts.get("prs_by_repo") or {}
    windows = facts.get("windows") or []

    groups: dict[str, list[dict[str, Any]]] = {}
    for w in windows:
        cluster_key = ""
        for b in w["blocks"]:
            gi = git_by_path.get(b.get("cwd") or "")
            if gi and gi.get("is_git") and gi.get("git_common_dir"):
                cluster_key = f"repo:{Path(gi['git_common_dir']).parent.name}:{gi['git_common_dir']}"
                break
        if not cluster_key:
            cluster_key = f"session:{w['session_label']}"
        groups.setdefault(cluster_key, []).append(w)

    # Pack small single-window groups together while keeping same-repo windows strictly together.
    clusters: list[dict[str, Any]] = []
    current_batch: list[dict[str, Any]] = []
    current_keys: list[str] = []

    def flush() -> None:
        nonlocal current_batch, current_keys
        if not current_batch:
            return
        cid = len(clusters) + 1
        touched_repos: set[str] = set()
        compact_windows: list[dict[str, Any]] = []
        for w in current_batch:
            w_prs: list[dict[str, Any]] = []
            compact_blocks = []
            for b in w["blocks"]:
                gi = git_by_path.get(b.get("cwd") or "")
                slug = gi.get("github_slug", "") if gi else ""
                if slug:
                    touched_repos.add(slug)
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

    for key in sorted(groups.keys()):
        g = groups[key]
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
    rc_who, out_who, _ = run_cmd(rex_prefix + ["whoami", "--json"], timeout=10)
    whoami = json.loads(out_who) if rc_who == 0 and out_who.strip() else {}
    self_block_id = os.environ.get("REX_BLOCK") or whoami.get("block_id")

    rc_ls, out_ls, err_ls = run_cmd(rex_prefix + ["ls", "--json"], timeout=15)
    if rc_ls != 0:
        raise RuntimeError(f"rex ls failed: {(err_ls or out_ls).strip()[:300]}")
    ls_data = json.loads(out_ls)
    raw_sessions = ls_data.get("sessions", ls_data) if isinstance(ls_data, dict) else ls_data
    if session_filters:
        fset = set(session_filters)
        raw_sessions = [
            s for s in raw_sessions if s.get("session_id") in fset or s.get("label") in fset
        ]
    probes["rex"] = {"status": "ok", "session_count": len(raw_sessions)}

    # 1. Inspect every Rex session's windows & blocks in parallel.
    def inspect_session(s: dict[str, Any]) -> dict[str, Any]:
        sid = s.get("session_id") or s.get("id")
        slabel = s.get("label") or s.get("name") or sid
        _, ow, _ = run_cmd(rex_prefix + ["window", "ls", "-s", sid, "--json"], timeout=timeout)
        _, ob, _ = run_cmd(rex_prefix + ["block", "ls", "-s", sid, "--json"], timeout=timeout)
        wdata = json.loads(ow) if ow.strip() else {}
        bdata = json.loads(ob) if ob.strip() else {}
        wlist = wdata if isinstance(wdata, list) else wdata.get("windows", [])
        blist = bdata if isinstance(bdata, list) else bdata.get("blocks", [])
        return {"session_id": sid, "session_label": slabel, "windows": wlist, "blocks": blist}

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        sess_details = list(ex.map(inspect_session, raw_sessions))

    # 2. Fetch block RPCs (process, program_status, title) & bounded capture in parallel.
    block_tasks: list[tuple[str, str, dict[str, Any], dict[str, Any]]] = []
    for sd in sess_details:
        wmap = {w["window_id"]: w for w in sd["windows"]}
        for b in sd["blocks"]:
            block_tasks.append((sd["session_id"], sd["session_label"], wmap.get(b.get("window_id"), {}), b))

    def fetch_block(task: tuple[str, str, dict[str, Any], dict[str, Any]]) -> dict[str, Any]:
        sid, slabel, winfo, bsum = task
        bid = bsum["block_id"]
        rpc: dict[str, Any] = {}
        for method in ("process", "program_status", "title"):
            rc, out, err = run_cmd(rex_prefix + ["block", "call", "-s", sid, "-b", bid, method], timeout=timeout)
            if rc == 0 and out.strip():
                try:
                    rpc[method] = json.loads(out)
                except ValueError:
                    rpc[method] = {"raw": out.strip()}
            else:
                rpc[method] = {"error": err.strip()[:200]}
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
            "scrollback_tail": tail_text,
            "unsent_draft": detect_unsent_prompt_draft(cap_raw),
            "blank_shell": is_blank_shell_capture(cap_raw),
            "mined_prs": mined_prs,
            "mined_dirs": mined_dirs,
        }

    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
        raw_blocks = list(ex.map(fetch_block, block_tasks))

    # 3. Collect ps table, PID registries, and sibling session-inventory in parallel.
    ps_table = _collect_ps_table()
    claude_pids, borg1_pids = _load_pid_registries()

    inv_script = resolve_inventory_script()
    inv_by_id: dict[str, dict[str, Any]] = {}
    if inv_script:
        rc_i, out_i, err_i = run_cmd(
            [sys.executable, str(inv_script), "list", "--json", "--include-subagents", "--since", "60d"],
            timeout=90,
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

    # Gather all PIDs + descendants for one lsof pass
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

    lsof_files, lsof_listen = _collect_lsof_for_pids(all_pids)
    herdr_info: dict[str, Any] | None = None

    # 4. Enrich every block with exact tool, CWD, agent session, transcript summary, and anomalies.
    all_mined_prs: set[str] = set()
    cwds_to_inspect: set[str] = set()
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

        # Match agent session IDs across descendants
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
                # Skip crash log filenames explicitly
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
                herdr_info = _inspect_herdr_counts()
            anomalies.append({"kind": "nested_multiplexer", "tool": "herdr", "details": herdr_info})
        elif tool == "tmux":
            anomalies.append({"kind": "nested_multiplexer", "tool": "tmux"})

        uniq_ids = list(dict.fromkeys(raw_ids))
        if tool == "agy":
            uniq_ids = filter_agy_uuids(uniq_ids)

        # Pick best transcript path from session-inventory or direct agy brain lookup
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

    # 5. Deduplicated git & worktree inspection across all CWDs.
    git_by_path: dict[str, dict[str, Any]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for gi in ex.map(inspect_git_dir, sorted(cwds_to_inspect)):
            git_by_path[gi["path"]] = gi

    repo_roots: dict[str, str] = {}
    github_slugs: set[str] = set()
    for gi in git_by_path.values():
        if gi.get("is_git"):
            repo_roots.setdefault(gi["git_common_dir"], gi["toplevel"])
            if gi.get("github_slug"):
                github_slugs.add(gi["github_slug"])

    repo_shared: dict[str, dict[str, Any]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for rs in ex.map(lambda kv: collect_repo_shared_git(kv[0], kv[1]), repo_roots.items()):
            repo_shared[rs["git_common_dir"]] = rs

    # 6. Batched GitHub GraphQL PR collection.
    if use_gh:
        prs_by_repo, gh_probe = collect_github_prs(github_slugs, all_mined_prs)
    else:
        prs_by_repo, gh_probe = {}, {"status": "skipped", "reason": "--no-gh"}
    probes["github"] = gh_probe

    # 7. Global read-only brot.db lookup.
    if use_brot:
        brot_objects, brot_probe = collect_brot_db()
    else:
        brot_objects, brot_probe = [], {"status": "skipped", "reason": "--no-brot"}
    probes["brot"] = brot_probe

    # 8. Group blocks into globally numbered windows (#1..#N) and join PRs + brot + Tier 0.
    by_sess: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for b in enriched_blocks:
        by_sess.setdefault((b["session_id"], b["session_label"]), []).append(b)

    windows: list[dict[str, Any]] = []
    widx = 0
    for (sid, slabel), sblocks in by_sess.items():
        by_win: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for b in sblocks:
            by_win.setdefault((b["window_id"], b["window_label"]), []).append(b)
        for (wid, wlabel), wblocks in by_win.items():
            widx += 1
            related_prs: set[str] = set()
            matched_brot: list[dict[str, Any]] = []
            for b in wblocks:
                related_prs.update(b["mined_prs"])
                gi = git_by_path.get(b["cwd"])
                if gi and gi.get("is_git"):
                    slug = gi.get("github_slug", "")
                    br = gi.get("branch", "")
                    if slug and br:
                        for pr in prs_by_repo.get(slug, []):
                            if pr.get("headRefName") == br:
                                related_prs.add(f"{slug}#{pr['number']}")
                    for bo in brot_objects:
                        lk = bo["locator_key"]
                        if (b["cwd"] and f"worktree:{b['cwd']}" in lk) or (br and br not in ("main", "master") and lk.endswith(f"#refs/heads/{br}")):
                            if bo not in matched_brot:
                                matched_brot.append(bo)

            win_obj: dict[str, Any] = {
                "index": widx,
                "session_id": sid,
                "session_label": slabel,
                "window_id": wid,
                "window_label": wlabel,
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

    collisions = compute_collisions_and_churn(windows, git_by_path, prs_by_repo)

    facts: dict[str, Any] = {
        "schema_version": 1,
        "collected_at": collected_at,
        "self_block_id": self_block_id,
        "probes": probes,
        "summary": {
            "session_count": len(raw_sessions),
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
    return facts
