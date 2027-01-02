"""Multi-agent terminal prompt parser, fingerprinting, and hybrid approval policy (O1, O2)."""
from __future__ import annotations

import hashlib
import itertools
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
    r"(?:persist\s+to\s+settings\.\s*json|always\s+allow\s+globally|"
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

RECOMMENDED_RE = re.compile(r"\(recommended\)|\[recommended\]", re.I)

# UI chrome lines below a modal or idle prompt that never belong to wrapped option text.
MENU_FOOTER_RE = re.compile(
    r"(?:^\s*↑/↓\s*Navigate|^\s*(?:·\s*)?tab\s+Amend|^\s*(?:·\s*)?ctrl\+g\s+edit|"
    r"^\s*(?:·\s*)?edit/expand\s+comman|^\s*esc\s+to\s+cancel\b|"
    r"^\s*\?\s+for\s+shortcuts|^\s*Press\s+up\s+to\s+edit\s+queued|"
    r"⚑\s*\d+\s+needs\s+you\b|needs\s+you\s*·\s*alt\+\[|alt\+\[\s*agents|"
    r"^\s*Enter\s+to\s+(?:select|confirm)|^\s*Space\s+to\s+toggle|"
    r"^\s*[>❯]?\s*Auto\s+mode:|^\s*[>❯]\s*$)",
    re.I,
)

# Transcript action bullets emitted between completed turns/prompts.
ACTIVITY_BULLET_RE = re.compile(
    r"^\s*[○●]\s+(?:Thought|Ran|Read|Edited|Explored|Checked|Wrote)\b",
    re.I,
)

# Standalone prompt cue lines immediately above a permission menu.
PROMPT_CUE_STOP_RE = re.compile(
    r"^\s*(?:Run\s+this\s+command\?|Grant\s+requested\s+permission\?|"
    r"Allow\s+this\b|Do\s+you\s+want\s+to\b)",
    re.I,
)

# Prompt cues / transcript action headers that sit above Option 1 (never wrapped option text).
MENU_HEADER_RE = re.compile(
    r"^\s*(?:Requesting\s+permission\s+for:|Run\s+this\s+command\?|Grant\s+requested\s+permission\?|"
    r"Do\s+you\s+want\s+to\s+(?:proceed|allow|run|edit|write|create)|"
    r"Would\s+you\s+like\s+to\s+run|Do\s+you\s+trust\s+the\s+files|"
    r"[○●]\s+(?:Thought|Ran|Read|Edited|Explored|Checked|Wrote)\b)",
    re.I,
)

MENU_SCAN_TAIL = 48
MAX_OPTION_WRAP_LINES = 8
MAX_LAST_OPTION_WRAP_LINES = 6
MAX_MERGE_TARGET_WRAPS = 10  # every rejoin is tried, so this caps the work at 2**10 parses

# Stands for one hard line wrap. The capture drops trailing spaces, so a wrap may have split a
# word ("--ha" / "rd") or replaced a space ("git reset" / "--hard"), and nothing shows which.
WRAP_MARK = "\ue000"

_REGEX_TOKEN_RE = re.compile(r"\\.|\[\^?\]?(?:\\.|[^\]\\])*\]|\(\?:|.", re.S)


def _mark_wraps(parts: list[str]) -> str:
    """Join wrapped fragments with WRAP_MARK so a check can read each wrap either way."""
    frags = (p.replace(WRAP_MARK, "").strip() for p in parts if p)
    return WRAP_MARK.join(f for f in frags if f)


