#!/usr/bin/env python3
"""Compact digest of a Claude Code, Antigravity, or borg1 session transcript (JSONL).

Session transcripts can be several megabytes — far too large to read into
context whole. This script extracts only what a recap needs and prints a small
text digest: the session title, the opening prompt, compaction boundaries,
branch changes, timing, and the last handful of turns leading up to now.

Locate the transcript by session id (preferred — deterministic):

    transcript_digest.py --session "$CLAUDE_CODE_SESSION_ID"
    transcript_digest.py --session "$ANTIGRAVITY_CONVERSATION_ID"
    transcript_digest.py --session "$BORG1_SESSION_ID"

or run with no arguments to auto-detect from $CLAUDE_CODE_SESSION_ID,
$ANTIGRAVITY_CONVERSATION_ID, $BORG1_SESSION_FILE, or $BORG1_SESSION_ID,
or point at a file directly:

    transcript_digest.py path/to/transcript.jsonl

Tune how many trailing turns to show with --last (default 8). For long/multi-day
recaps, pass --prompts-only to list the human's substantive prompts instead —
these mark the boundaries between features/topics of work. Stdlib only, so it
runs anywhere python3 does, with no dependencies to install.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

# Tool results and pasted blobs can be enormous; clamp every quoted snippet so
# the digest stays small no matter what the turn contained.
SNIPPET = 220

# References worth surfacing on open items so the recap can point at the goal's
# source of truth. Ticket ids (Linear/Jira-style), URLs, and spec/doc files.
TICKET_RE = re.compile(r"\b[A-Z][A-Z0-9]{1,9}-\d+\b")
URL_RE = re.compile(r"https?://[^\s)\]>'\"]+")
DOC_RE = re.compile(r"\b[\w./-]+\.(?:md|mdx|rst|adoc)\b")
# Common technical tokens that look like tickets but aren't.
TICKET_DENY = {"UTF", "SHA", "ISO", "RFC", "AES", "RSA", "ASCII", "IPV", "ID", "PKCS"}
USER_REQUEST_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.DOTALL)
AGY_META_BLOCK_RE = re.compile(
    r"<(?:ADDITIONAL_METADATA|USER_SETTINGS_CHANGE)>.*?</(?:ADDITIONAL_METADATA|USER_SETTINGS_CHANGE)>",
    re.DOTALL,
)


def find_refs(text: str, tickets: set[str], urls: set[str], docs: set[str]) -> None:
    for m in TICKET_RE.findall(text):
        if m.split("-")[0] not in TICKET_DENY:
            tickets.add(m)
    for m in URL_RE.findall(text):
        urls.add(m.rstrip(".,;"))
    for m in DOC_RE.findall(text):
        docs.add(m)


def locate(session_id: str) -> Path | None:
    """Find the Claude Code transcript named by a session id across all project dirs.

    Session ids are UUIDs, so at most one file matches — which sidesteps having
    to reconstruct the cwd→project-dir path encoding.
    """
    home = Path.home()
    matches = glob.glob(str(home / ".claude" / "projects" / "*" / f"{session_id}.jsonl"))
    if not matches:
        return None
    return Path(max(matches, key=lambda p: os.path.getmtime(p)))


def locate_agy(conversation_id: str, *, prefer_full: bool = False) -> Path | None:
    """Find an Antigravity CLI transcript by conversation ID."""
    base = (
        Path(os.environ["ANTIGRAVITY_APP_DATA_DIR"])
        if os.environ.get("ANTIGRAVITY_APP_DATA_DIR")
        else Path.home() / ".gemini" / "antigravity-cli"
    )
    logs_dir = base / "brain" / conversation_id / ".system_generated" / "logs"
    names = ("transcript_full.jsonl", "transcript.jsonl") if prefer_full else ("transcript.jsonl", "transcript_full.jsonl")
    for name in names:
        candidate = logs_dir / name
        if candidate.is_file():
            return candidate
    return None


def locate_borg1(session_id: str) -> Path | None:
    """Find a borg1 session log by session ID under ~/.borg1/sessions/."""
    candidate = Path.home() / ".borg1" / "sessions" / f"{session_id}.jsonl"
    return candidate if candidate.is_file() else None


def iso_from_ms(ts_ms) -> str:
    """Format a Unix epoch millisecond integer/float as an ISO-8601 UTC timestamp."""
    if not isinstance(ts_ms, (int, float)) or isinstance(ts_ms, bool):
        return ""
    try:
        return datetime.fromtimestamp(ts_ms / 1000.0, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (OSError, OverflowError, ValueError):
        return ""


def agy_db_title(path: Path) -> str | None:
    """Best-effort read-only title lookup from Antigravity's conversation_summaries.db."""
    # Expected layout: <app_data_dir>/brain/<conversation_id>/.system_generated/logs/transcript*.jsonl
    parts = path.resolve().parts
    try:
        logs_idx = len(parts) - 2
        if logs_idx < 4 or parts[logs_idx] != "logs" or parts[logs_idx - 1] != ".system_generated":
            return None
        conv_id = parts[logs_idx - 2]
        if parts[logs_idx - 3] != "brain":
            return None
        db_path = Path(*parts[: logs_idx - 3]) / "conversation_summaries.db"
    except IndexError:
        return None
    if not db_path.is_file():
        return None
    try:
        with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as db:
            row = db.execute(
                "SELECT title, preview FROM conversation_summaries WHERE conversation_id = ?",
                (conv_id,),
            ).fetchone()
    except sqlite3.Error:
        return None
    if not row:
        return None
    title = (row[0] or "").strip() if isinstance(row[0], str) else ""
    preview = (row[1] or "").strip() if isinstance(row[1], str) else ""
    return title or preview or None


