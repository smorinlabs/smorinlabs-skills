"""Multi-agent terminal prompt parser, fingerprinting, and hybrid approval policy (O1, O2)."""
from __future__ import annotations

import hashlib
import re
from typing import Any

from .rex_io import redact, strip_ansi

RULE_RE = re.compile(r"^[\s─━═\-_│╭╮╰╯┌┐└┘]+$")
SPINNER_RE = re.compile(r"[⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏]")
MENU_OPTION_RE = re.compile(r"^\s*([>❯●•])?\s*(\d+)\.\s+(.+?)\s*$")
YES_NO_RE = re.compile(r"\[(?:y/N|Y/n|y/n)\]", re.I)

# Narrow internal bookkeeping tools safe for conversation-scoped Option 2 in hybrid mode.
NARROW_BOOKKEEPING_TOOLS = {
    "tool:update_steps",
    "tool:manage_task",
    "tool:schedule",
    "update_steps",
    "manage_task",
    "schedule",
}

# Hard-held destructive or security-sensitive patterns (O2 — never auto-approved).
DESTRUCTIVE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("recursive force delete", re.compile(r"\brm\s+-[a-zA-Z]*[rf][a-zA-Z]*\b|\brm\s+--recursive\b", re.I)),
    ("git reset --hard", re.compile(r"\bgit\b[^\n]*\breset\s+--hard\b", re.I)),
    ("git force push", re.compile(r"\bgit\b[^\n]*\bpush\b[^\n]*(?:--force(?:-with-lease)?|\s-f\b)", re.I)),
    ("git clean -f", re.compile(r"\bgit\b[^\n]*\bclean\s+-[a-zA-Z]*f", re.I)),
    ("git discard checkout", re.compile(r"\bgit\b[^\n]*(?:checkout\s+--\s+\.|restore\s+--\s+\.)", re.I)),
    ("sudo/privileged command", re.compile(r"(?:^|[;&|]\s*)sudo\b", re.I)),
    ("pipe-to-shell", re.compile(r"\b(?:curl|wget)\b[^\n]*\|\s*(?:sh|bash|zsh)\b", re.I)),
    ("destructive SQL/DB drop", re.compile(r"\b(?:drop\s+(?:table|database|schema)|truncate\s+table)\b", re.I)),
    ("secret/credential mutation", re.compile(r"\b(?:gh\s+secret\s+set|op\s+item\s+(?:edit|delete)|aws\s+secretsmanager)\b", re.I)),
    ("kill/terminate Rex or system", re.compile(r"\b(?:rex\s+session\s+kill|killall|pkill\s+-9)\b", re.I)),
    ("hook/plugin/MCP trust", re.compile(r"\b(?:enable|trust|install)\s+(?:mcp|hook|plugin)\b|mcp\s+server\s+trust", re.I)),
    ("git worktree remove --force", re.compile(r"\bgit\b[^\n]*\bworktree\s+remove\b[^\n]*(?:--force|\s-f\b)", re.I)),
    ("git branch force delete (-D)", re.compile(r"\bgit\b[^\n]*\bbranch\s+-D\b")),
]

# PR / merge / post-merge cleanup patterns (O2 — held by default, allowed with --allow-merge).
PR_MERGE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("gh pr merge", re.compile(r"\bgh\s+pr\s+merge\b", re.I)),
    ("gh pr create", re.compile(r"\bgh\s+pr\s+create\b", re.I)),
    ("git worktree remove", re.compile(r"\bgit\b[^\n]*\bworktree\s+remove\b", re.I)),
    ("git branch delete (-d)", re.compile(r"\bgit\b[^\n]*\bbranch\s+-d\b")),
    ("remote branch delete", re.compile(r"\bgit\b[^\n]*\bpush\b[^\n]*--delete\b", re.I)),
]

AUTH_ERROR_RE = re.compile(
    r"(?:not logged in|authentication (?:failed|required|expired)|invalid api key|"
    r"missing api key|rate limit exceeded|quota exceeded|unauthorized\s*\(401\)|"
    r"command not found:\s*(?:claude|codex|muse|agy|borg1))",
    re.I,
)

PERSIST_SETTINGS_RE = re.compile(
    r"(?:persist\s+to\s+settings\.json|always\s+allow\s+globally|"
    r"save\s+to\s+settings|permanently\s+allow|don'?t\s+ask\s+again\s+globally)",
    re.I,
)

