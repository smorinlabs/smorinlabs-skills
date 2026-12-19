"""Safe Rex CLI wrapper, caller identity verification, CWD hazard check, and redaction."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
TOKEN_REDACT_RE = re.compile(
    r"(?:gh[opsu]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
    r"sk-[A-Za-z0-9_-]{20,}|Bearer\s+[A-Za-z0-9._-]{20,}|"
    r"(?i:api[_-]?key|token|secret|password)\s*[=:]\s*\S{8,})"
)
SHELL_NAMES = {"zsh", "-zsh", "bash", "-bash", "fish", "-fish", "sh", "-sh", "tcsh", "-tcsh"}
AGENT_TOOLS = {"agy", "claude", "codex", "muse", "opencode", "borg1"}
PERSISTENT_HELPER_RE = re.compile(
    r"(?:\bmcp\b|mcp[-_]server|node_repl|codex-(?:darwin|linux)|language[-_]server|\blsp\b)",
    re.I,
)


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def redact(text: str) -> str:
    return TOKEN_REDACT_RE.sub("[REDACTED]", text)


def safe_anchor_dir() -> str:
    """Return a stable directory immune to watched worktree deletions (O4)."""
    home = str(Path.home())
    if os.path.isdir(home):
        return home
    return "/tmp"


GIT_ENV_ISOLATE_KEYS = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_COMMON_DIR",
    "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
)


def run_cmd(
    argv: list[str],
    *,
    cwd: str | None = None,
    timeout: int = 20,
) -> tuple[int, str, str]:
    """Run a command from a safe anchor directory unless an explicit existing cwd is passed."""
    effective_cwd = cwd if (cwd and os.path.isdir(cwd)) else safe_anchor_dir()
    env = None
    # Isolate git -C calls from inherited GIT_DIR/GIT_WORK_TREE overrides (CR34)
    if argv and Path(argv[0]).name == "git" and "-C" in argv[1:3]:
        env = {k: v for k, v in os.environ.items() if k not in GIT_ENV_ISOLATE_KEYS}
    try:
        proc = subprocess.run(
            argv,
            cwd=effective_cwd,
            env=env,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, "", str(exc)


def rex_bin() -> str | None:
    return shutil.which("rex")


def rex_cmd(*args: str, timeout: int = 15) -> tuple[int, str, str]:
    exe = rex_bin()
    if not exe:
        return 127, "", "rex CLI not found on PATH"
    return run_cmd([exe, "--autostart=false", *args], timeout=timeout)


def rex_json(*args: str, timeout: int = 15) -> tuple[bool, Any, str]:
    rc, out, err = rex_cmd(*args, timeout=timeout)
    if rc != 0:
        return False, None, redact((err or out or f"rex exited {rc}").strip()[:300])
    if not out.strip():
        return True, {}, ""
    try:
        return True, json.loads(out), ""
    except ValueError as exc:
        return False, None, f"invalid JSON from rex {' '.join(args[:3])}: {exc}"


def resolve_caller_identity() -> dict[str, Any]:
    """Resolve caller's own Rex session and block IDs (O4 self-isolation)."""
    env_sid = os.environ.get("REX_SESSION") or ""
    env_bid = os.environ.get("REX_BLOCK") or ""
    ok, who, err = rex_json("whoami", "--json", timeout=10)
    who_sid = ""
    who_bid = ""
    if ok and isinstance(who, dict):
        who_sid = str(who.get("session_id") or "")
        who_bid = str(who.get("block_id") or "")
    # Trust whoami when present, while preserving env IDs as secondary blocklist entries.
    self_session = who_sid or env_sid
    self_block = who_bid or env_bid
    excluded_blocks = {b for b in (who_bid, env_bid) if b}
    return {
        "session_id": self_session,
        "block_id": self_block,
        "excluded_blocks": sorted(excluded_blocks),
        "whoami_ok": ok,
        "whoami_error": "" if ok else err,
    }


def list_sessions() -> tuple[bool, list[dict[str, Any]], str]:
    ok, data, err = rex_json("ls", "--json", timeout=15)
    if not ok:
        return False, [], err
    if isinstance(data, list):
        return True, data, ""
    if isinstance(data, dict):
        return True, list(data.get("sessions") or []), ""
    return False, [], "unexpected rex ls payload"


def inspect_session(session_id: str) -> tuple[bool, dict[str, Any], str]:
    ok, data, err = rex_json("session", "inspect", session_id, "--json", timeout=15)
    if not ok or not isinstance(data, dict):
        return False, {}, err or "unexpected session inspect payload"
    return True, data, ""