def agy_user_text(content: str) -> str:
    """Extract the human request from an Antigravity USER_INPUT content blob."""
    match = USER_REQUEST_RE.search(content)
    if match:
        return match.group(1).strip()
    return AGY_META_BLOCK_RE.sub("", content).strip()


def agy_planner_text(record: dict) -> str:
    """Flatten an Antigravity PLANNER_RESPONSE record to assistant prose + tool names."""
    parts: list[str] = []
    content = record.get("content")
    if isinstance(content, str) and content.strip():
        parts.append(content.strip())
    for tc in record.get("tool_calls") or []:
        if isinstance(tc, dict):
            parts.append(f"[tool: {tc.get('name', '?')}]")
    return " ".join(parts).strip()


def text_of(content) -> str:
    """Flatten a message's content into a short human-readable line.

    Content is either a plain string or a list of typed blocks (text, tool_use,
    tool_result). We surface text and tool names, skip bulky tool output, and
    truncate — the goal is a recognizable gist, not a faithful copy.
    """
    if isinstance(content, str):
        return content.strip()
    if not isinstance(content, list):
        return ""
    parts: list[str] = []
    for block in content:
        if not isinstance(block, dict):
            continue
        btype = block.get("type")
        if btype == "text":
            parts.append(block.get("text", "").strip())
        elif btype == "tool_use":
            parts.append(f"[tool: {block.get('name', '?')}]")
        elif btype == "tool_result":
            parts.append("[tool result]")
    return " ".join(p for p in parts if p).strip()


def clip(s: str, n: int = SNIPPET) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1] + "…"


def stamp_md_hm(ts: str) -> str:
    """Format an ISO timestamp as 'MM-DD HH:MM' for cross-day views."""
    return ts[5:16].replace("T", " ") if len(ts) >= 16 else ts


# Noise that shows up as "user" turns but isn't a human directive: rendered tool
# results/calls, slash-command wrappers, system reminders, skill preambles.
_NOISE_PREFIXES = (
    "[",
    "<command",
    "<local-command",
    "<system-reminder",
    "Base directory for this skill",
)


def is_human_prompt(role: str, body: str) -> bool:
    """A substantive human turn — what marks the boundaries of a work group."""
    return role == "user" and bool(body) and not body.startswith(_NOISE_PREFIXES)


