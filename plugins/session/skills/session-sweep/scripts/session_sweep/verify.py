"""Deterministic post-classification accuracy gate (Invariants G1–G5).

Validates semantic subagent verdicts against collected objective facts before
any report is shown to the user. Auto-downgrades unsafe verdicts (fail-closed)
and records explicit overrides, violations, caveats, and fingerprints.
"""
from __future__ import annotations

from typing import Any

VALID_BUCKETS = {
    "SAFE_TO_CLOSE",
    "ONLY_MERGING_LEFT",
    "ONLY_MERGING_READY",
    "ONLY_MERGING_PREP",
    "ONLY_CLEANUP_LEFT",
    "BLOCKED_ON_QUESTIONS",
    "BLOCKED_ON_MANUAL_STEPS",
    "ACTIVE_IN_PROGRESS",
}


def build_window_fingerprint(
    window: dict[str, Any],
    git_by_path: dict[str, dict[str, Any]],
    prs_by_repo: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    """Capture a lightweight fingerprint to detect drift before Phase 2 execution."""
    block_fps = []
    for b in window["blocks"]:
        gi = git_by_path.get(b.get("cwd") or "")
        ts = b.get("transcript_summary") or {}
        block_fps.append(
            {
                "block_id": b["block_id"],
                "program_state": b.get("program_state", ""),
                "program_updated_at": b.get("program_updated_at", ""),
                "transcript_path": ts.get("path"),
                "transcript_mtime": ts.get("mtime"),
                "cwd": b.get("cwd", ""),
                "git_head": gi.get("head_oid") if gi and gi.get("is_git") else None,
                "git_branch": gi.get("branch") if gi and gi.get("is_git") else None,
                "git_dirty_hash": gi.get("dirty_hash") if gi and gi.get("is_git") else None,
            }
        )
    pr_fps = []
    for ref in window.get("related_pr_refs", []):
        slug, _, num_s = ref.partition("#")
        for pr in prs_by_repo.get(slug, []):
            if str(pr.get("number")) == num_s:
                pr_fps.append(
                    {
                        "ref": ref,
                        "state": pr.get("state"),
                        "head_oid": pr.get("headRefOid"),
                        "mergeable": pr.get("mergeable"),
                        "unresolved_thread_count": pr.get("unresolved_thread_count", 0),
                    }
                )
    return {
        "session_id": window["session_id"],
        "window_id": window["window_id"],
        "blocks": block_fps,
        "prs": pr_fps,
    }


def _find_window_open_prs(
    window: dict[str, Any],
    git_by_path: dict[str, dict[str, Any]],
    prs_by_repo: dict[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    """Return OPEN PRs matched to this window's own branch (or explicitly referenced PRs)."""
    branch_prs: list[dict[str, Any]] = []
    seen: set[tuple[str, int]] = set()
    for b in window["blocks"]:
        gi = git_by_path.get(b.get("cwd") or "")
        if gi and gi.get("is_git"):
            slug = gi.get("github_slug", "")
            br = gi.get("branch", "")
            if slug and br and br not in ("main", "master", "HEAD"):
                for pr in prs_by_repo.get(slug, []):
                    if pr.get("headRefName") == br and pr.get("state") == "OPEN":
                        key = (slug, int(pr["number"]))
                        if key not in seen:
                            seen.add(key)
                            branch_prs.append(pr)
    return branch_prs


def classify_merge_subbucket(
    window: dict[str, Any],
    open_prs: list[dict[str, Any]],
    git_by_path: dict[str, dict[str, Any]],
    migration_collision_prs: set[tuple[str, int]],
) -> tuple[str, list[str]]:
    """Guarantee G2: Mechanically split ONLY_MERGING_LEFT into 2a READY vs 2b PREP."""
    prep_reasons: list[str] = []
    if not open_prs:
        # Uncommitted / unpushed work ready to PR & merge (e.g. local branch not pushed yet)
        prep_reasons.append("No open PR yet (commit/push/PR creation needed)")
        return "ONLY_MERGING_PREP", prep_reasons

    for b in window["blocks"]:
        gi = git_by_path.get(b.get("cwd") or "")
        if gi and gi.get("is_git") and gi.get("dirty_count", 0) > 0:
            prep_reasons.append(f"Working tree has {gi['dirty_count']} uncommitted file(s)")

    for pr in open_prs:
        ref = f"{pr['repo']}#{pr['number']}"
        if pr.get("isDraft"):
            prep_reasons.append(f"{ref} is still a draft PR")
        mergeable = str(pr.get("mergeable") or "").upper()
        mstate = str(pr.get("mergeStateStatus") or "").upper()
        if mergeable == "CONFLICTING" or mstate == "DIRTY":
            prep_reasons.append(f"{ref} has merge conflicts (needs rebase)")
        elif mergeable not in ("MERGEABLE",):
            prep_reasons.append(f"{ref} mergeability is {mergeable or 'UNKNOWN'}")
        unres = int(pr.get("unresolved_thread_count") or 0)
        if unres > 0:
            prep_reasons.append(f"{ref} has {unres} unresolved review thread(s)")
        failing = pr.get("failing_checks") or []
        pending = pr.get("pending_checks") or []
        if failing:
            prep_reasons.append(f"{ref} has failing check(s): {', '.join(failing[:4])}")
        if pending:
            prep_reasons.append(f"{ref} has pending check(s): {', '.join(pending[:4])}")
        if (pr["repo"], int(pr["number"])) in migration_collision_prs:
            prep_reasons.append(f"{ref} touches SQLite/DB migrations colliding with another open PR")

    if prep_reasons:
        return "ONLY_MERGING_PREP", prep_reasons
    return "ONLY_MERGING_READY", []


def verify_verdicts(
    facts: dict[str, Any],
    verdicts_input: dict[str, Any] | list[dict[str, Any]],
) -> dict[str, Any]:
    """Run hard accuracy invariants G1–G5 and produce verified.json."""
    windows = facts.get("windows") or []
    git_by_path = facts.get("git_by_path") or {}
    prs_by_repo = facts.get("prs_by_repo") or {}
    probes = facts.get("probes") or {}
    collisions = facts.get("collisions") or {}

    raw_verdicts = verdicts_input.get("verdicts", verdicts_input) if isinstance(verdicts_input, dict) else verdicts_input
    verdict_by_idx: dict[int, dict[str, Any]] = {}
    violations: list[dict[str, Any]] = []
    overrides: list[dict[str, Any]] = []

    for v in raw_verdicts:
        if not isinstance(v, dict) or "index" not in v:
            violations.append({"rule": "G4_SCHEMA", "message": f"Malformed verdict entry: {v!r}"})
            continue
        idx = int(v["index"])
        if idx in verdict_by_idx:
            violations.append({"rule": "G4_DUPLICATE", "index": idx, "message": f"Duplicate verdict for window #{idx}"})
            continue
        verdict_by_idx[idx] = dict(v)

    # Merge Tier-0 deterministic defaults where subagent omitted a Tier-0 settled window.
    expected_indices = {int(w["index"]) for w in windows}
    for w in windows:
        idx = int(w["index"])
        if idx not in verdict_by_idx and w.get("tier0"):
            t0 = w["tier0"]
            verdict_by_idx[idx] = {
                "index": idx,
                "bucket": t0["bucket"],
                "summary": t0["reason"],
                "evidence": f"Tier-0 deterministic rule: {t0['rule']}",
                "remaining": "None — ready to close" if t0["bucket"] == "SAFE_TO_CLOSE" else t0["reason"],
                "confidence": "high",
                "source": "tier0",
            }

    # G4: Exact partition check (no missing, no extra indices).
    missing = sorted(expected_indices - set(verdict_by_idx.keys()))
    extra = sorted(set(verdict_by_idx.keys()) - expected_indices)
    if missing:
        violations.append({"rule": "G4_MISSING", "indices": missing, "message": f"Missing verdicts for windows: {missing}"})
    if extra:
        violations.append({"rule": "G4_EXTRA", "indices": extra, "message": f"Unknown window indices in verdicts: {extra}"})

    shared_worktrees: dict[str, list[int]] = collisions.get("shared_worktrees") or {}
    dirty_shared_cwds: set[str] = {d["cwd"] for d in (collisions.get("dirty_shared_checkouts") or [])}
    migration_collision_prs: set[tuple[str, int]] = set()
    for mc in collisions.get("migration_collisions") or []:
        repo = mc["repo"]
        for pr in mc.get("prs") or []:
            migration_collision_prs.add((repo, int(pr["number"])))

    gh_degraded = (probes.get("github") or {}).get("status") in ("degraded", "error")
    gh_errors = (probes.get("github") or {}).get("errors") or {}

    verified_items: list[dict[str, Any]] = []
    fingerprints: dict[str, Any] = {}

    for w in windows:
        idx = int(w["index"])
        v = verdict_by_idx.get(idx)
        if v is None:
            continue

        bucket = str(v.get("bucket") or "").strip().upper()
        if bucket not in VALID_BUCKETS:
            violations.append({"rule": "G4_INVALID_BUCKET", "index": idx, "message": f"Invalid bucket {bucket!r}"})
            bucket = "BLOCKED_ON_QUESTIONS"

        orig_bucket = bucket
        window_overrides: list[dict[str, Any]] = []
        caveats: list[str] = list(v.get("caveats") or [])
        superseded_by = v.get("superseded_by")
        dirty_owned_elsewhere = bool(v.get("dirty_owned_by_other_window"))

        open_prs = _find_window_open_prs(w, git_by_path, prs_by_repo)
        self_window = bool((w.get("tier0") or {}).get("rule") == "SELF_WINDOW")

        # Gather per-window objective signals across all blocks
        has_blocked_modal = any(b.get("program_state") == "blocked" for b in w["blocks"])
        has_live_transcript = any(
            isinstance((b.get("transcript_summary") or {}).get("age_seconds"), (int, float))
            and b["transcript_summary"]["age_seconds"] < 60
            for b in w["blocks"]
        )
        has_recent_transcript = any(
            isinstance((b.get("transcript_summary") or {}).get("age_seconds"), (int, float))
            and b["transcript_summary"]["age_seconds"] < 120
            for b in w["blocks"]
        )
        has_unreadable_transcript = any((b.get("transcript_summary") or {}).get("unreadable") for b in w["blocks"])
        has_nested_mux = any(
            any(a.get("kind") == "nested_multiplexer" for a in (b.get("anomalies") or [])) for b in w["blocks"]
        )
        listening_ports = [a for b in w["blocks"] for a in (b.get("anomalies") or []) if a.get("kind") == "listening_port"]
        stuck_pollers = [a for b in w["blocks"] for a in (b.get("anomalies") or []) if a.get("kind") == "stuck_poller"]
        unsent_drafts = [b["unsent_draft"] for b in w["blocks"] if b.get("unsent_draft")]

        sole_worktrees: list[dict[str, Any]] = []
        owned_dirty_cwds: list[dict[str, Any]] = []
        unpushed_branches: list[dict[str, Any]] = []
        touched_gh_degraded = False

        for b in w["blocks"]:
            cwd = b.get("cwd") or ""
            gi = git_by_path.get(cwd)
            if not gi or not gi.get("is_git"):
                continue
            slug = gi.get("github_slug", "")
            if gh_degraded and (not slug or slug in gh_errors or not prs_by_repo):
                touched_gh_degraded = True
            if gi.get("is_worktree") and gi.get("exists"):
                owners = shared_worktrees.get(gi["toplevel"], [idx])
                if len(owners) == 1:
                    sole_worktrees.append(gi)
                elif not superseded_by:
                    caveats.append(f"Shares worktree {gi['toplevel']} with windows {owners}")
            if gi.get("dirty_count", 0) > 0:
                if cwd in dirty_shared_cwds and dirty_owned_elsewhere:
                    caveats.append(f"Do not clean dirty files in {cwd} — attributed to another window")
                else:
                    owned_dirty_cwds.append(gi)
            if gi.get("ahead", 0) > 0 and not gi.get("is_ancestor_of_origin_default") and not superseded_by:
                unpushed_branches.append(gi)

        live_brot = [bo for bo in (w.get("brot_objects") or []) if bo.get("exists_on_disk") is not False]

        # Attach mandatory side-effect caveats
        for lp in listening_ports:
            caveats.append(f"Closing stops background listening server ({lp.get('socket')}, PID {lp.get('pid')})")
        for sp in stuck_pollers:
            caveats.append(f"Has long-running child poller (PID {sp.get('pid')}, etime {sp.get('etime')})")

        # G5: Degraded-probe honesty (forbids SAFE_TO_CLOSE when required probes failed)
        if bucket == "SAFE_TO_CLOSE":
            if has_unreadable_transcript:
                bucket = "BLOCKED_ON_QUESTIONS"
                window_overrides.append(
                    {
                        "rule": "G5_DEGRADED_TRANSCRIPT",
                        "from": orig_bucket,
                        "to": bucket,
                        "reason": "⚠ Unreadable transcript — refusing SAFE_TO_CLOSE without verified state",
                    }
                )
            elif touched_gh_degraded and any(
                (git_by_path.get(b.get("cwd") or "") or {}).get("is_worktree") for b in w["blocks"]
            ):
                bucket = "BLOCKED_ON_QUESTIONS"
                window_overrides.append(
                    {
                        "rule": "G5_DEGRADED_GITHUB",
                        "from": orig_bucket,
                        "to": bucket,
                        "reason": "⚠ GitHub PR probe degraded — refusing SAFE_TO_CLOSE on worktree branch",
                    }
                )

        # G1: Fail-closed SAFE_TO_CLOSE invariants
        if bucket == "SAFE_TO_CLOSE":
            if self_window or has_live_transcript or has_nested_mux:
                bucket = "ACTIVE_IN_PROGRESS"
                window_overrides.append(
                    {
                        "rule": "G1_LIVE_ACTIVITY",
                        "from": orig_bucket,
                        "to": bucket,
                        "reason": "Window is actively running (self window, transcript <60s, or nested multiplexer)",
                    }
                )
            elif has_blocked_modal:
                bucket = "BLOCKED_ON_MANUAL_STEPS"
                window_overrides.append(
                    {
                        "rule": "G1_BLOCKED_MODAL",
                        "from": orig_bucket,
                        "to": bucket,
                        "reason": "Live agent blocked/permission modal present — refusing SAFE_TO_CLOSE",
                    }
                )
            elif open_prs and not superseded_by:
                bucket = "ONLY_MERGING_LEFT"
                window_overrides.append(
                    {
                        "rule": "G1_OPEN_PR",
                        "from": orig_bucket,
                        "to": bucket,
                        "reason": f"Branch has open PR(s): {', '.join(p['repo'] + '#' + str(p['number']) for p in open_prs)}",
                    }
                )
            elif sole_worktrees or owned_dirty_cwds or live_brot:
                bucket = "ONLY_CLEANUP_LEFT"
                reasons = []
                if sole_worktrees:
                    reasons.append(f"sole worktree still on disk ({sole_worktrees[0]['toplevel']})")
                if owned_dirty_cwds:
                    reasons.append(f"{owned_dirty_cwds[0]['dirty_count']} dirty file(s) in {owned_dirty_cwds[0]['path']}")
                if live_brot:
                    reasons.append(f"{len(live_brot)} active brot.db object(s)")
                window_overrides.append(
                    {
                        "rule": "G1_UNCLAIMED_LOOSE_ENDS",
                        "from": orig_bucket,
                        "to": bucket,
                        "reason": "Refusing SAFE_TO_CLOSE: " + "; ".join(reasons),
                    }
                )
            elif unpushed_branches:
                bucket = "BLOCKED_ON_QUESTIONS"
                window_overrides.append(
                    {
                        "rule": "G1_UNPUSHED_COMMITS",
                        "from": orig_bucket,
                        "to": bucket,
                        "reason": f"Unmerged/unpushed commits ahead of default branch ({unpushed_branches[0]['ahead']} ahead on {unpushed_branches[0]['branch']})",
                    }
                )
            elif unsent_drafts and not v.get("unsent_draft_acknowledged"):
                caveats.append(f"Unsent prompt-box draft detected: {unsent_drafts[0]!r}")

        # G3: No heartbeat phantom-actives
        if bucket == "ACTIVE_IN_PROGRESS" and not (
            self_window
            or has_recent_transcript
            or has_nested_mux
            or any(b.get("program_state") == "working" and b.get("fg_pid") for b in w["blocks"] if not (b.get("transcript_summary") or {}).get("present"))
            or bool(v.get("verified_active_worker"))
        ):
            # If a transcript IS present and >120s stale, program_status/heartbeat alone cannot prove ACTIVE.
            bucket = "BLOCKED_ON_QUESTIONS"
            window_overrides.append(
                {
                    "rule": "G3_HEARTBEAT_PHANTOM_ACTIVE",
                    "from": orig_bucket,
                    "to": bucket,
                    "reason": "Transcript is >120s idle with no verified active worker — downgraded from ACTIVE_IN_PROGRESS",
                }
            )

        # G2: Mechanical 2a vs 2b merge sub-bucket split
        merge_prep_reasons: list[str] = []
        if bucket in ("ONLY_MERGING_LEFT", "ONLY_MERGING_READY", "ONLY_MERGING_PREP"):
            computed_sub, merge_prep_reasons = classify_merge_subbucket(
                w, open_prs, git_by_path, migration_collision_prs
            )
            if bucket != computed_sub and bucket != "ONLY_MERGING_LEFT":
                window_overrides.append(
                    {
                        "rule": "G2_MERGE_SUBBUCKET",
                        "from": bucket,
                        "to": computed_sub,
                        "reason": "; ".join(merge_prep_reasons) if merge_prep_reasons else "All merge readiness checks passed",
                    }
                )
            bucket = computed_sub

        for ov in window_overrides:
            ov["index"] = idx
            overrides.append(ov)

        fp = build_window_fingerprint(w, git_by_path, prs_by_repo)
        fingerprints[str(idx)] = fp

        verified_items.append(
            {
                "index": idx,
                "session_id": w["session_id"],
                "session_label": w["session_label"],
                "window_id": w["window_id"],
                "window_label": w["window_label"],
                "pane_count": len(w["blocks"]),
                "block_ids": [b["block_id"] for b in w["blocks"]],
                "cwds": [b["cwd"] for b in w["blocks"]],
                "bucket": bucket,
                "original_bucket": orig_bucket,
                "overrides": window_overrides,
                "summary": v.get("summary") or "",
                "evidence": v.get("evidence") or "",
                "remaining": v.get("remaining") or ("; ".join(merge_prep_reasons) if merge_prep_reasons else ""),
                "merge_prep_reasons": merge_prep_reasons,
                "open_prs": [f"{p['repo']}#{p['number']}" for p in open_prs],
                "caveats": list(dict.fromkeys(caveats)),
                "confidence": v.get("confidence", "high"),
            }
        )

    # Whole-session retirement analysis
    by_session: dict[str, list[dict[str, Any]]] = {}
    for item in verified_items:
        by_session.setdefault(item["session_label"], []).append(item)
    retire_immediate = [
        {"session_label": sl, "indices": [i["index"] for i in items]}
        for sl, items in by_session.items()
        if items and all(i["bucket"] == "SAFE_TO_CLOSE" for i in items)
    ]
    retire_after_cleanup = [
        {"session_label": sl, "indices": [i["index"] for i in items]}
        for sl, items in by_session.items()
        if items
        and any(i["bucket"] == "ONLY_CLEANUP_LEFT" for i in items)
        and all(i["bucket"] in ("SAFE_TO_CLOSE", "ONLY_CLEANUP_LEFT") for i in items)
    ]

    # Global cross-window caveats summary
    global_caveats: list[str] = []
    for dc in collisions.get("dirty_shared_checkouts") or []:
        global_caveats.append(
            f"Shared dirty checkout {dc['cwd']} ({dc['dirty_count']} dirty files) across windows {dc['window_indices']}"
        )
    for wt, idxs in shared_worktrees.items():
        global_caveats.append(f"Shared worktree {wt} across windows {idxs} — preserve until final owner finishes")
    for mc in collisions.get("migration_collisions") or []:
        pr_nums = ", ".join(f"#{p['number']}" for p in mc["prs"])
        global_caveats.append(f"Migration collision in {mc['repo']} across open PRs {pr_nums} — merge sequentially")
    for ca in collisions.get("active_churn_alerts") or []:
        global_caveats.append(
            f"Churn alert on #{ca['index']} ({ca['session_label']} :: {ca['window_label']}): {ca['ahead_commits']} unpushed commits, {ca['process_etime_seconds']//3600}h elapsed"
        )
    if gh_degraded:
        global_caveats.append(f"⚠ GitHub probe degraded: {probes.get('github')}")
    brot_total = (facts.get("summary") or {}).get("brot_active_total", 0)
    if brot_total:
        global_caveats.append(f"brot.db reports {brot_total} non-cleaned object(s) globally — run `brot doctor --fix` after cleanup")

    bucket_counts: dict[str, list[int]] = {
        "SAFE_TO_CLOSE": [],
        "ONLY_MERGING_READY": [],
        "ONLY_MERGING_PREP": [],
        "ONLY_CLEANUP_LEFT": [],
        "BLOCKED_ON_QUESTIONS": [],
        "BLOCKED_ON_MANUAL_STEPS": [],
        "ACTIVE_IN_PROGRESS": [],
    }
    for item in verified_items:
        bucket_counts.setdefault(item["bucket"], []).append(item["index"])

    return {
        "ok": len(violations) == 0,
        "schema_version": 1,
        "collected_at": facts.get("collected_at"),
        "summary": {
            "session_count": len(by_session),
            "window_count": len(verified_items),
            "bucket_counts": {k: len(v) for k, v in bucket_counts.items()},
            "bucket_indices": bucket_counts,
            "override_count": len(overrides),
            "violation_count": len(violations),
        },
        "whole_session_retirements": {
            "immediate": retire_immediate,
            "after_cleanup": retire_after_cleanup,
        },
        "global_caveats": global_caveats,
        "overrides": overrides,
        "violations": violations,
        "items": verified_items,
        "fingerprints": fingerprints,
    }