DENY_OPTION_RE = re.compile(
    r"^(?:no\b|deny\b|reject\b|cancel\b|skip\b|abort\b|decline\b)",
    re.I,
)

CONVERSATION_SCOPED_RE = re.compile(
    r"(?:in\s+this\s+conversation|for\s+this\s+session|during\s+this\s+session|"
    r"don'?t\s+ask\s+again\s+(?:for|in)\s+this\s+(?:session|conversation)|"
    r"allow\s+for\s+this\s+(?:session|conversation))",
    re.I,
)

ALLOW_OPTION_RE = re.compile(
    r"^(?:yes\b|allow\b|approve\b|grant\b|proceed\b|trust\b|continue\b|confirm\b)",
    re.I,
)

RECOMMENDED_RE = re.compile(r"\(recommended\)|\[recommended\]|recommended\b", re.I)


def clean_tail_lines(capture_text: str, limit: int = 40) -> list[str]:
    raw = strip_ansi(capture_text).splitlines()
    non_empty = [ln.rstrip() for ln in raw if ln.strip() and not RULE_RE.match(ln)]
    return non_empty[-limit:]


def parse_menu_options(lines: list[str]) -> list[dict[str, Any]]:
    """Extract numbered menu options from the active tail block."""
    # Scan backwards from the bottom to capture ONLY the latest contiguous menu,
    # avoiding stale numbered lists earlier in scrollback.
    found_rev: list[dict[str, Any]] = []
    in_menu = False
    gap = 0
    for line in reversed(lines[-28:]):
        m = MENU_OPTION_RE.match(line)
        if m:
            in_menu = True
            gap = 0
            cursor, num_s, text = m.group(1), m.group(2), m.group(3).strip()
            found_rev.append(
                {
                    "number": int(num_s),
                    "text": redact(text),
                    "selected": cursor is not None,
                    "is_persist_settings": bool(PERSIST_SETTINGS_RE.search(text)),
                    "is_deny": bool(DENY_OPTION_RE.search(text)),
                    "is_conversation_scoped": bool(CONVERSATION_SCOPED_RE.search(text)),
                    "is_allow": bool(ALLOW_OPTION_RE.search(text)),
                    "is_recommended": bool(RECOMMENDED_RE.search(text)),
                }
            )
        elif in_menu:
            gap += 1
            if gap > 2:
                break
    options = list(reversed(found_rev))
    # Require ascending option numbers starting at 1 so ordinary prose numbering doesn't fool us.
    if len(options) >= 2 and options[0]["number"] == 1:
        # Ensure strictly increasing sequence from 1.
        valid: list[dict[str, Any]] = []
        expected = 1
        for opt in options:
            if opt["number"] == expected:
                valid.append(opt)
                expected += 1
            else:
                break
        if len(valid) >= 2:
            return valid
    return []


def _extract_requested_subject(lines: list[str], kind: str) -> str:
    """Extract the exact requested command, tool, or question shown above the menu."""
    tail = lines[-30:]
    # 1. Antigravity / generic "Requesting permission for:" block
    for i in range(len(tail) - 1, -1, -1):
        ln = tail[i]
        if "Requesting permission for:" in ln:
            after = ln.split("Requesting permission for:", 1)[1].strip()
            collected: list[str] = [after] if after else []
            for nxt in tail[i + 1 :]:
                if any(
                    stop in nxt
                    for stop in (
                        "Run this command?",
                        "Grant requested permission?",
                        "Allow this",
                        "Do you want to",
                    )
                ) or MENU_OPTION_RE.match(nxt):
                    break
                collected.append(nxt.strip())
            subj = " ".join(p for p in collected if p).strip()
            if subj:
                return redact(subj[:400])

    # 2. Tool name inside Option 2 text (e.g. "grant permission for 'tool:update_steps'")
    for ln in reversed(tail):
        m_tool = re.search(r"for\s+'([^']+)'\s+in\s+this\s+conversation", ln)
        if m_tool:
            return redact(m_tool.group(1).strip())

    # 3. Claude / Codex / generic prompt line immediately above option 1
    for i, ln in enumerate(tail):
        m = MENU_OPTION_RE.match(ln)
        if m and m.group(2) == "1":
            ctx = [x.strip() for x in tail[max(0, i - 5) : i] if x.strip()]
            if ctx:
                return redact(" | ".join(ctx)[-400:])
            break

    return redact(" | ".join(tail[-4:])[:300])