def _wrap_tolerant(pattern: re.Pattern[str]) -> re.Pattern[str]:
    """Rewrite a safety pattern so each WRAP_MARK matches as a space or as nothing.

    One pass over marked text then finds what searching every possible rejoin would find, with
    no limit on the number of wraps. Supports the syntax the safety patterns use: literals,
    escapes, character classes, (?:...) groups, alternation, and simple quantifiers.
    """
    tokens = _REGEX_TOKEN_RE.findall(pattern.pattern)
    out: list[str] = []
    for i, tok in enumerate(tokens):
        quantified = i + 1 < len(tokens) and tokens[i + 1] in ("*", "+", "?")
        if tok == r"\s":
            out.append(f"[\\s{WRAP_MARK}]")
        elif tok == r"\b" or tok in ("(?:", ")", "|", "^", "$", "*", "+", "?") or tok.startswith("[^"):
            out.append(tok)
        elif tok.startswith("[") and quantified:
            out.append(f"{tok[:-1]}{WRAP_MARK}]")
        else:
            out.append(f"(?:{tok}{WRAP_MARK}?)")
    return re.compile("".join(out), pattern.flags)


_WRAP_TOLERANT = {
    pat: _wrap_tolerant(pat)
    for pat in (*(p for _, p in DESTRUCTIVE_PATTERNS + PR_MERGE_PATTERNS), PERSIST_SETTINGS_RE)
}


def _safety_search(pattern: re.Pattern[str], text: str) -> bool:
    return bool((_WRAP_TOLERANT[pattern] if WRAP_MARK in text else pattern).search(text))


def clean_tail_lines(capture_text: str, limit: int = 80) -> list[str]:
    raw = strip_ansi(capture_text).splitlines()
    non_empty = [ln.rstrip() for ln in raw if ln.strip() and not RULE_RE.match(ln)]
    return non_empty[-limit:]


def _build_option(number: int, cursor: str | None, parts: list[str]) -> dict[str, Any]:
    raw_text = " ".join(p.strip() for p in parts if p.strip())
    safety_texts = list(dict.fromkeys([raw_text, _mark_wraps(parts)]))
    return {
        "number": number,
        "text": redact(raw_text),
        "_raw_text": raw_text,
        "_safety_texts": safety_texts,
        "selected": cursor is not None,
        # Fail closed: a mid-word wrap ("Pers" / "ist to settings.json") must still mark persistence.
        "is_persist_settings": any(_safety_search(PERSIST_SETTINGS_RE, t) for t in safety_texts),
        "is_deny": bool(DENY_OPTION_RE.search(raw_text)),
        "is_conversation_scoped": bool(CONVERSATION_SCOPED_RE.search(raw_text)),
        "is_allow": bool(ALLOW_OPTION_RE.search(raw_text)),
        "is_recommended": bool(RECOMMENDED_RE.search(raw_text)),
    }