def list_blocks(session_id: str) -> tuple[bool, list[dict[str, Any]], str]:
    ok, data, err = rex_json("block", "ls", "-s", session_id, "--json", timeout=15)
    if not ok:
        return False, [], err
    if isinstance(data, list):
        return True, data, ""
    if isinstance(data, dict):
        return True, list(data.get("blocks") or []), ""
    return False, [], "unexpected block ls payload"


def block_call(session_id: str, block_id: str, method: str, timeout: int = 10) -> tuple[bool, Any, str]:
    return rex_json("block", "call", "-s", session_id, "-b", block_id, method, timeout=timeout)


def capture_block(session_id: str, block_id: str, timeout: int = 15) -> tuple[bool, str, str]:
    rc, out, err = rex_cmd(
        "capture", "-s", session_id, "-b", block_id, "--trim", "--unwrap", timeout=timeout
    )
    if rc != 0:
        return False, "", redact((err or out or f"rex capture exited {rc}").strip()[:300])
    return True, strip_ansi(out), ""


def send_key(session_id: str, block_id: str, key: str, timeout: int = 10) -> tuple[bool, str]:
    rc, out, err = rex_cmd("send-key", "-s", session_id, "-b", block_id, key, timeout=timeout)
    if rc != 0:
        return False, redact((err or out or f"rex send-key exited {rc}").strip()[:300])
    return True, ""


def detect_tool_name(proc: dict[str, Any]) -> str:
    """Identify agent/tool strictly from executable basenames and argv0, never parent directories (CR21)."""
    basenames: list[str] = []
    for k in ("argv0", "name", "path"):
        val = str(proc.get(k) or "").strip()
        if not val:
            continue
        first_tok = val.split()[0]
        base = Path(first_tok.lstrip("-")).name.lower()
        if base:
            basenames.append(base)
    script_val = str(proc.get("script") or "").strip()
    if script_val:
        script_base = Path(script_val.split()[0]).name.lower()
        if script_base:
            basenames.append(script_base)

    for base in basenames:
        if base == "agy" or base.startswith("agy-bin") or base.startswith("antigravity"):
            return "agy"
        for tool in ("claude", "codex", "muse", "opencode", "herdr", "tmux", "borg1"):
            if base == tool or base.startswith(f"{tool}-") or base.startswith(f"{tool}_"):
                return tool
    for base in basenames:
        if base in SHELL_NAMES or f"-{base}" in SHELL_NAMES:
            return "shell"
    return basenames[0] if basenames else "unknown"


def parse_process_rpc(proc: Any) -> dict[str, Any]:
    """Normalize Rex `block call ... process` RPC payload into flat identity fields."""
    if not isinstance(proc, dict):
        return {"cwd": "", "fg_pid": None, "ch_pid": None, "tool": "unknown", "last_exit": None}
    fg = proc.get("foreground") if isinstance(proc.get("foreground"), dict) else {}
    ch = proc.get("child") if isinstance(proc.get("child"), dict) else {}
    ancestors = proc.get("ancestors") if isinstance(proc.get("ancestors"), list) else []

    cwd = str(fg.get("cwd") or proc.get("cwd") or "")
    if not cwd:
        for anc in ancestors:
            if isinstance(anc, dict) and anc.get("cwd"):
                cwd = str(anc["cwd"])
                break

    fg_pid = fg.get("pid") if fg else proc.get("fg_pid")
    ch_pid = ch.get("pid") if ch else proc.get("ch_pid")
    tool = detect_tool_name(fg) if fg else detect_tool_name(proc)
    return {
        "cwd": cwd,
        "fg_pid": int(fg_pid) if isinstance(fg_pid, int) else None,
        "ch_pid": int(ch_pid) if isinstance(ch_pid, int) else None,
        "tool": tool,
        "last_exit": proc.get("last_exit"),
    }


def collect_ps_children() -> tuple[bool, dict[int, list[dict[str, Any]]]]:
    """Build parent->children process map once per scan via ps (T10)."""
    rc, out, _ = run_cmd(["ps", "-axo", "pid=,ppid=,stat=,command="], timeout=10)
    if rc != 0:
        return False, {}
    by_ppid: dict[int, list[dict[str, Any]]] = {}
    for line in out.splitlines():
        m = re.match(r"^\s*(\d+)\s+(\d+)\s+(\S+)\s+(.*)$", line)
        if not m:
            continue
        pid, ppid, stat, cmd = int(m.group(1)), int(m.group(2)), m.group(3), redact(m.group(4))
        by_ppid.setdefault(ppid, []).append({"pid": pid, "ppid": ppid, "stat": stat, "cmd": cmd})
    return True, by_ppid


