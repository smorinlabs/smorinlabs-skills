"""CLI entrypoint for session-observe (Small-CLI minimal tier, stdlib Python >= 3.11)."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from . import __version__
from .approve import execute_verified_approval
from .done import (
    check_pr_merge_readiness,
    collect_brot_db,
    collect_github_prs,
    evaluate_window_done,
    filter_agy_uuids,
    inspect_git_dir,
    match_brot_objects_for_window,
    mine_existing_git_dirs,
    mine_pr_refs,
    parse_transcript_summary,
    resolve_inventory_script,
)
from .prompts import classify_capture, evaluate_approval_policy, parse_merge_target, subject_safety_texts
from .rex_io import (
    block_call,
    capture_block,
    check_observer_cwd_hazard,
    collect_ps_children,
    detect_active_work_process,
    inspect_session,
    list_blocks,
    list_sessions,
    now_iso,
    parse_process_rpc,
    resolve_caller_identity,
    run_cmd,
)
from .wait import wait_for_transcript_activity


def _err(code: str, message: str, details: Any = None, exit_code: int = 1) -> int:
    payload: dict[str, Any] = {"ok": False, "error": {"code": code, "message": message}}
    if details is not None:
        payload["error"]["details"] = details
    sys.stdout.write(json.dumps(payload, indent=2) + "\n")
    return exit_code


class _JsonArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        _err("USAGE_ERROR", message, exit_code=2)
        raise SystemExit(2)


class StateCorruptError(RuntimeError):
    """Raised when an existing state.json is unreadable, invalid JSON, or malformed (CR3)."""


def _load_state(state_path: Path, *, allow_create: bool = False) -> dict[str, Any]:
    if state_path.exists():
        try:
            raw = json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise StateCorruptError(f"Existing state file is unreadable or corrupt ({state_path}): {exc}") from exc
        if not isinstance(raw, dict) or not isinstance(raw.get("targets"), dict):
            raise StateCorruptError(f"Existing state file is not a valid observer-state object ({state_path})")
        return raw
    if not allow_create:
        raise FileNotFoundError(f"State file not found: {state_path}")
    return {
        "schema_version": 1,
        "created_at": now_iso(),
        "updated_at": now_iso(),
        "scope_mode": "current_session",
        "session_ids": [],
        "pinned_window_ids": [],
        "enroll_new_windows": True,
        "targets": {},
        "completed_windows": {},
        "approvals": [],
        "approval_count": 0,
        "last_approval_epoch": time.time(),
    }


def _save_state(state_path: Path, state: dict[str, Any]) -> None:
    state["updated_at"] = now_iso()
    parent_existed = state_path.parent.exists()
    state_path.parent.mkdir(parents=True, exist_ok=True)
    # CR23: Restrict permissions ONLY on newly created observer directories, never existing shared dirs!
    if not parent_existed:
        try:
            os.chmod(state_path.parent, 0o700)
        except OSError:
            pass
    tmp = state_path.with_suffix(".json.tmp")
    payload = json.dumps(state, indent=2) + "\n"
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
    except Exception:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    tmp.replace(state_path)


def _extract_session_targets(
    session_id: str,
    *,
    excluded_blocks: set[str],
    window_filters: set[str] | None = None,
) -> tuple[bool, dict[str, Any], str]:
    ok_i, insp, err_i = inspect_session(session_id)
    if not ok_i:
        return False, {}, err_i
    ok_b, blocks_list, _ = list_blocks(session_id)
    slabel = str(insp.get("label") or session_id)
    win_map: dict[str, str] = {}
    targets: list[dict[str, Any]] = []
    seen: set[str] = set()

    def _matches_filter(wid: str, wlabel: str) -> bool:
        if not window_filters:
            return True
        low_l = wlabel.lower()
        return any(f == wid or f.lower() == low_l or f.lower() in low_l for f in window_filters)

    for w in insp.get("windows") or []:
        wid = str(w.get("window_id") or "")
        wlabel = str(w.get("label") or wid)
        win_map[wid] = wlabel
        if not _matches_filter(wid, wlabel):
            continue
        for layer in w.get("layers") or []:
            for b in layer.get("blocks") or []:
                bid = str(b.get("block_id") or "")
                if not bid or bid in excluded_blocks or bid in seen:
                    continue
                seen.add(bid)
                targets.append(
                    {
                        "session_id": session_id,
                        "session_label": slabel,
                        "window_id": wid,
                        "window_label": wlabel,
                        "block_id": bid,
                    }
                )

    if ok_b and not window_filters:
        for b in blocks_list:
            bid = str(b.get("block_id") or "")
            if not bid or bid in excluded_blocks or bid in seen:
                continue
            wid = str(b.get("window_id") or "unplaced")
            wlabel = win_map.get(wid, str(b.get("label") or wid))
            seen.add(bid)
            targets.append(
                {
                    "session_id": session_id,
                    "session_label": slabel,
                    "window_id": wid,
                    "window_label": wlabel,
                    "block_id": bid,
                }
            )

    return True, {"session_id": session_id, "session_label": slabel, "targets": targets}, ""


def _resolve_session_ids(
    all_sessions: list[dict[str, Any]],
    filters: list[str],
) -> tuple[list[str], list[str]]:
    matched: list[str] = []
    unmatched: list[str] = []
    for f in filters:
        hits = [
            str(s["session_id"])
            for s in all_sessions
            if s.get("session_id") == f
            or str(s.get("label") or "").lower() == f.lower()
        ]
        if not hits:
            hits = [
                str(s["session_id"])
                for s in all_sessions
                if f.lower() in str(s.get("label") or "").lower()
            ]
        if hits:
            for h in hits:
                if h not in matched:
                    matched.append(h)
        else:
            unmatched.append(f)
    return matched, unmatched


def _load_inventory_sessions() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    inv = resolve_inventory_script()
    if not inv:
        return [], {"status": "absent"}
    rc, out, err = run_cmd([sys.executable, str(inv), "list", "--json", "--live"], timeout=15)
    if rc != 0 or not out.strip():
        return [], {"status": "degraded", "error": (err or f"exit {rc}")[:200]}
    try:
        data = json.loads(out)
        return list(data.get("sessions") or []), {"status": "ok"}
    except ValueError as exc:
        return [], {"status": "degraded", "error": str(exc)}


def _bind_transcript_for_block(
    *,
    cwd: str,
    tool_name: str,
    fg_pid: int | None,
    inv_sessions: list[dict[str, Any]],
) -> dict[str, Any]:
    if not inv_sessions or not cwd:
        return {"present": False, "unreadable": False}
    cwd_real = os.path.realpath(cwd) if os.path.isdir(cwd) else cwd
    candidates = []
    for s in inv_sessions:
        if tool_name and tool_name not in ("shell", "unknown") and s.get("tool") != tool_name:
            continue
        if fg_pid and s.get("pid") == fg_pid:
            return parse_transcript_summary(s.get("transcript"))
        sdir = s.get("spawn_dir") or ""
        sdir_real = os.path.realpath(sdir) if (sdir and os.path.isdir(sdir)) else sdir
        if sdir_real and sdir_real == cwd_real:
            candidates.append(s)
    if candidates:
        candidates.sort(key=lambda x: str(x.get("updated") or ""), reverse=True)
        # Filter Antigravity crash log UUIDs if multiple
        if tool_name == "agy":
            ids = [str(c.get("id") or "") for c in candidates]
            valid_ids = set(filter_agy_uuids(ids))
            for c in candidates:
                if str(c.get("id") or "") in valid_ids:
                    return parse_transcript_summary(c.get("transcript"))
        return parse_transcript_summary(candidates[0].get("transcript"))
    return {"present": False, "unreadable": False}


def _cmd_resolve(args: argparse.Namespace) -> int:
    caller = resolve_caller_identity()
    excluded = set(caller["excluded_blocks"])
    ok_ls, sessions, err_ls = list_sessions()
    if not ok_ls:
        return _err("REX_UNAVAILABLE", f"Failed to list Rex sessions: {err_ls}", exit_code=1)

    state_path = Path(args.state_file)
    state_existed = state_path.exists()
    state = _load_state(state_path, allow_create=True)

    target_session_ids: list[str] = []
    window_filters = set(args.window or [])
    unmatched_sessions: list[str] = []
    new_scope_mode = state.get("scope_mode") or "current_session"

    if args.all:
        new_scope_mode = "all_sessions"
        target_session_ids = [str(s["session_id"]) for s in sessions if s.get("session_id")]
    elif args.session:
        new_scope_mode = "selected_sessions"
        target_session_ids, unmatched_sessions = _resolve_session_ids(sessions, args.session)
        if not target_session_ids:
            return _err(
                "TARGET_NOT_FOUND",
                f"No Rex session matched: {', '.join(unmatched_sessions)}",
                details={"available_sessions": [s.get("label") or s.get("session_id") for s in sessions]},
                exit_code=1,
            )
    else:
        new_scope_mode = "subset_windows" if window_filters else "current_session"
        if not caller["session_id"]:
            return _err(
                "NO_CURRENT_SESSION",
                "Not running inside a Rex session ($REX_SESSION unset and rex whoami returned no session). Pass --session or --all.",
                details={"available_sessions": [s.get("label") or s.get("session_id") for s in sessions]},
                exit_code=1,
            )
        target_session_ids = [caller["session_id"]]

    resolved_targets: list[dict[str, Any]] = []
    errors: list[str] = []
    for sid in target_session_ids:
        ok_t, info, err_t = _extract_session_targets(
            sid, excluded_blocks=excluded, window_filters=window_filters or None
        )
        if not ok_t:
            errors.append(f"{sid}: {err_t}")
            continue
        resolved_targets.extend(info["targets"])

    # CR25: Report unmatched explicit --window filters without overwriting existing state!
    if window_filters and not resolved_targets and not errors:
        return _err(
            "TARGET_NOT_FOUND",
            f"No Rex window matched filter(s): {', '.join(sorted(window_filters))}",
            details={"session_ids": target_session_ids},
            exit_code=1,
        )

    # CR24: Merge enrolled session IDs & enrollment policy when adding targets to an existing watch!
    if state_existed:
        if new_scope_mode == "all_sessions":
            state["scope_mode"] = "all_sessions"
        merged_sids = list(dict.fromkeys(list(state.get("session_ids") or []) + target_session_ids))
        state["session_ids"] = merged_sids
        if not window_filters:
            state["enroll_new_windows"] = True
    else:
        state["scope_mode"] = new_scope_mode
        state["session_ids"] = target_session_ids
        state["enroll_new_windows"] = not bool(window_filters)

    # Optional --discover-pending: sweep OTHER Rex sessions for blocks currently waiting on approvals!
    pending_added: list[dict[str, Any]] = []
    if args.discover_pending:
        already_sids = set(target_session_ids)
        for s in sessions:
            sid = str(s.get("session_id") or "")
            if not sid or sid in already_sids:
                continue
            ok_t, info, _ = _extract_session_targets(sid, excluded_blocks=excluded)
            if not ok_t:
                continue
            for t in info["targets"]:
                ok_c, cap, _ = capture_block(sid, t["block_id"])
                if not ok_c:
                    continue
                cl = classify_capture(cap)
                if cl["state"].startswith("blocked_"):
                    t["discovered_pending"] = True
                    t["initial_state"] = cl["state"]
                    pending_added.append(t)
                    resolved_targets.append(t)

    # Probe CWDs of watched targets to check O4 observer CWD-in-worktree hazard.
    watched_cwds: list[str] = []
    for t in resolved_targets:
        ok_p, proc, _ = block_call(t["session_id"], t["block_id"], "process", timeout=8)
        pinfo = parse_process_rpc(proc) if ok_p else {"cwd": "", "tool": "unknown"}
        cwd = pinfo["cwd"]
        t["cwd"] = cwd
        t["tool"] = pinfo["tool"]
        if cwd:
            watched_cwds.append(cwd)

    cwd_hazard = check_observer_cwd_hazard(watched_cwds)

    pinned_wids: list[str] = list(state.get("pinned_window_ids") or []) if state_existed else []
    for t in resolved_targets:
        key = f"{t['session_id']}|{t['block_id']}"
        existing = state["targets"].get(key) or {}
        known_cwds = list(dict.fromkeys((existing.get("known_cwds") or []) + ([t["cwd"]] if t.get("cwd") else [])))
        state["targets"][key] = {
            **t,
            "known_cwds": known_cwds,
            "first_seen_at": existing.get("first_seen_at") or now_iso(),
        }
        if window_filters and t["window_id"] not in pinned_wids:
            pinned_wids.append(t["window_id"])
    state["pinned_window_ids"] = pinned_wids
    _save_state(state_path, state)

    out = {
        "ok": True,
        "scope_mode": state["scope_mode"],
        "caller": caller,
        "state_file": str(state_path),
        "target_count": len(resolved_targets),
        "targets": resolved_targets,
        "pending_discovered": pending_added,
        "unmatched_sessions": unmatched_sessions,
        "errors": errors,
        "observer_cwd_hazard": cwd_hazard,
    }
    sys.stdout.write(json.dumps(out, indent=2) + "\n")
    return 0


def _cmd_scan(args: argparse.Namespace, *, persist_state: bool = True) -> int:
    caller = resolve_caller_identity()
    excluded = set(caller["excluded_blocks"])
    state_path = Path(args.state_file)
    if not state_path.is_file():
        return _err("STATE_MISSING", f"State file not found: {state_path}. Run `resolve` first.", exit_code=1)
    state = _load_state(state_path, allow_create=False)

    # Refresh live topology to enroll newly added windows (if enabled) and detect closed windows.
    ok_ls, live_sessions, err_ls = list_sessions()
    rex_probe: dict[str, Any] = {"status": "ok" if ok_ls else "degraded", "error": err_ls}
    live_blocks_map: dict[str, dict[str, Any]] = {}
    failed_session_inspects: dict[str, str] = {}

    if ok_ls:
        sids_to_inspect = (
            [str(s["session_id"]) for s in live_sessions if s.get("session_id")]
            if state.get("scope_mode") == "all_sessions"
            else list(
                dict.fromkeys(
                    list(state.get("session_ids") or [])
                    + [t["session_id"] for t in (state.get("targets") or {}).values()]
                )
            )
        )
        pinned = set(state.get("pinned_window_ids") or [])
        enroll = bool(state.get("enroll_new_windows", True))
        watched_sids = set(state.get("session_ids") or [])

        for sid in sids_to_inspect:
            ok_t, info, err_t = _extract_session_targets(sid, excluded_blocks=excluded)
            if not ok_t:
                # T8: Track failed session inspection so targets are DEGRADED, never falsely `gone`!
                failed_session_inspects[sid] = err_t or "session inspect failed"
                continue
            for t in info["targets"]:
                key = f"{t['session_id']}|{t['block_id']}"
                live_blocks_map[key] = t
                if key not in state["targets"] and enroll and (
                    state.get("scope_mode") == "all_sessions" or sid in watched_sids
                ):
                    if not pinned or t["window_id"] in pinned:
                        state["targets"][key] = {
                            **t,
                            "known_cwds": [],
                            "first_seen_at": now_iso(),
                        }

    inv_sessions, inv_probe = _load_inventory_sessions()
    brot_objs, brot_probe = ([], {"status": "skipped"}) if args.no_brot else collect_brot_db()
    ps_ok, ps_children = collect_ps_children()

    # Pass 1: Capture every watched block & gather git/PR slugs needed for batched checks.
    per_target_raw: list[dict[str, Any]] = []
    git_cache: dict[str, dict[str, Any]] = {}
    repo_slugs: set[str] = set()
    mined_pr_refs: set[str] = set()
    wt_owner_windows: dict[str, set[tuple[str, str]]] = {}

    for key, tmeta in list((state.get("targets") or {}).items()):
        sid = tmeta["session_id"]
        bid = tmeta["block_id"]
        if bid in excluded:
            continue
        if not ok_ls:
            per_target_raw.append(
                {
                    "key": key,
                    "meta": tmeta,
                    "gone": False,
                    "capture_error": f"rex ls failed: {err_ls}",
                }
            )
            continue
        if sid in failed_session_inspects:
            # T8: Failed session inspection -> DEGRADED, never `gone`!
            per_target_raw.append(
                {
                    "key": key,
                    "meta": tmeta,
                    "gone": False,
                    "capture_error": f"rex session inspect failed: {failed_session_inspects[sid]}",
                }
            )
            continue
        live_t = live_blocks_map.get(key)
        if live_t is None:
            per_target_raw.append({"key": key, "meta": tmeta, "gone": True})
            continue

        if live_t:
            tmeta["session_label"] = live_t["session_label"]
            tmeta["window_label"] = live_t["window_label"]

        ok_c, cap_text, err_c = capture_block(sid, bid)
        ok_p, proc, _ = block_call(sid, bid, "process", timeout=8)
        ok_s, pstat_raw, _ = block_call(sid, bid, "program_status", timeout=8)

        pinfo = parse_process_rpc(proc) if ok_p else {"cwd": "", "fg_pid": None, "ch_pid": None, "tool": "unknown", "last_exit": None}
        cwd = pinfo["cwd"] or str(tmeta.get("cwd") or "")
        if cwd:
            tmeta["cwd"] = cwd
            known = tmeta.get("known_cwds") or []
            if cwd not in known:
                known.append(cwd)
                tmeta["known_cwds"] = known
        tool_name = pinfo["tool"] if pinfo["tool"] != "unknown" else tmeta.get("tool", "unknown")
        tmeta["tool"] = tool_name

        fg_pid = pinfo["fg_pid"]
        # T10: Derive real process activity + fail closed on failed process/ps reads!
        proc_activity = detect_active_work_process(
            pinfo, ps_children, process_probe_ok=ok_p, ps_ok=ps_ok
        )
        has_active_child = bool(proc_activity["active"])
        process_probe_ok = bool(proc_activity["probe_ok"])
        active_process_reason = str(proc_activity["reason"])

        pstate = ""
        if ok_s and isinstance(pstat_raw, dict):
            recs = pstat_raw.get("records") or []
            if recs and isinstance(recs[-1], dict):
                pstate = str(recs[-1].get("state") or "")

        if not ok_c:
            per_target_raw.append(
                {
                    "key": key,
                    "meta": tmeta,
                    "gone": False,
                    "capture_error": err_c,
                    "tool_name": tool_name,
                    "cwd": cwd,
                    "program_state": pstate,
                }
            )
            continue

        classified = classify_capture(
            cap_text,
            program_state=pstate,
            tool_name=tool_name,
            has_active_child=has_active_child,
        )
        ts = _bind_transcript_for_block(cwd=cwd, tool_name=tool_name, fg_pid=fg_pid, inv_sessions=inv_sessions)

        # Own git directories: live CWD and previously observed CWDs on THIS block.
        # Only fall back to mining paths from capture/transcript when live CWD is not itself a git repo
        # (e.g., parent workspace root like ~/c), avoiding cross-window worktree misattribution!
        own_dirs = list(dict.fromkeys(([cwd] if cwd else []) + list(tmeta.get("known_cwds") or [])))
        live_cwd_is_git = False
        if cwd:
            if cwd not in git_cache:
                git_cache[cwd] = inspect_git_dir(cwd)
            live_cwd_is_git = bool(git_cache[cwd].get("is_git"))
        candidate_dirs = list(own_dirs)
        if not live_cwd_is_git:
            for d in mine_existing_git_dirs(cap_text, limit=3) + list(ts.get("mined_git_dirs") or []):
                if d not in candidate_dirs:
                    candidate_dirs.append(d)

        # Mine PR refs from recent capture + transcript tail
        target_prs = set(mine_pr_refs(cap_text)) | set(ts.get("mined_prs") or [])
        # Also include any PR explicitly targeted in a gh pr merge command (T3)
        parsed_m = parse_merge_target(subject_safety_texts(classified))
        if parsed_m["has_merge"] and not parsed_m["ambiguous"] and parsed_m["repo_slug"] and parsed_m["pr_number"] is not None:
            target_prs.add(f"{parsed_m['repo_slug']}#{parsed_m['pr_number']}")
        mined_pr_refs |= target_prs

        git_infos: list[dict[str, Any]] = []
        for d in candidate_dirs:
            if d not in git_cache:
                git_cache[d] = inspect_git_dir(d)
            gi = git_cache[d]
            git_infos.append(gi)
            if gi.get("is_git") and gi.get("github_slug"):
                repo_slugs.add(gi["github_slug"])
            if gi.get("is_git") and gi.get("is_worktree") and gi.get("exists") and gi.get("toplevel"):
                real_top = os.path.realpath(gi["toplevel"])
                # T14 / CR26: Count DISTINCT (session_id, window_id) owners per worktree!
                wt_owner_windows.setdefault(real_top, set()).add((sid, str(tmeta.get("window_id") or bid)))

        per_target_raw.append(
            {
                "key": key,
                "meta": tmeta,
                "gone": False,
                "capture_error": "",
                "tool_name": tool_name,
                "cwd": cwd,
                "program_state": pstate,
                "program_status_probe_ok": ok_s,
                "has_active_child": has_active_child,
                "process_probe_ok": process_probe_ok,
                "active_process_reason": active_process_reason,
                "classified": classified,
                "transcript_summary": ts,
                "git_infos": git_infos,
                "target_prs": sorted(target_prs),
            }
        )

    # Batch GitHub PR lookup ONLY if at least one window is idle/exited or blocked on a merge command
    need_gh = (not args.no_gh) and any(
        (not r.get("gone") and not r.get("capture_error"))
        and (
            r["classified"]["state"] in ("idle_candidate", "exited")
            or "gh pr merge" in (r["classified"].get("subject") or "").lower()
            or any("gh pr merge" in o["text"].lower() for o in (r["classified"].get("options") or []))
        )
        for r in per_target_raw
    )
    if need_gh:
        prs_by_repo, gh_probe = collect_github_prs(repo_slugs, mined_pr_refs)
    else:
        prs_by_repo, gh_probe = {}, {"status": "skipped"}

    shared_wt_paths = {p for p, owners in wt_owner_windows.items() if len(owners) > 1}

    # Pass 2: Evaluate O2 policy and O3 done-gate per watched block
    items: list[dict[str, Any]] = []
    actionable_approvals: list[dict[str, Any]] = []
    held_escalations: list[dict[str, Any]] = []
    newly_done: list[dict[str, Any]] = []
    transcript_paths: list[str] = []

    for r in per_target_raw:
        key = r["key"]
        m = r["meta"]
        sid, slabel = m["session_id"], m["session_label"]
        wid, wlabel = m["window_id"], m["window_label"]
        bid = m["block_id"]

        if r.get("gone"):
            done_res = evaluate_window_done(
                session_label=slabel,
                window_label=wlabel,
                window_gone=True,
                stop_mode=args.stop_mode,
            )
            was_done = key in (state.get("completed_windows") or {})
            if done_res["done"] and not was_done:
                state["completed_windows"][key] = {
                    "completed_at": now_iso(),
                    "why_done": done_res["why_done"],
                    "evidence": done_res["evidence"],
                }
                newly_done.append({"key": key, "session_label": slabel, "window_label": wlabel, **done_res})
            items.append(
                {
                    "key": key,
                    "session_id": sid,
                    "session_label": slabel,
                    "window_id": wid,
                    "window_label": wlabel,
                    "block_id": bid,
                    "state": "gone",
                    "done": done_res["done"],
                    "done_evaluation": done_res,
                }
            )
            continue

        if r.get("capture_error"):
            # CR6: Clear any previously persisted completion when capture/inspect fails!
            state.get("completed_windows", {}).pop(key, None)
            done_res = evaluate_window_done(
                session_label=slabel,
                window_label=wlabel,
                pane_state="error",
                stop_mode=args.stop_mode,
                probes={"rex": {"status": "degraded", "error": r["capture_error"]}},
            )
            items.append(
                {
                    "key": key,
                    "session_id": sid,
                    "session_label": slabel,
                    "window_id": wid,
                    "window_label": wlabel,
                    "block_id": bid,
                    "state": "error",
                    "error": r["capture_error"],
                    "done": False,
                    "done_evaluation": done_res,
                }
            )
            continue

        cl = r["classified"]
        ts = r["transcript_summary"]
        if ts.get("path"):
            transcript_paths.append(ts["path"])

        # Match PRs belonging to this window:
        # 1) Always match by the window's own feature branch (authoritative).
        # 2) Fall back to mined PR URLs only when no branch match exists (e.g., after worktree cleanup).
        matched_prs: list[dict[str, Any]] = []
        seen_pr_keys: set[tuple[str, int]] = set()
        has_own_feature_branch = False
        for gi in r["git_infos"]:
            if gi.get("is_git") and gi.get("github_slug") and gi.get("branch") not in ("", "main", "master", "HEAD"):
                has_own_feature_branch = True
                slug = gi["github_slug"]
                br = gi["branch"]
                for pr in prs_by_repo.get(slug, []):
                    if pr.get("headRefName") == br:
                        pk = (slug, int(pr["number"]))
                        if pk not in seen_pr_keys:
                            seen_pr_keys.add(pk)
                            matched_prs.append(pr)
        if not matched_prs and not has_own_feature_branch:
            for ref in r["target_prs"]:
                slug, _, num_s = ref.partition("#")
                for pr in prs_by_repo.get(slug, []):
                    if str(pr.get("number")) == num_s:
                        pk = (slug, int(pr["number"]))
                        if pk not in seen_pr_keys:
                            seen_pr_keys.add(pk)
                            matched_prs.append(pr)

        # Match target PR for gh pr merge explicitly if named in command (T3), else match window's open PR
        primary_gi = next((g for g in r["git_infos"] if g.get("is_git") and g.get("exists")), None)
        parsed_merge = parse_merge_target(subject_safety_texts(cl))
        if parsed_merge["ambiguous"]:
            # Never resolve readiness for one guess of a wrapped PR number; policy HOLDs it.
            parsed_merge = {**parsed_merge, "pr_number": None}
        target_pr_for_merge = None
        if parsed_merge["has_merge"] and parsed_merge["pr_number"] is not None:
            m_slug = parsed_merge["repo_slug"] or (primary_gi.get("github_slug", "") if primary_gi else "")
            if m_slug:
                target_pr_for_merge = next(
                    (
                        p
                        for p in prs_by_repo.get(m_slug, [])
                        if p.get("number") == parsed_merge["pr_number"]
                    ),
                    None,
                )
        if target_pr_for_merge is None and not parsed_merge["has_merge"]:
            target_pr_for_merge = next(
                (p for p in matched_prs if str(p.get("state") or "").upper() == "OPEN"), None
            )
        elif target_pr_for_merge is None and parsed_merge["has_merge"] and parsed_merge["pr_number"] is None:
            target_pr_for_merge = next(
                (p for p in matched_prs if str(p.get("state") or "").upper() == "OPEN"), None
            )
        pr_readiness = check_pr_merge_readiness(target_pr_for_merge, git_info=primary_gi) if target_pr_for_merge else None

        policy = evaluate_approval_policy(
            cl,
            option_mode=args.option_mode,
            allow_merge=args.allow_merge,
            monitor_only=args.monitor_only,
            pr_merge_readiness=pr_readiness,
        )

        matched_brot = match_brot_objects_for_window(brot_objs, r["git_infos"])
        done_res = evaluate_window_done(
            session_label=slabel,
            window_label=wlabel,
            pane_state=cl["state"],
            stop_mode=args.stop_mode,
            has_active_child=r["has_active_child"],
            active_process_reason=r["active_process_reason"],
            process_probe_ok=r["process_probe_ok"],
            program_status_probe_ok=r["program_status_probe_ok"],
            program_state=r["program_state"],
            transcript_summary=ts,
            git_infos=r["git_infos"],
            shared_worktree_paths=shared_wt_paths,
            related_prs=matched_prs,
            matched_brot=matched_brot,
            probes={"rex": rex_probe, "inventory": inv_probe, "github": gh_probe, "brot": brot_probe},
            min_idle_seconds=args.min_idle_seconds,
        )

        was_done = key in (state.get("completed_windows") or {})
        if done_res["done"] and not was_done:
            state["completed_windows"][key] = {
                "completed_at": now_iso(),
                "why_done": done_res["why_done"],
                "evidence": done_res["evidence"],
            }
            newly_done.append({"key": key, "session_label": slabel, "window_label": wlabel, **done_res})
        elif not done_res["done"] and was_done:
            # Window became active again; unmark completion.
            state["completed_windows"].pop(key, None)

        item = {
            "key": key,
            "session_id": sid,
            "session_label": slabel,
            "window_id": wid,
            "window_label": wlabel,
            "block_id": bid,
            "tool": r["tool_name"],
            "cwd": r["cwd"],
            "state": cl["state"],
            "prompt_kind": cl["prompt_kind"],
            "subject": cl["subject"],
            "fingerprint": cl["fingerprint"],
            "options": cl["options"],
            "policy": policy,
            "pr_merge_readiness": pr_readiness,
            "done": done_res["done"],
            "done_evaluation": done_res,
            "tail_excerpt": cl["tail_excerpt"],
        }
        items.append(item)
        if policy["decision"] == "APPROVE":
            actionable_approvals.append(item)
        elif policy["decision"] == "HOLD":
            held_escalations.append(item)

    all_done = bool(items) and all(i["done"] for i in items)
    since_last_approval = round(time.time() - float(state.get("last_approval_epoch", time.time())), 1)
    idle_timeout_reached = (
        args.idle_timeout_minutes > 0
        and since_last_approval >= (args.idle_timeout_minutes * 60.0)
        and not actionable_approvals
        and all(i["state"] not in ("running",) for i in items)
    )

    # Recommend adaptive next cadence (O6)
    if all_done or idle_timeout_reached:
        recommended_wait = {"mode": "stop", "seconds": 0}
    elif actionable_approvals:
        recommended_wait = {"mode": "approve_now", "seconds": 0}
    elif items and all(i["done"] or i["policy"].get("decision") == "HOLD" for i in items if "policy" in i):
        recommended_wait = {"mode": "event_wait", "seconds": max(60, args.interval * 2)}
    else:
        recommended_wait = {"mode": "poll", "seconds": args.interval}

    if persist_state:
        _save_state(state_path, state)

    out = {
        "ok": True,
        "scanned_at": now_iso(),
        "watched_count": len(items),
        "done_count": sum(1 for i in items if i["done"]),
        "all_done": all_done,
        "idle_timeout_reached": idle_timeout_reached,
        "seconds_since_last_approval": since_last_approval,
        "actionable_approvals": actionable_approvals,
        "held_escalations": held_escalations,
        "newly_done": newly_done,
        "recommended_wait": recommended_wait,
        "transcript_paths": sorted(set(transcript_paths)),
        "probes": {
            "rex": rex_probe,
            "inventory": inv_probe,
            "github": gh_probe,
            "brot": brot_probe,
        },
        "items": items,
    }
    sys.stdout.write(json.dumps(out, indent=2) + "\n")
    return 0


def _cmd_approve(args: argparse.Namespace) -> int:
    state_path = Path(args.state_file)
    state = _load_state(state_path, allow_create=True)
    key = f"{args.session_id}|{args.block_id}"
    meta = (state.get("targets") or {}).get(key) or {}
    slabel = args.session_label or meta.get("session_label") or args.session_id
    wlabel = args.window_label or meta.get("window_label") or args.window_id or args.block_id
    wid = args.window_id or meta.get("window_id") or ""

    pr_readiness = None
    if args.allow_merge and args.pr_readiness_json:
        try:
            pr_readiness = json.loads(args.pr_readiness_json)
        except ValueError as exc:
            return _err("USAGE_ERROR", f"Invalid --pr-readiness-json: {exc}", exit_code=2)

    res = execute_verified_approval(
        session_id=args.session_id,
        session_label=slabel,
        window_id=wid,
        window_label=wlabel,
        block_id=args.block_id,
        expected_fingerprint=args.fingerprint,
        option_mode=args.option_mode,
        allow_merge=args.allow_merge,
        pr_merge_readiness=pr_readiness,
        target_cwd=str(meta.get("cwd") or ""),
        dry_run=args.dry_run,
    )
    persistence_failed = False
    if res.get("ok") and res.get("status") == "APPROVED":
        state["last_approval_epoch"] = time.time()
        state["approval_count"] = int(state.get("approval_count", 0)) + 1
        state.setdefault("approvals", []).append(
            {
                "timestamp": res["timestamp"],
                "session_label": slabel,
                "window_label": wlabel,
                "block_id": args.block_id,
                "prompt_summary": res["prompt_summary"],
                "option_number": res["option_number"],
                "option_text": res["option_text"],
                "verified_cleared": res["verified_cleared"],
            }
        )
        # CR9: Preserve approval receipt and sent-key outcome even if state persistence fails!
        try:
            _save_state(state_path, state)
        except OSError as exc:
            persistence_failed = True
            res["persistence_error"] = str(exc)

    sys.stdout.write(json.dumps(res, indent=2) + "\n")
    if persistence_failed:
        return 1
    if not res.get("ok"):
        return 3 if res.get("status") in (
            "DRIFTED",
            "CURSOR_MISMATCH",
            "POLICY_HELD",
            "REFUSED_SELF",
            "UNSAFE_OPTION",
            "MISSING_FINGERPRINT",
        ) else 1
    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    state_path = Path(args.state_file)
    if not state_path.is_file():
        return _err("STATE_MISSING", f"State file not found: {state_path}", exit_code=1)
    state = _load_state(state_path, allow_create=False)
    out = {
        "ok": True,
        "state_file": str(state_path),
        "scope_mode": state.get("scope_mode"),
        "target_count": len(state.get("targets") or {}),
        "completed_count": len(state.get("completed_windows") or {}),
        "approval_count": state.get("approval_count", 0),
        "seconds_since_last_approval": round(
            time.time() - float(state.get("last_approval_epoch", time.time())), 1
        ),
        "completed_windows": state.get("completed_windows") or {},
        "recent_approvals": (state.get("approvals") or [])[-10:],
    }
    sys.stdout.write(json.dumps(out, indent=2) + "\n")
    return 0


def _cmd_wait(args: argparse.Namespace) -> int:
    try:
        res = wait_for_transcript_activity(args.transcript or [], timeout_seconds=args.timeout)
    except ValueError as exc:
        return _err("USAGE_ERROR", str(exc), exit_code=2)
    sys.stdout.write(json.dumps(res, indent=2) + "\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = _JsonArgumentParser(
        prog="session-observe",
        description="Accuracy-first Rex session observer CLI (O1–O6).",
        allow_abbrev=False,
    )
    p.add_argument("--version", action="version", version=f"session-observe {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    c_res = sub.add_parser("resolve", help="Resolve watched Rex targets and initialize state.", allow_abbrev=False)
    c_res.add_argument("--state-file", required=True, help="Path to private observer state.json.")
    c_res.add_argument("--session", action="append", default=[], help="Target Rex session label or ID (repeatable).")
    c_res.add_argument("--window", action="append", default=[], help="Target Rex window label or ID (repeatable).")
    c_res.add_argument("--all", action="store_true", help="Watch all open Rex sessions (excluding self).")
    c_res.add_argument("--discover-pending", action="store_true", help="Also scan other Rex sessions for blocked windows and add them.")

    c_sc = sub.add_parser("scan", help="Scan watched blocks, evaluate O2 approval policy and O3 done gate.", allow_abbrev=False)
    c_sc.add_argument("--state-file", required=True, help="Path to private observer state.json.")
    c_sc.add_argument("--option-mode", choices=("hybrid", "option1", "option2"), default="hybrid", help="Approval option mode (default hybrid).")
    c_sc.add_argument("--allow-merge", action="store_true", help="Allow verified PR/merge/cleanup approvals.")
    c_sc.add_argument("--monitor-only", action="store_true", help="Strictly read-only; never approve prompts.")
    c_sc.add_argument("--stop-mode", choices=("work_completed", "stop_on_idle", "until_closed"), default="work_completed", help="Completion gate mode (default work_completed).")
    c_sc.add_argument("--interval", type=int, default=30, help="Base polling interval in seconds (default 30).")
    c_sc.add_argument("--min-idle-seconds", type=float, default=60.0, help="Minimum transcript quiet seconds before idle qualifies (default 60).")
    c_sc.add_argument(
        "--idle-timeout",
        "--idle-timeout-minutes",
        dest="idle_timeout_minutes",
        type=float,
        default=0.0,
        help="Optional inactivity stop ceiling in minutes (0 = disabled).",
    )
    c_sc.add_argument("--no-gh", action="store_true", help="Skip GitHub PR lookups (marks github probe skipped).")
    c_sc.add_argument("--no-brot", action="store_true", help="Skip read-only brot.db inspection.")

    c_app = sub.add_parser("approve", help="Execute O1-verified approval on one Rex block and emit receipt.", allow_abbrev=False)
    c_app.add_argument("--state-file", required=True, help="Path to private observer state.json.")
    c_app.add_argument("--session-id", required=True, help="Exact Rex session ID.")
    c_app.add_argument("--block-id", required=True, help="Exact Rex block ID.")
    c_app.add_argument("--fingerprint", required=True, help="Expected prompt fingerprint from scan (O1 lock).")
    c_app.add_argument("--session-label", default="", help="Optional session label for receipt.")
    c_app.add_argument("--window-id", default="", help="Optional window ID.")
    c_app.add_argument("--window-label", default="", help="Optional window label for receipt.")
    c_app.add_argument("--option-mode", choices=("hybrid", "option1", "option2"), default="hybrid", help="Approval option mode (default hybrid).")
    c_app.add_argument("--allow-merge", action="store_true", help="Authorize verified PR/merge/cleanup approval.")
    c_app.add_argument("--pr-readiness-json", default="", help="JSON object from scan pr_merge_readiness for gh pr merge verification.")
    c_app.add_argument("--dry-run", action="store_true", help="Verify O1/O2 gates without sending any keystrokes.")

    c_cd = sub.add_parser("check-done", help="Inspect O3 completion verdicts and evidence for all watched windows.", allow_abbrev=False)
    c_cd.add_argument("--state-file", required=True, help="Path to private observer state.json.")
    c_cd.add_argument("--stop-mode", choices=("work_completed", "stop_on_idle", "until_closed"), default="work_completed", help="Completion gate mode (default work_completed).")
    c_cd.add_argument("--min-idle-seconds", type=float, default=60.0, help="Minimum transcript quiet seconds (default 60).")
    c_cd.add_argument("--no-gh", action="store_true", help="Skip GitHub PR lookups.")
    c_cd.add_argument("--no-brot", action="store_true", help="Skip brot.db inspection.")

    c_st = sub.add_parser("status", help="Read summary of observer state.json.", allow_abbrev=False)
    c_st.add_argument("--state-file", required=True, help="Path to private observer state.json.")

    c_wt = sub.add_parser("wait", help="Bounded event-driven wait on watched transcript files.", allow_abbrev=False)
    c_wt.add_argument("--transcript", action="append", default=[], help="Transcript file path to watch (repeatable).")
    c_wt.add_argument("--timeout", type=float, default=60.0, help="Max wait seconds (default 60).")

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "resolve":
            return _cmd_resolve(args)
        if args.command == "scan":
            return _cmd_scan(args)
        if args.command == "approve":
            return _cmd_approve(args)
        if args.command == "check-done":
            # CR10: Read-only snapshot so on-demand check-done never swallows scan's newly_done!
            args.option_mode = "hybrid"
            args.allow_merge = False
            args.monitor_only = True
            args.interval = 30
            args.idle_timeout_minutes = 0.0
            return _cmd_scan(args, persist_state=False)
        if args.command == "status":
            return _cmd_status(args)
        if args.command == "wait":
            return _cmd_wait(args)
        return _err("USAGE_ERROR", f"Unknown command: {args.command}", exit_code=2)
    except StateCorruptError as exc:
        return _err("STATE_CORRUPT", str(exc), exit_code=1)
    except (OSError, RuntimeError, ValueError) as exc:
        return _err("RUNTIME_ERROR", str(exc), exit_code=1)