def _parse_menu_block(lines: list[str]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Extract the bottom-most contiguous numbered menu with wrapped continuation lines joined."""
    if not lines:
        return [], {}
    base = max(0, len(lines) - MENU_SCAN_TAIL)
    window = lines[base:]

    # Phase 1: Find the bottom-most option (>= 2), skipping trailing footer chrome and
    # collecting any wrapped continuation lines belonging to the last option.
    last_idx = -1
    after_last_rev: list[str] = []
    footer_lines = 0
    for idx in range(len(window) - 1, -1, -1):
        line = window[idx]
        m = MENU_OPTION_RE.match(line)
        if m:
            num = int(m.group(2))
            if num >= 2:
                last_idx = idx
                break
            return [], {}
        if MENU_FOOTER_RE.search(line):
            if not after_last_rev:
                footer_lines += 1
                continue
            return [], {}
        if MENU_HEADER_RE.search(line):
            return [], {}
        after_last_rev.append(line.strip())
        if len(after_last_rev) > MAX_LAST_OPTION_WRAP_LINES:
            return [], {}

    if last_idx < 0:
        return [], {}

    # Phase 2: Walk backwards from last_idx to Option 1, joining wrapped continuation lines
    # onto the option immediately above them.
    m_last = MENU_OPTION_RE.match(window[last_idx])
    if m_last is None:
        return [], {}
    cur_num = int(m_last.group(2))
    found_rev: list[tuple[int, str | None, list[str]]] = [
        (cur_num, m_last.group(1), [m_last.group(3).strip(), *reversed(after_last_rev)])
    ]

    cont_rev: list[str] = []
    start_idx_in_window = -1
    for idx in range(last_idx - 1, -1, -1):
        line = window[idx]
        m = MENU_OPTION_RE.match(line)
        if m:
            num = int(m.group(2))
            cursor = m.group(1)
            if num == cur_num - 1:
                parts = [m.group(3).strip(), *reversed(cont_rev)]
                found_rev.append((num, cursor, parts))
                cont_rev = []
                cur_num = num
                if cur_num == 1:
                    start_idx_in_window = idx
                    break
                continue
            if cursor is not None:
                return [], {}
        if MENU_FOOTER_RE.search(line) or MENU_HEADER_RE.search(line):
            return [], {}
        cont_rev.append(line.strip())
        if len(cont_rev) > MAX_OPTION_WRAP_LINES:
            return [], {}

    if cur_num != 1 or start_idx_in_window < 0 or len(found_rev) < 2:
        return [], {}

    options = [_build_option(num, cur, parts) for num, cur, parts in reversed(found_rev)]
    meta = {
        "start_idx": base + start_idx_in_window,
        "end_idx": base + last_idx,
        "footer_lines": footer_lines,
        "trailing_wrap_lines": len(after_last_rev),
    }
    return options, meta


def parse_menu_options(lines: list[str]) -> list[dict[str, Any]]:
    """Extract numbered menu options from the active tail block."""
    options, _ = _parse_menu_block(lines)
    return options


def truncate_display(text: str, limit: int = 300) -> str:
    """Shorten display text for chat receipts without truncating safety checks or fingerprints (T2)."""
    if len(text) <= limit:
        return text
    return text[: max(1, limit - 1)] + "…"


def _extract_requested_subject_raw(
    lines: list[str],
    kind: str,
    *,
    options: list[dict[str, Any]] | None = None,
    menu_start_idx: int | None = None,
) -> str:
    """Extract the complete raw (unredacted) requested command/tool/question for fingerprinting & checks (T2, CR19)."""
    subject, _ = _extract_requested_subject_parts(
        lines, kind, options=options, menu_start_idx=menu_start_idx
    )
    return subject


def _extract_requested_subject_parts(
    lines: list[str],
    kind: str,
    *,
    options: list[dict[str, Any]] | None = None,
    menu_start_idx: int | None = None,
) -> tuple[str, list[str]]:
    """Return (raw subject, wrapped fragments) so safety checks can rejoin mid-word wraps."""
    end = menu_start_idx if (menu_start_idx is not None and 0 <= menu_start_idx <= len(lines)) else len(lines)
    search_start = max(0, end - 50)

    # 1. Antigravity / generic "Requesting permission for:" block above the active menu.
    # Only applies to permission prompts (never borrow a prior command for a later question/trust menu).
    # Do not stop on arbitrary numbered lines (e.g. heredoc content inside a shell command);
    # only stop when crossing a completed turn bullet or a second (earlier) prompt cue.
    if kind in ("permission_cmd", "permission_tool"):
        seen_cue = False
        for i in range(end - 1, search_start - 1, -1):
            ln = lines[i]
            if ACTIVITY_BULLET_RE.match(ln):
                break
            if PROMPT_CUE_STOP_RE.match(ln):
                if seen_cue:
                    break
                seen_cue = True
                continue
            if "Requesting permission for:" in ln:
                after = ln.split("Requesting permission for:", 1)[1].strip()
                collected: list[str] = [after] if after else []
                for nxt in lines[i + 1 : end]:
                    if any(
                        stop in nxt
                        for stop in (
                            "Run this command?",
                            "Grant requested permission?",
                            "Allow this",
                            "Do you want to",
                        )
                    ) or (menu_start_idx is None and MENU_OPTION_RE.match(nxt)):
                        break
                    collected.append(nxt.strip())
                subj = " ".join(p for p in collected if p).strip()
                if subj:
                    return subj, [p for p in collected if p]

    # 2. Tool name inside joined option text (e.g. "grant permission for 'tool:update_steps' in this conversation")
    if kind == "permission_tool":
        if options:
            for opt in options:
                opt_raw = str(opt.get("_raw_text") or opt.get("text") or "")
                if "commands that start with" in opt_raw.lower():
                    continue
                m_tool = re.search(r"for\s+'([^']+)'\s+in\s+this\s+conversation", opt_raw, re.I)
                if m_tool:
                    tool = m_tool.group(1).strip()
                    return tool, [tool]

        for ln in reversed(lines[search_start:]):
            if "commands that start with" in ln.lower():
                continue
            m_tool = re.search(r"for\s+'([^']+)'\s+in\s+this\s+conversation", ln, re.I)
            if m_tool:
                tool = m_tool.group(1).strip()
                return tool, [tool]

    # 3. Claude / Codex / generic prompt lines immediately above the active menu's Option 1
    if menu_start_idx is not None and menu_start_idx > 0:
        ctx: list[str] = []
        for ln in reversed(lines[max(0, menu_start_idx - 8) : menu_start_idx]):
            if ACTIVITY_BULLET_RE.match(ln) or (
                kind not in ("permission_cmd", "permission_tool") and MENU_OPTION_RE.match(ln)
            ):
                break
            if ln.strip():
                ctx.append(ln.strip())
        if ctx:
            ordered = list(reversed(ctx))
            return " | ".join(ordered), ordered

    tail = lines[-40:]
    for i, ln in enumerate(tail):
        m = MENU_OPTION_RE.match(ln)
        if m and m.group(2) == "1":
            ctx = [x.strip() for x in tail[max(0, i - 8) : i] if x.strip()]
            if ctx:
                return " | ".join(ctx), ctx
            break

    return " | ".join(tail[-4:]), list(tail[-4:])


def _extract_requested_subject(lines: list[str], kind: str) -> str:
    return redact(_extract_requested_subject_raw(lines, kind))


def _strip_raw_options(options: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop internal (underscore) keys so raw/unredacted text never reaches scan JSON."""
    return [{k: v for k, v in o.items() if not k.startswith("_")} for o in options]


def compute_prompt_fingerprint(kind: str, raw_subject: str, options: list[dict[str, Any]]) -> str:
    """Stable SHA-256 fingerprint computed BEFORE display redaction and excluding cursor (O1, CR19)."""
    parts = [kind, raw_subject] + [f"{o['number']}:{o.get('_raw_text', o['text'])}" for o in options]
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:20]