def detect_active_work_process(
    pinfo: dict[str, Any],
    ps_children: dict[int, list[dict[str, Any]]] | None,
    *,
    process_probe_ok: bool = True,
    ps_ok: bool = True,
) -> dict[str, Any]:
    """Derive live command activity from Rex process RPC + OS process tree (T10)."""
    if not process_probe_ok:
        return {"probe_ok": False, "active": False, "reason": "Rex process RPC failed"}

    tool = str(pinfo.get("tool") or "unknown")
    fg_pid = pinfo.get("fg_pid")

    # Non-agent, non-shell foreground process (e.g., quiet pytest/cargo/just/sleep command directly in pane)
    if fg_pid and tool not in AGENT_TOOLS and tool not in ("shell", "unknown"):
        return {"probe_ok": True, "active": True, "reason": f"Foreground command running ({tool}, PID {fg_pid})"}

    if not fg_pid:
        return {"probe_ok": True, "active": False, "reason": ""}

    if not ps_ok or ps_children is None:
        return {"probe_ok": False, "active": False, "reason": "OS process table (ps) probe failed"}

    # Walk descendants of fg_pid; ignore zombies and persistent MCP/LSP/agent helpers.
    seen: set[int] = set()
    stack = list(ps_children.get(fg_pid, []))
    while stack:
        child = stack.pop()
        cpid = child["pid"]
        if cpid in seen:
            continue
        seen.add(cpid)
        stat = str(child.get("stat") or "")
        cmd = str(child.get("cmd") or "")
        if "Z" in stat:
            continue
        if not PERSISTENT_HELPER_RE.search(cmd):
            return {
                "probe_ok": True,
                "active": True,
                "reason": f"Active child command running (PID {cpid}: {cmd[:80]})",
            }
        # Even under a helper, skip walking its internal children.
    return {"probe_ok": True, "active": False, "reason": ""}


def check_observer_cwd_hazard(watched_cwds: list[str], observer_cwd: str | None = None) -> dict[str, Any]:
    """Detect whether the observer's own CWD lives inside a watched git worktree (O4)."""
    try:
        obs_raw = observer_cwd or os.getcwd()
    except OSError as exc:
        return {
            "hazard": True,
            "reason": f"Observer CWD no longer exists on disk ({exc})",
            "observer_cwd": observer_cwd or "",
            "matching_worktree": None,
        }
    if not os.path.isdir(obs_raw):
        return {
            "hazard": True,
            "reason": f"Observer CWD does not exist on disk: {obs_raw}",
            "observer_cwd": obs_raw,
            "matching_worktree": None,
        }
    obs_real = os.path.realpath(obs_raw)
    # Check if observer CWD is inside a linked git worktree that overlaps a watched CWD.
    rc, out, _ = run_cmd(
        ["git", "-C", obs_real, "rev-parse", "--show-toplevel", "--git-dir", "--git-common-dir"],
        cwd=obs_real,
        timeout=5,
    )
    if rc != 0:
        return {"hazard": False, "observer_cwd": obs_real, "matching_worktree": None}
    lines = out.strip().splitlines()
    if len(lines) < 3:
        return {"hazard": False, "observer_cwd": obs_real, "matching_worktree": None}
    obs_top = os.path.realpath(lines[0])
    obs_git = os.path.realpath(os.path.join(obs_real, lines[1]))
    obs_common = os.path.realpath(os.path.join(obs_real, lines[2]))
    if obs_git == obs_common:
        return {"hazard": False, "observer_cwd": obs_real, "matching_worktree": None}

    for wc in watched_cwds:
        if not wc or not os.path.isdir(wc):
            continue
        wc_real = os.path.realpath(wc)
        if wc_real == obs_top or wc_real.startswith(obs_top + os.sep) or obs_real.startswith(wc_real + os.sep):
            return {
                "hazard": True,
                "reason": (
                    f"Observer CWD ({obs_real}) is inside watched linked worktree ({obs_top}); "
                    "if that window cleans up its worktree, shell commands in this directory will fail. "
                    "Helper commands automatically anchor to a safe directory, and you should prefer "
                    "running observers outside watched worktrees."
                ),
                "observer_cwd": obs_real,
                "matching_worktree": obs_top,
            }
    return {"hazard": False, "observer_cwd": obs_real, "matching_worktree": None}