def compute_prompt_fingerprint(kind: str, subject: str, options: list[dict[str, Any]]) -> str:
    """Stable SHA-256 fingerprint for O1 pre-send drift detection."""
    parts = [kind, subject] + [f"{o['number']}:{o['text']}" for o in options]
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:20]


def classify_capture(
    capture_text: str,
    *,
    program_state: str = "",
    tool_name: str = "",
    has_active_child: bool = False,
) -> dict[str, Any]:
    """Classify a single Rex block capture into structured prompt/activity state."""
    lines = clean_tail_lines(capture_text, limit=40)
    if not lines:
        return {
            "state": "idle_candidate" if tool_name != "shell" else "exited",
            "prompt_kind": None,
            "subject": "",
            "options": [],
            "fingerprint": "",
            "tail_excerpt": "",
        }

    tail22 = "\n".join(lines[-22:])
    bottom6 = "\n".join(lines[-6:])
    options = parse_menu_options(lines)
    pstate = (program_state or "").lower()

    # Check whether an interactive TUI status bar explicitly says idle/shortcuts at very bottom
    # without an active prompt menu below it.
    has_shortcuts_bottom = "? for shortcuts" in bottom6
    has_needs_you = "needs you" in bottom6 or pstate == "blocked"
    has_running_chrome = (
        "esc to cancel" in bottom6
        or "Press up to edit queued messages" in bottom6
        or bool(SPINNER_RE.search("\n".join(lines[-8:])))
        or pstate == "working"
    )

    # 1. Auth / fatal CLI error (always held, never auto-approved)
    if AUTH_ERROR_RE.search("\n".join(lines[-10:])) and not has_running_chrome:
        subj = redact(" | ".join(lines[-4:])[:300])
        return {
            "state": "blocked_auth_or_error",
            "prompt_kind": "auth_or_error",
            "subject": subj,
            "options": options,
            "fingerprint": compute_prompt_fingerprint("auth_or_error", subj, options),
            "tail_excerpt": redact("\n".join(lines[-12:])),
        }

    # 2. Active permission / trust / confirmation menus (must be near bottom, not stale above idle)
    # A menu is active if we have parsed options and either we don't have idle "? for shortcuts"
    # sitting below them or Rex reports blocked/needs_you.
    menu_is_active = bool(options) and (not has_shortcuts_bottom or has_needs_you)
    # Also guard: option 1 must appear in the last 14 lines so an old numbered list in scrollback
    # is never mistaken for an active modal.
    if menu_is_active:
        last14 = "\n".join(lines[-14:])
        if not re.search(r"^\s*[>❯●•]?\s*1\.\s+", last14, re.M):
            menu_is_active = False

    if menu_is_active:
        # Distinguish command permission, tool permission, trust dialog, and question menus.
        if "Run this command?" in tail22 or re.search(
            r"(?:Would you like to run|Execute this command|Bash command|Shell command)", tail22, re.I
        ):
            kind = "permission_cmd"
            state = "blocked_permission_cmd"
        elif "Grant requested permission?" in tail22 or re.search(
            r"(?:Grant permission|Allow tool|Use tool|Requesting permission for:\s*tool:)", tail22, re.I
        ):
            kind = "permission_tool"
            state = "blocked_permission_tool"
        elif re.search(
            r"(?:trust this (?:folder|workspace|directory|project)|Do you trust the files in this folder|"
            r"Yes,?\s+I trust this folder|workspace trust)",
            tail22,
            re.I,
        ):
            kind = "trust"
            state = "blocked_trust"
        elif re.search(
            r"(?:Do you want to (?:proceed|allow|run|edit|write|create)|Allow once|Approve this|Confirm\?)",
            tail22,
            re.I,
        ) and any(o["is_allow"] for o in options):
            kind = "permission_cmd"
            state = "blocked_permission_cmd"
        elif any(o["is_recommended"] for o in options):
            kind = "question_default"
            state = "blocked_question_default"
        else:
            kind = "question_open"
            state = "blocked_question_open"

        subj = _extract_requested_subject(lines, kind)
        return {
            "state": state,
            "prompt_kind": kind,
            "subject": subj,
            "options": options,
            "fingerprint": compute_prompt_fingerprint(kind, subj, options),
            "tail_excerpt": redact("\n".join(lines[-16:])),
        }

    # 3. Simple [y/N] or "Press enter to confirm" confirmation prompt without numbered list
    if not has_shortcuts_bottom and not has_running_chrome and (
        YES_NO_RE.search(bottom6) or re.search(r"Press enter to confirm", bottom6, re.I)
    ):
        subj = redact(" | ".join(lines[-4:])[:300])
        return {
            "state": "blocked_question_open",
            "prompt_kind": "yes_no",
            "subject": subj,
            "options": [],
            "fingerprint": compute_prompt_fingerprint("yes_no", subj, []),
            "tail_excerpt": redact("\n".join(lines[-10:])),
        }

    # 4. Blocked without recognized menu (e.g. open-ended agent question with "needs you")
    if has_needs_you and not has_running_chrome:
        subj = redact(" | ".join(lines[-5:])[:300])
        return {
            "state": "blocked_question_open",
            "prompt_kind": "needs_you",
            "subject": subj,
            "options": [],
            "fingerprint": compute_prompt_fingerprint("needs_you", subj, []),
            "tail_excerpt": redact("\n".join(lines[-12:])),
        }

    # 5. Active running state
    if has_running_chrome or has_active_child:
        return {
            "state": "running",
            "prompt_kind": None,
            "subject": "",
            "options": [],
            "fingerprint": "",
            "tail_excerpt": redact("\n".join(lines[-6:])),
        }

    # 6. Plain shell prompt after exit
    if tool_name == "shell":
        return {
            "state": "exited",
            "prompt_kind": None,
            "subject": "",
            "options": [],
            "fingerprint": "",
            "tail_excerpt": redact("\n".join(lines[-6:])),
        }

    # 7. Idle candidate — MUST be verified by O3 done-gate before declaring WORK_COMPLETE
    return {
        "state": "idle_candidate",
        "prompt_kind": None,
        "subject": "",
        "options": [],
        "fingerprint": "",
        "tail_excerpt": redact("\n".join(lines[-8:])),
    }