def classify_capture(
    capture_text: str,
    *,
    program_state: str = "",
    tool_name: str = "",
    has_active_child: bool = False,
) -> dict[str, Any]:
    """Classify a single Rex block capture into structured prompt/activity state."""
    lines = clean_tail_lines(capture_text, limit=80)
    if not lines:
        return {
            "state": "idle_candidate" if tool_name != "shell" else "exited",
            "prompt_kind": None,
            "subject": "",
            "options": [],
            "fingerprint": "",
            "tail_excerpt": "",
        }

    bottom6 = "\n".join(lines[-6:])
    options, menu_meta = _parse_menu_block(lines)
    pstate = (program_state or "").lower()

    # Check whether an interactive TUI status bar explicitly says idle/shortcuts at very bottom
    # without an active prompt menu below it.
    # Keep reported program_state=="working" separate from visible terminal chrome (T11)
    # so stale TUI heartbeats can be cleared by the quiet-transcript rule in done.py.
    has_shortcuts_bottom = "? for shortcuts" in bottom6
    has_needs_you = "needs you" in bottom6 or pstate == "blocked"
    has_spinner_or_queue = (
        "Press up to edit queued messages" in bottom6
        or bool(SPINNER_RE.search("\n".join(lines[-8:])))
    )
    has_modal_nav = bool(re.search(r"↑/↓\s*Navigate", bottom6))
    # Antigravity permission/question modals also display "esc to cancel" alongside
    # "⚑ N needs you" / "↑/↓ Navigate", so do not let modal chrome shadow blocked states.
    has_running_chrome = has_spinner_or_queue or (
        "esc to cancel" in bottom6 and not has_needs_you and not has_modal_nav
    )

    # 1. Auth / fatal CLI error (always held, never auto-approved)
    if AUTH_ERROR_RE.search("\n".join(lines[-10:])) and not has_running_chrome:
        raw_subj = " | ".join(lines[-4:])
        return {
            "state": "blocked_auth_or_error",
            "prompt_kind": "auth_or_error",
            "subject": redact(raw_subj[:300]),
            "options": _strip_raw_options(options),
            "fingerprint": compute_prompt_fingerprint("auth_or_error", raw_subj, options),
            "tail_excerpt": redact("\n".join(lines[-12:])),
        }

    # 2. Active permission / trust / confirmation menus (must terminate at the active tail,
    # not be a stale numbered list buried above scrollback or above idle "? for shortcuts").
    menu_is_active = bool(options) and (not has_shortcuts_bottom or has_needs_you)

    if menu_is_active:
        start_idx = menu_meta.get("start_idx", max(0, len(lines) - 14))
        cue_start = start_idx
        for i in range(start_idx - 1, max(-1, start_idx - 13), -1):
            ln = lines[i]
            # Fail-closed: never cross an earlier menu or completed-turn bullet to borrow a cue.
            if MENU_OPTION_RE.match(ln) or ACTIVITY_BULLET_RE.match(ln):
                break
            cue_start = i
        cue_text = "\n".join(lines[cue_start:])
        # Distinguish command permission, tool permission, trust dialog, and question menus.
        if "Run this command?" in cue_text or re.search(
            r"(?:Would you like to run|Execute this command|Bash command|Shell command)", cue_text, re.I
        ):
            kind = "permission_cmd"
            state = "blocked_permission_cmd"
        elif "Grant requested permission?" in cue_text or re.search(
            r"(?:Grant permission|Allow tool|Use tool|Requesting permission for:\s*tool:)", cue_text, re.I
        ):
            kind = "permission_tool"
            state = "blocked_permission_tool"
        elif re.search(
            r"(?:trust this (?:folder|workspace|directory|project)|Do you trust the files in this folder|"
            r"Yes,?\s+I trust this folder|workspace trust)",
            cue_text,
            re.I,
        ):
            kind = "trust"
            state = "blocked_trust"
        elif re.search(
            r"(?:Do you want to (?:proceed|allow|run|edit|write|create)|Allow once|Approve this|Confirm\?)",
            cue_text,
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

        raw_subj, subj_parts = _extract_requested_subject_parts(
            lines, kind, options=options, menu_start_idx=start_idx
        )
        excerpt_start = min(max(0, start_idx - 4), max(0, len(lines) - 16))
        return {
            "state": state,
            "prompt_kind": kind,
            "subject": redact(raw_subj),
            "options": _strip_raw_options(options),
            "fingerprint": compute_prompt_fingerprint(kind, raw_subj, options),
            "tail_excerpt": redact("\n".join(lines[excerpt_start:])),
            # Internal (never serialized): raw texts with each wrap marked, for O2 safety checks.
            "_subject_safety_texts": list(dict.fromkeys([raw_subj, _mark_wraps(subj_parts)])),
            "_option_safety_texts": {o["number"]: o["_safety_texts"] for o in options},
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

    # 4. Blocked without recognized menu (e.g. open-ended agent question with "needs you" or modal nav).
    # Preserve running state for confirmed active child work when there is no local modal/blocked evidence
    # (another agent in the session can raise the shared "⚑ N needs you" badge).
    has_local_modal = has_modal_nav or pstate == "blocked"
    if (has_local_modal or (has_needs_you and not has_active_child)) and not has_running_chrome:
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


def _match_patterns_any(texts: list[str], patterns: list[tuple[str, re.Pattern[str]]]) -> list[str]:
    """Labels of patterns hitting ANY candidate text, reading marked wraps both ways (fail closed)."""
    return [label for label, pat in patterns if any(_safety_search(pat, t) for t in texts if t)]


def subject_safety_texts(classified: dict[str, Any]) -> list[str]:
    """Display subject plus its internal wrap-marked form, de-duplicated, display subject first."""
    out: list[str] = []
    for t in [classified.get("subject") or "", *(classified.get("_subject_safety_texts") or [])]:
        if t and t not in out:
            out.append(t)
    return out or [""]


def option_safety_texts(classified: dict[str, Any], option: dict[str, Any]) -> list[str]:
    """Display text of one menu option plus its internal wrap-marked form."""
    internal = (classified.get("_option_safety_texts") or {}).get(option["number"]) or []
    return list(dict.fromkeys([option["text"], *internal]))


def parse_merge_target(texts: str | list[str]) -> dict[str, Any]:
    """Consensus gh pr merge target across every way to rejoin the wrapped text.

    ``ambiguous`` is True when two rejoins name different non-empty PR numbers, repos, or head
    commits (``gh pr merge 1`` / ``49`` could be PR #1 or PR #149), when only some rejoins name a
    PR number (``42`` / ``--merge`` could be the branch ``42--merge``), or when there are too many
    wraps to try them all. Callers must hold rather than verify or merge an ambiguous target.
    ``command`` is the text to verify a clear target with.
    """
    out: dict[str, Any] = {
        "has_merge": False, "pr_number": None, "repo_slug": "", "match_head_commit": "",
        "ambiguous": False, "command": "",
    }
    merges: list[tuple[str, dict[str, Any]]] = []
    candidates = [texts] if isinstance(texts, str) else texts
    # The marked text holds every reading. The display text may add " | ", which cuts a command short.
    for text in [t for t in candidates if WRAP_MARK in t] or candidates:
        if not text or not _match_patterns_any([text], [p for p in PR_MERGE_PATTERNS if p[0] == "gh pr merge"]):
            continue
        out["has_merge"] = True
        first, *rest = text.split(WRAP_MARK)
        if len(rest) > MAX_MERGE_TARGET_WRAPS:
            out["ambiguous"] = True
            continue
        for seps in itertools.product((" ", ""), repeat=len(rest)):
            rejoined = first + "".join(s + f for s, f in zip(seps, rest))
            parsed = parse_gh_pr_merge_command(rejoined)
            if parsed["has_merge"]:
                merges.append((rejoined, parsed))
    fields = ("pr_number", "repo_slug", "match_head_commit")
    for field in fields:
        values = list(dict.fromkeys(p[field] for _, p in merges if p[field] != ""))
        if len(values) > 1:
            out["ambiguous"] = True
        if values:
            out[field] = next((v for v in values if v is not None), values[0])
    if merges and not out["ambiguous"]:
        # No single rejoin has to carry every field, so fall back to spelling the target out.
        out["command"] = next(
            (t for t, p in merges if all(p[f] == out[f] for f in fields)),
            "gh pr merge"
            + (f" {out['pr_number']}" if out["pr_number"] is not None else "")
            + (f" -R {out['repo_slug']}" if out["repo_slug"] else "")
            + (f" --match-head-commit {out['match_head_commit']}" if out["match_head_commit"] else ""),
        )
    return out


def classified_merge_target(classified: dict[str, Any]) -> dict[str, Any]:
    """Merge target of a prompt: from its subject, else from its recommended option."""
    target = parse_merge_target(subject_safety_texts(classified))
    if target["has_merge"]:
        return target
    return parse_merge_target([
        t
        for o in classified.get("options") or [] if o.get("is_recommended")
        for t in option_safety_texts(classified, o)
    ])


def parse_gh_pr_merge_command(text: str) -> dict[str, Any]:
    """Extract target PR number, optional repo slug, and --match-head-commit SHA from gh pr merge (T3)."""
    m = re.search(r"\bgh\s+pr\s+merge\b([^\n;&|]*)", text, re.I)
    if not m:
        return {"has_merge": False, "pr_number": None, "repo_slug": "", "match_head_commit": ""}
    seg = m.group(1)
    pr_number: int | None = None
    repo_slug = ""
    match_head = ""

    # Explicit repo flag: -R owner/repo or --repo owner/repo (or =form)
    m_repo = re.search(r"(?:^|\s)(?:-R|--repo)(?:\s+|=)([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)", seg)
    if m_repo:
        repo_slug = m_repo.group(1)

    # Explicit --match-head-commit
    m_head = re.search(r"--match-head-commit(?:\s+|=)([0-9a-fA-F]{7,40})", seg)
    if m_head:
        match_head = m_head.group(1).lower()

    # PR URL in segment
    m_url = re.search(r"https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/pull/(\d+)", seg)
    if m_url:
        if not repo_slug:
            repo_slug = m_url.group(1)
        pr_number = int(m_url.group(2))
    else:
        # Strip known flag+value pairs before looking for positional PR number
        cleaned = re.sub(
            r"(?:-R|--repo|--match-head-commit|-t|--subject|-b|--body|-F|--body-file|--author-email)(?:\s+\S+|=\S+)",
            " ",
            seg,
        )
        m_num = re.search(r"(?:^|\s)#?(\d+)(?:\s|$)", cleaned)
        if m_num:
            pr_number = int(m_num.group(1))

    return {
        "has_merge": True,
        "pr_number": pr_number,
        "repo_slug": repo_slug,
        "match_head_commit": match_head,
    }


def extract_tool_identifier(subject: str, options: list[dict[str, Any]]) -> str:
    """Extract the exact normalized tool name from a tool permission prompt (T7)."""
    for o in options:
        if "commands that start with" in o["text"].lower():
            return ""
    # 1. Explicit quoted tool name in option 2: "grant permission for 'tool:update_steps' in this conversation"
    for o in options:
        m = re.search(r"for\s+'([^']+)'\s+in\s+this\s+conversation", o["text"], re.I)
        if m:
            return m.group(1).strip().lower()
    # 2. Direct single-token subject (e.g. "tool:update_steps" or "update_steps")
    s = subject.strip()
    if re.match(r"^[A-Za-z0-9_.:-]+$", s):
        return s.lower()
    # 3. Explicit "tool:<name>" token when subject has a short wrapper phrase
    m_sub = re.search(r"\b(tool:[A-Za-z0-9_.-]+)\b", s, re.I)
    if m_sub:
        return m_sub.group(1).lower()
    return ""


def is_narrow_bookkeeping_tool(subject: str, options: list[dict[str, Any]]) -> bool:
    """True only when the extracted tool identifier exactly matches NARROW_BOOKKEEPING_TOOLS (T7)."""
    if any("commands that start with" in o["text"].lower() for o in options):
        return False
    tool_id = extract_tool_identifier(subject, options)
    return bool(tool_id) and tool_id in NARROW_BOOKKEEPING_TOOLS


def _verify_merge_gate(
    text: str | list[str],
    *,
    allow_merge: bool,
    pr_merge_readiness: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Return a HOLD dict if text triggers PR/merge/cleanup patterns and fails O2 gates (T3, T5).

    ``text`` may be a list of texts, some with marked wraps; a pattern hit in any of them counts.
    """
    texts = [text] if isinstance(text, str) else [t for t in text if t]
    merge_hits = _match_patterns_any(texts, PR_MERGE_PATTERNS)
    if not merge_hits:
        return None
    if not allow_merge:
        return {
            "decision": "HOLD",
            "target_option": None,
            "target_option_text": "",
            "reason": f"Held PR/merge/cleanup action ({', '.join(merge_hits)}) — pass --allow-merge to authorize",
            "risk_flags": merge_hits,
        }
    if "gh pr merge" in merge_hits:
        parsed = parse_merge_target(texts)
        if parsed["ambiguous"]:
            return {
                "decision": "HOLD",
                "target_option": None,
                "target_option_text": "",
                "reason": "Held gh pr merge: wrapped command names an ambiguous PR/repo/head target",
                "risk_flags": merge_hits + ["pr_target_ambiguous"],
            }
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
        # T3: verify the readiness object actually matches the PR/repo/head named in the command!
        mismatches: list[str] = []
        r_num = pr_merge_readiness.get("pr_number")
        r_repo = str(pr_merge_readiness.get("repo") or "")
        r_head = str(pr_merge_readiness.get("head_oid") or "").lower()
        if parsed["pr_number"] is not None and r_num is not None and int(r_num) != int(parsed["pr_number"]):
            mismatches.append(f"command targets PR #{parsed['pr_number']} but readiness verified PR #{r_num}")
        if parsed["repo_slug"] and r_repo and r_repo.lower() != parsed["repo_slug"].lower():
            mismatches.append(f"command targets repo {parsed['repo_slug']} but readiness verified {r_repo}")
        if parsed["match_head_commit"] and (not r_head or not r_head.startswith(parsed["match_head_commit"])):
            mismatches.append(
                f"command --match-head-commit {parsed['match_head_commit']} does not match verified head {r_head[:12] or 'unknown'}"
            )
        if mismatches:
            return {
                "decision": "HOLD",
                "target_option": None,
                "target_option_text": "",
                "reason": f"Held gh pr merge due to target mismatch (T3): {'; '.join(mismatches)}",
                "risk_flags": merge_hits + ["pr_target_mismatch"],
            }
    return None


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

    # Check destructive patterns across the full subject AND option texts (T2), reading each
    # narrow-pane wrap both ways so a mid-word wrap cannot hide a dangerous token (T16).
    subject_texts = subject_safety_texts(classified)
    option_texts = [option_safety_texts(classified, o) for o in options]
    # A command can also span the question and an option ("... with rm" / "-rf ./cache").
    combined = "\n".join(texts[-1] for texts in [subject_texts, *option_texts])
    destructive_hits = _match_patterns_any(
        [*subject_texts, *(t for texts in option_texts for t in texts), combined], DESTRUCTIVE_PATTERNS
    )
    if destructive_hits:
        return {
            "decision": "HOLD",
            "target_option": None,
            "target_option_text": "",
            "reason": f"Held destructive/sensitive action ({', '.join(destructive_hits)})",
            "risk_flags": destructive_hits,
        }

    # Check PR / merge / cleanup patterns on subject (opt-in via --allow-merge + T3 target match).
    subject_merge_hits = _match_patterns_any(subject_texts, PR_MERGE_PATTERNS)
    held_merge = _verify_merge_gate(subject_texts, allow_merge=allow_merge, pr_merge_readiness=pr_merge_readiness)
    if held_merge is not None:
        return held_merge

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
            # T5: Also apply PR/merge/cleanup gate to the chosen recommended option text!
            held_rec_merge = _verify_merge_gate(
                option_safety_texts(classified, chosen), allow_merge=allow_merge, pr_merge_readiness=pr_merge_readiness
            )
            if held_rec_merge is not None:
                return held_rec_merge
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

    # T6: Force Option 1 (one-time) for ANY approved PR/merge/cleanup command regardless of --option-mode!
    force_opt1 = bool(subject_merge_hits)
    want_opt2 = False
    if not force_opt1:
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
        if force_opt1:
            reason = "PR/merge/cleanup gate: forced Option 1 (one-time) after verification"
        elif option_mode == "hybrid":
            reason = "Hybrid policy: Option 1 (one-time) for shell/general permission"
        else:
            reason = "Option 1 policy: one-time approval"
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
