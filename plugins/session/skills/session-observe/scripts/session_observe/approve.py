"""Pre-send fingerprint lock, verified cursor navigation, and structured approval receipts (O1, O6)."""
from __future__ import annotations

import time
from typing import Any

from .prompts import classify_capture, evaluate_approval_policy
from .rex_io import capture_block, now_iso, resolve_caller_identity, send_key


def format_approval_receipt(
    *,
    session_label: str,
    window_label: str,
    prompt_summary: str,
    option_number: int,
    option_text: str,
    verified_cleared: bool,
    policy_reason: str,
) -> str:
    """Format mandatory O6 chat receipt printed on every approval."""
    clear_tag = "verified cleared" if verified_cleared else "sent — prompt still visible, check pane"
    return "\n".join(
        [
            f"**Approved:** `{session_label}` / `{window_label}`",
            f"- **Command / Prompt:** `{prompt_summary}`",
            f"- **Selected:** `{option_number}. {option_text}` ({clear_tag})",
            f"- **Policy:** {policy_reason}",
        ]
    )


def execute_verified_approval(
    *,
    session_id: str,
    session_label: str,
    window_id: str,
    window_label: str,
    block_id: str,
    expected_fingerprint: str,
    option_mode: str = "hybrid",
    allow_merge: bool = False,
    pr_merge_readiness: dict[str, Any] | None = None,
    dry_run: bool = False,
    capture_fn: Any = capture_block,
    send_key_fn: Any = send_key,
    sleep_fn: Any = time.sleep,
    caller_identity: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute O1-locked approval: re-capture, verify fingerprint & option text, navigate, verify cursor, send, verify clear."""
    caller = caller_identity if caller_identity is not None else resolve_caller_identity()
    excluded = set(caller.get("excluded_blocks") or [])
    if block_id in excluded:
        return {
            "ok": False,
            "status": "REFUSED_SELF",
            "reason": f"Refusing to send keystrokes to caller's own Rex block ({block_id})",
            "keys_sent": [],
        }

    # Step 1: Pre-send live re-capture (O1)
    ok_cap, cap_text, err = capture_fn(session_id, block_id)
    if not ok_cap:
        return {
            "ok": False,
            "status": "CAPTURE_FAILED",
            "reason": f"Pre-send capture failed: {err}",
            "keys_sent": [],
        }

    live = classify_capture(cap_text)
    live_fp = live.get("fingerprint") or ""
    if not live.get("state", "").startswith("blocked_"):
        return {
            "ok": False,
            "status": "NO_LONGER_BLOCKED",
            "reason": f"Pane is no longer showing a prompt (live state={live.get('state')})",
            "live_state": live.get("state"),
            "keys_sent": [],
        }

    if expected_fingerprint and live_fp != expected_fingerprint:
        return {
            "ok": False,
            "status": "DRIFTED",
            "reason": (
                f"Prompt fingerprint drifted between scan ({expected_fingerprint}) and pre-send capture ({live_fp}); "
                "aborting without sending keys (O1)"
            ),
            "expected_fingerprint": expected_fingerprint,
            "live_fingerprint": live_fp,
            "keys_sent": [],
        }

    # Step 2: Re-evaluate O2 policy on live prompt (never trust stale scan decision alone)
    policy = evaluate_approval_policy(
        live,
        option_mode=option_mode,
        allow_merge=allow_merge,
        monitor_only=False,
        pr_merge_readiness=pr_merge_readiness,
    )
    if policy["decision"] != "APPROVE" or policy["target_option"] is None:
        return {
            "ok": False,
            "status": "POLICY_HELD",
            "reason": policy["reason"],
            "risk_flags": policy.get("risk_flags") or [],
            "keys_sent": [],
        }

    target_num = int(policy["target_option"])
    options = live.get("options") or []
    target_opt = next((o for o in options if o["number"] == target_num), None)
    if not target_opt:
        return {
            "ok": False,
            "status": "OPTION_MISSING",
            "reason": f"Target option {target_num} missing from live capture",
            "keys_sent": [],
        }
    if target_opt["is_persist_settings"] or target_opt["is_deny"]:
        return {
            "ok": False,
            "status": "UNSAFE_OPTION",
            "reason": f"Refusing unsafe option {target_num}: {target_opt['text']}",
            "keys_sent": [],
        }

    prompt_summary = live.get("subject") or ""
    if dry_run:
        return {
            "ok": True,
            "status": "DRY_RUN",
            "session_id": session_id,
            "session_label": session_label,
            "window_id": window_id,
            "window_label": window_label,
            "block_id": block_id,
            "prompt_summary": prompt_summary,
            "option_number": target_num,
            "option_text": target_opt["text"],
            "policy_reason": policy["reason"],
            "keys_sent": [],
            "verified_cleared": False,
        }

    # Step 3: Navigate cursor if needed, then re-capture to prove cursor landed on target_num!
    keys_sent: list[str] = []
    cur_selected = next((o["number"] for o in options if o["selected"]), None)
    if cur_selected is None:
        return {
            "ok": False,
            "status": "NO_CURSOR",
            "reason": "Could not detect active selection cursor (>, ❯) in menu; refusing blind keystroke (O1)",
            "keys_sent": [],
        }

    delta = target_num - cur_selected
    if abs(delta) > 5:
        return {
            "ok": False,
            "status": "CURSOR_TOO_FAR",
            "reason": f"Cursor distance ({delta}) exceeds safe bound of 5 steps",
            "keys_sent": [],
        }

    if delta != 0:
        move_key = "down" if delta > 0 else "up"
        for _ in range(abs(delta)):
            ok_k, err_k = send_key_fn(session_id, block_id, move_key)
            if not ok_k:
                return {
                    "ok": False,
                    "status": "SEND_FAILED",
                    "reason": f"Failed sending {move_key}: {err_k}",
                    "keys_sent": keys_sent,
                }
            keys_sent.append(move_key)
        sleep_fn(0.25)

        # Mandatory post-navigation re-capture verification (O1)
        ok_nav, nav_text, err_nav = capture_fn(session_id, block_id)
        if not ok_nav:
            return {
                "ok": False,
                "status": "NAV_CAPTURE_FAILED",
                "reason": f"Post-navigation re-capture failed: {err_nav}",
                "keys_sent": keys_sent,
            }
        nav_live = classify_capture(nav_text)
        nav_opts = nav_live.get("options") or []
        nav_selected = next((o for o in nav_opts if o["selected"]), None)
        if (
            not nav_selected
            or nav_selected["number"] != target_num
            or nav_selected["is_persist_settings"]
            or nav_selected["is_deny"]
        ):
            return {
                "ok": False,
                "status": "CURSOR_MISMATCH",
                "reason": (
                    f"After sending {keys_sent}, cursor did not land safely on option {target_num} "
                    f"(observed={nav_selected}); aborting before Enter (O1)"
                ),
                "keys_sent": keys_sent,
            }
        target_opt = nav_selected

    # Step 4: Send Enter
    ok_ent, err_ent = send_key_fn(session_id, block_id, "enter")
    if not ok_ent:
        return {
            "ok": False,
            "status": "SEND_FAILED",
            "reason": f"Failed sending enter: {err_ent}",
            "keys_sent": keys_sent,
        }
    keys_sent.append("enter")
    sleep_fn(0.45)

    # Step 5: Post-send verification re-capture (O1)
    ok_after, after_text, _ = capture_fn(session_id, block_id)
    verified_cleared = False
    after_state = "unknown"
    if ok_after:
        after_live = classify_capture(after_text)
        after_state = after_live.get("state") or "unknown"
        verified_cleared = (after_live.get("fingerprint") or "") != live_fp

    receipt_md = format_approval_receipt(
        session_label=session_label,
        window_label=window_label,
        prompt_summary=prompt_summary,
        option_number=target_num,
        option_text=target_opt["text"],
        verified_cleared=verified_cleared,
        policy_reason=policy["reason"],
    )
    return {
        "ok": True,
        "status": "APPROVED",
        "timestamp": now_iso(),
        "session_id": session_id,
        "session_label": session_label,
        "window_id": window_id,
        "window_label": window_label,
        "block_id": block_id,
        "prompt_summary": prompt_summary,
        "option_number": target_num,
        "option_text": target_opt["text"],
        "policy_reason": policy["reason"],
        "keys_sent": keys_sent,
        "verified_cleared": verified_cleared,
        "after_state": after_state,
        "receipt_markdown": receipt_md,
    }