def _match_patterns(text: str, patterns: list[tuple[str, re.Pattern[str]]]) -> list[str]:
    return [label for label, pat in patterns if pat.search(text)]


def is_narrow_bookkeeping_tool(subject: str, options: list[dict[str, Any]]) -> bool:
    """True only when a tool permission prompt targets a narrow non-shell bookkeeping tool."""
    combined = " ".join([subject] + [o["text"] for o in options]).lower()
    for tok in NARROW_BOOKKEEPING_TOOLS:
        if tok in combined:
            # Make sure no shell-command wording slipped in.
            if "commands that start with" in combined:
                return False
            return True
    return False


def evaluate_approval_policy(
    classified: dict[str, Any],
    *,
    option_mode: str = "hybrid",
    allow_merge: bool = False,
    monitor_only: bool = False,
    pr_merge_readiness: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate O2 approval policy deterministically and pick exact safe option or HOLD.

    Returns:
      {
        "decision": "APPROVE" | "HOLD" | "NONE",
        "target_option": int | None,
        "target_option_text": str,
        "reason": str,
        "risk_flags": list[str],
      }
    """
    state = classified.get("state") or ""
    kind = classified.get("prompt_kind")
    subject = classified.get("subject") or ""
    options: list[dict[str, Any]] = list(classified.get("options") or [])

    if not state.startswith("blocked_"):
        return {
            "decision": "NONE",
            "target_option": None,
            "target_option_text": "",
            "reason": f"Not blocked (state={state})",
            "risk_flags": [],
        }

    if monitor_only:
        return {
            "decision": "HOLD",
            "target_option": None,
            "target_option_text": "",
            "reason": "Monitor-only mode enabled — surfacing blocker without sending input",
            "risk_flags": ["monitor_only"],
        }

    if state in ("blocked_auth_or_error", "blocked_question_open"):
        return {
            "decision": "HOLD",
            "target_option": None,
            "target_option_text": "",
            "reason": f"Held for human ({state}): requires user judgment or manual intervention",
            "risk_flags": [state],
        }

    # Check destructive patterns across subject AND option texts.
    full_text = subject + "\n" + "\n".join(o["text"] for o in options)
    destructive_hits = _match_patterns(full_text, DESTRUCTIVE_PATTERNS)
    if destructive_hits:
        return {
            "decision": "HOLD",
            "target_option": None,
            "target_option_text": "",
            "reason": f"Held destructive/sensitive action ({', '.join(destructive_hits)})",
            "risk_flags": destructive_hits,
        }

    # Check PR / merge / cleanup patterns (opt-in via --allow-merge, plus live G2 readiness for merge).
    merge_hits = _match_patterns(subject, PR_MERGE_PATTERNS)
    if merge_hits:
        if not allow_merge:
            return {
                "decision": "HOLD",
                "target_option": None,
                "target_option_text": "",
                "reason": f"Held PR/merge/cleanup action ({', '.join(merge_hits)}) — pass --allow-merge to authorize",
                "risk_flags": merge_hits,
            }
        if "gh pr merge" in merge_hits:
            if not pr_merge_readiness or not pr_merge_readiness.get("ready"):
                reasons = (pr_merge_readiness or {}).get("reasons") or [
                    "live GitHub PR merge readiness not verified"
                ]
                return {
                    "decision": "HOLD",
                    "target_option": None,
                    "target_option_text": "",
                    "reason": f"Held gh pr merge despite --allow-merge: {'; '.join(reasons)}",
                    "risk_flags": merge_hits + ["pr_not_ready"],
                }

    if not options:
        return {
            "decision": "HOLD",
            "target_option": None,
            "target_option_text": "",
            "reason": "No verifiable numbered menu options rendered",
            "risk_flags": ["no_menu_options"],
        }

    # Routine obvious default on a question menu with explicit (Recommended) option
    if state == "blocked_question_default":
        rec_opts = [
            o for o in options
            if o["is_recommended"] and not o["is_persist_settings"] and not o["is_deny"]
        ]
        if len(rec_opts) == 1:
            chosen = rec_opts[0]
            return {
                "decision": "APPROVE",
                "target_option": chosen["number"],
                "target_option_text": chosen["text"],
                "reason": "Routine obvious default: single safe (Recommended) option",
                "risk_flags": [],
            }
        return {
            "decision": "HOLD",
            "target_option": None,
            "target_option_text": "",
            "reason": "Ambiguous question options (no single safe Recommended choice)",
            "risk_flags": ["ambiguous_recommended"],
        }

    # Trust dialog (workspace/folder trust only; hook/MCP/plugin trust already caught above)
    if state == "blocked_trust":
        safe_trust = [
            o for o in options
            if o["is_allow"] and not o["is_persist_settings"] and not o["is_deny"]
        ]
        if safe_trust:
            chosen = safe_trust[0]
            return {
                "decision": "APPROVE",
                "target_option": chosen["number"],
                "target_option_text": chosen["text"],
                "reason": "Workspace/folder trust prompt blocking kickoff",
                "risk_flags": [],
            }
        return {
            "decision": "HOLD",
            "target_option": None,
            "target_option_text": "",
            "reason": "No safe trust option found",
            "risk_flags": ["unsafe_trust_options"],
        }

    # Permission prompt (command or tool): apply Hybrid / Option 1 / Option 2 selection rules!
    opt1 = next((o for o in options if o["number"] == 1), None)
    opt2 = next((o for o in options if o["number"] == 2), None)

    want_opt2 = False
    if option_mode == "option2":
        want_opt2 = True
    elif option_mode == "hybrid":
        # Hybrid: Option 2 ONLY for narrow non-shell bookkeeping tools; Option 1 for all shell commands.
        want_opt2 = (
            kind == "permission_tool" and is_narrow_bookkeeping_tool(subject, options)
        )

    if want_opt2 and opt2 is not None:
        if (
            not opt2["is_persist_settings"]
            and not opt2["is_deny"]
            and opt2["is_allow"]
            and opt2["is_conversation_scoped"]
        ):
            reason = (
                "Hybrid policy: Option 2 (conversation-scoped) for narrow bookkeeping tool"
                if option_mode == "hybrid"
                else "Option 2 policy: conversation-scoped approval (never settings.json)"
            )
            return {
                "decision": "APPROVE",
                "target_option": 2,
                "target_option_text": opt2["text"],
                "reason": reason,
                "risk_flags": [],
            }

    # Safe fallback / default: Option 1 (one-time)
    if opt1 is not None and not opt1["is_persist_settings"] and not opt1["is_deny"] and opt1["is_allow"]:
        reason = (
            "Hybrid policy: Option 1 (one-time) for shell/general permission"
            if option_mode == "hybrid"
            else "Option 1 policy: one-time approval"
        )
        return {
            "decision": "APPROVE",
            "target_option": 1,
            "target_option_text": opt1["text"],
            "reason": reason,
            "risk_flags": [],
        }

    return {
        "decision": "HOLD",
        "target_option": None,
        "target_option_text": "",
        "reason": "Option 1/2 failed safety text verification (missing allow wording or persists settings)",
        "risk_flags": ["unsafe_option_text"],
    }