def day_segments(
    turns: list[tuple[str, str, str]],
) -> list[tuple[str, str, str, int, int]]:
    """Group turns into day segments, splitting on a >4h gap even within a day.

    Returns (date, start_hm, end_hm, turn_count, prompt_count) tuples, in
    chronological order.
    """
    segments: list[list] = []
    prev_dt = None
    for ts, role, body in turns:
        if len(ts) < 16:
            continue
        try:
            dt = datetime.fromisoformat(ts)
        except ValueError:
            continue
        date = ts[:10]
        gap_too_big = prev_dt is not None and (dt - prev_dt).total_seconds() > 4 * 3600
        if not segments or segments[-1][0] != date or gap_too_big:
            segments.append([date, ts, ts, 0, 0])
        seg = segments[-1]
        seg[2] = ts
        seg[3] += 1
        if is_human_prompt(role, body):
            seg[4] += 1
        prev_dt = dt
    return [
        (date, start[11:16], end[11:16], turn_count, prompt_count)
        for date, start, end, turn_count, prompt_count in segments
    ]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", nargs="?", help="transcript .jsonl path")
    ap.add_argument(
        "--session",
        help="session id (e.g. $CLAUDE_CODE_SESSION_ID, $ANTIGRAVITY_CONVERSATION_ID, or $BORG1_SESSION_ID)",
    )
    ap.add_argument("--last", type=int, default=8, help="trailing turns to show")
    ap.add_argument(
        "--prompts-only",
        action="store_true",
        help="list the human's substantive prompts (group/phase boundaries) instead of trailing turns; for long/multi-day recaps",
    )
    ap.add_argument("--prompts", type=int, default=40, help="max prompts to show in --prompts-only")
    ap.add_argument(
        "--scope",
        action="store_true",
        help="cwd/branch/worktree timeline instead of the default trailing-turns view",
    )
    ap.add_argument(
        "--days",
        action="store_true",
        help="per-day activity stats (gap-split >4h) instead of the default trailing-turns view",
    )
    ap.add_argument(
        "--find",
        action="append",
        metavar="TEXT",
        help="case-insensitive substring search over turn text (repeatable); replaces the default view",
    )
    args = ap.parse_args(argv)

    path: Path | None = None
    prefer_full = bool(args.find)
    if args.path:
        path = Path(args.path)
    elif args.session:
        path = (
            locate(args.session)
            or locate_agy(args.session, prefer_full=prefer_full)
            or locate_borg1(args.session)
        )
    elif os.environ.get("CLAUDE_CODE_SESSION_ID"):
        path = locate(os.environ["CLAUDE_CODE_SESSION_ID"])
    elif os.environ.get("ANTIGRAVITY_CONVERSATION_ID"):
        path = locate_agy(os.environ["ANTIGRAVITY_CONVERSATION_ID"], prefer_full=prefer_full)
    elif os.environ.get("BORG1_SESSION_FILE") and Path(os.environ["BORG1_SESSION_FILE"]).is_file():
        path = Path(os.environ["BORG1_SESSION_FILE"])
    elif os.environ.get("BORG1_SESSION_ID"):
        path = locate_borg1(os.environ["BORG1_SESSION_ID"])

    if path is None or not path.exists():
        print("NO_TRANSCRIPT", file=sys.stderr)
        return 2

    title = None
    first_user = None
    turns: list[tuple[str, str, str]] = []  # (ts, role, text)
    turns_full: list[str] = []  # unclipped flattened text, parallel to turns
    branches: list[str] = []
    summaries = 0
    first_ts = last_ts = None
    tickets: set[str] = set()
    urls: set[str] = set()
    docs: set[str] = set()
    prompts: list[tuple[str, str]] = []  # (ts, body) of substantive human turns
    scope_order: list[tuple[str, str]] = []  # (cwd, branch) pairs, first-seen order
    scope_spans: dict[tuple[str, str], list[str]] = {}  # pair -> [first_ts, last_ts]
    worktree_state_events = 0
    relocations = 0
    is_agy = False
    is_borg1 = False
    borg1_cwd: str | None = None

    for line in path.read_text(errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(d, dict):
            continue
        if d.get("isSidechain"):
            continue
        rtype = d.get("type")
        source = d.get("source")
        if source in ("USER_EXPLICIT", "MODEL", "SYSTEM") and rtype in (
            "USER_INPUT",
            "PLANNER_RESPONSE",
            "GENERIC",
            "SYSTEM_MESSAGE",
        ):
            is_agy = True
            ts = d.get("created_at") or ""
            if ts:
                first_ts = first_ts or ts
                last_ts = ts
            if source == "USER_EXPLICIT" and rtype == "USER_INPUT":
                role = "user"
                full = agy_user_text(d.get("content") or "")
            elif source == "MODEL" and rtype == "PLANNER_RESPONSE":
                role = "assistant"
                full = agy_planner_text(d)
            else:
                continue
            if full:
                find_refs(full, tickets, urls, docs)
            body = clip(full)
            if not body:
                continue
            if is_human_prompt(role, body):
                if first_user is None:
                    first_user = body
                prompts.append((ts, body))
            turns.append((ts, role, body))
            turns_full.append(full)
            continue
        if rtype == "header" and "format_version" in d and "session_id" in d:
            is_borg1 = True
            created = iso_from_ms(d.get("created_ms"))
            if created:
                first_ts = first_ts or created
                last_ts = last_ts or created
            if isinstance(d.get("cwd"), str) and d["cwd"]:
                borg1_cwd = d["cwd"]
            continue
        if is_borg1 or rtype in (
            "user_message",
            "steering",
            "assistant_message",
            "session_renamed",
            "compaction",
        ):
            if rtype in (
                "user_message",
                "steering",
                "assistant_message",
                "session_renamed",
                "compaction",
                "turn_ended",
                "tool_dispatched",
                "tool_completed",
                "tool_failed",
                "tool_skipped",
                "tool_outcome_unknown",
                "approval",
                "catalog_snapshot",
                "prompt_blocked",
                "monitor_started",
                "monitor_event",
                "monitor_ended",
                "skill_catalog_snapshot",
                "skill_invoked",
            ):
                is_borg1 = True
                ts = iso_from_ms(d.get("ts_ms"))
                if ts:
                    first_ts = first_ts or ts
                    last_ts = ts
                if rtype == "session_renamed":
                    renamed = d.get("name")
                    title = renamed.strip() if isinstance(renamed, str) and renamed.strip() else None
                    continue
                if rtype == "compaction":
                    summaries += 1
                    continue
                if rtype in ("user_message", "steering"):
                    role = "user"
                    full = (d.get("text") or "").strip() if isinstance(d.get("text"), str) else ""
                elif rtype == "assistant_message":
                    role = "assistant"
                    full = text_of(d.get("blocks"))
                else:
                    continue
                if full:
                    find_refs(full, tickets, urls, docs)
                body = clip(full)
                if not body:
                    continue
                if is_human_prompt(role, body):
                    if first_user is None:
                        first_user = body
                    prompts.append((ts, body))
                turns.append((ts, role, body))
                turns_full.append(full)
                continue
        if rtype == "ai-title":
            title = d.get("aiTitle") or d.get("title") or title
            continue
        if rtype == "summary":
            summaries += 1
            continue
        if rtype == "worktree-state":
            worktree_state_events += 1
            continue
        if rtype == "relocated":
            relocations += 1
            continue
        if rtype not in ("user", "assistant"):
            continue

        ts = d.get("timestamp") or ""
        if ts:
            first_ts = first_ts or ts
            last_ts = ts
        branch = d.get("gitBranch")
        if branch and (not branches or branches[-1] != branch):
            branches.append(branch)
        cwd = d.get("cwd")
        if ts and cwd and branch:
            pair = (cwd, branch)
            span = scope_spans.get(pair)
            if span is None:
                scope_spans[pair] = [ts, ts]
                scope_order.append(pair)
            else:
                span[1] = ts

        msg = d.get("message") or {}
        role = msg.get("role", rtype)
        full = text_of(msg.get("content"))
        if full:
            find_refs(full, tickets, urls, docs)
        body = clip(full)
        if not body:
            continue
        if is_human_prompt(role, body):
            if first_user is None:
                first_user = body
            prompts.append((ts, body))
        turns.append((ts, role, body))
        turns_full.append(full)

    if is_agy and not title:
        title = agy_db_title(path)

    out: list[str] = []
    out.append(f"session_file: {path.name}")
    if title:
        out.append(f"title: {title}")
    out.append(f"first_activity: {first_ts or '?'}")
    out.append(f"last_activity: {last_ts or '?'}")
    out.append(f"total_turns: {len(turns)}")
    if summaries:
        out.append(
            f"compaction_markers: {summaries}  (early context was condensed — "
            "this digest reads the raw file, so the opening below is recovered)"
        )
    if branches:
        out.append(f"branches_seen: {' -> '.join(branches)}")
    if tickets or urls or docs:
        out.append("")
        out.append("=== references mentioned (link open items to these) ===")
        if tickets:
            out.append("tickets: " + ", ".join(sorted(tickets)))
        if docs:
            out.append("docs/specs: " + ", ".join(sorted(docs)[:10]))
        if urls:
            out.append("urls: " + ", ".join(sorted(urls)[:10]))
    out.append("")
    out.append("=== opening prompt ===")
    out.append(clip(first_user or "(none found)", 400))

    extra_views = args.scope or args.days or bool(args.find)
    if extra_views:
        if args.scope:
            out.append("")
            out.append("=== scope history (sidechain excluded) ===")
            if is_agy and not scope_order:
                out.append("(Antigravity transcripts do not record per-turn cwd/gitBranch)")
            elif is_borg1 and not scope_order:
                if borg1_cwd:
                    out.append(f"(borg1 session cwd: {borg1_cwd}; per-turn gitBranch is not recorded)")
                else:
                    out.append("(borg1 transcripts do not record per-turn cwd/gitBranch)")
            for cwd, branch in scope_order:
                first, last = scope_spans[(cwd, branch)]
                if first == last:
                    span = f"[{stamp_md_hm(first)}]"
                else:
                    span = f"[{stamp_md_hm(first)} → {stamp_md_hm(last)}]"
                out.append(f"{span} {cwd} · {branch}")
            out.append(
                f"worktree-state events: {worktree_state_events} · relocations: {relocations}"
            )
        if args.days:
            out.append("")
            out.append("=== activity by day (gaps >4h split) ===")
            for date, start_hm, end_hm, turn_count, prompt_count in day_segments(turns):
                out.append(
                    f"{date}  {start_hm}–{end_hm} · {turn_count} turns · {prompt_count} prompts"
                )
        for pattern in args.find or []:
            needle = pattern.lower()
            matches = [
                (ts, role, body)
                for (ts, role, body), full in zip(turns, turns_full)
                if needle in full.lower()
            ]
            out.append("")
            out.append(f'=== matches for "{pattern}" ({len(matches)}) ===')
            for ts, role, body in matches:
                out.append(f"[{stamp_md_hm(ts)} {role}] {body}")
    elif args.prompts_only:
        # Group/phase boundaries come from the human's directives, not tool
        # noise. Date+time stamps because a session can span days.
        shown = prompts[-args.prompts :]
        out.append("")
        out.append(
            f"=== human prompts ({len(shown)} of {len(prompts)}) — group/phase boundaries ==="
        )
        for ts, body in shown:
            out.append(f"[{stamp_md_hm(ts)}] {clip(body, 280)}")
    else:
        out.append("")
        out.append(f"=== last {args.last} turns ===")
        for ts, role, body in turns[-args.last :]:
            stamp = ts[11:19] if len(ts) >= 19 else ts
            out.append(f"[{stamp} {role}] {body}")

    print("\n".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
