"""Pre-action freshness gate, reversible patch backup, and Markdown renderer."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .collect import inspect_git_dir, run_cmd


def check_fresh(verified: dict[str, Any], indices: list[int]) -> dict[str, Any]:
    """Guarantee G6: Re-verify live Rex, transcript, git, and PR fingerprints before acting."""
    rex_exe = shutil.which("rex")
    rex_prefix = [rex_exe, "--autostart=false"] if rex_exe else None
    gh_exe = shutil.which("gh")

    fps = verified.get("fingerprints") or {}
    items_by_idx = {int(i["index"]): i for i in (verified.get("items") or [])}

    live_windows_cache: dict[str, set[str]] = {}
    safe_to_act: list[int] = []
    drifted: list[dict[str, Any]] = []
    missing_indices: list[int] = []

    for idx in indices:
        fp = fps.get(str(idx))
        item = items_by_idx.get(idx)
        if not fp or not item:
            missing_indices.append(idx)
            continue
        changes: list[str] = []
        sid = fp["session_id"]
        wid = fp["window_id"]

        # 1. Verify Rex window still exists and check block program_status
        if rex_prefix:
            if sid not in live_windows_cache:
                rc, out, _ = run_cmd(rex_prefix + ["window", "ls", "-s", sid, "--json"], timeout=10)
                if rc == 0 and out.strip():
                    try:
                        wd = json.loads(out)
                        wlist = wd if isinstance(wd, list) else wd.get("windows", [])
                        live_windows_cache[sid] = {w["window_id"] for w in wlist}
                    except ValueError:
                        live_windows_cache[sid] = set()
                else:
                    live_windows_cache[sid] = set()
            if wid not in live_windows_cache[sid]:
                changes.append("Rex window no longer exists (already closed)")
            else:
                for bfp in fp.get("blocks", []):
                    bid = bfp["block_id"]
                    rc, out, _ = run_cmd(
                        rex_prefix + ["block", "call", "-s", sid, "-b", bid, "program_status"], timeout=10
                    )
                    if rc == 0 and out.strip():
                        try:
                            recs = json.loads(out).get("records") or []
                            cur = recs[-1] if recs else {}
                            cur_upd = cur.get("updated_at", "")
                            cur_st = cur.get("state", "")
                            if cur_upd != bfp.get("program_updated_at", "") or cur_st == "working":
                                changes.append(
                                    f"Block {bid[-8:]} status changed ({bfp.get('program_state')}@{bfp.get('program_updated_at','')[:19]} -> {cur_st}@{cur_upd[:19]})"
                                )
                        except ValueError:
                            pass

        # 2. Check transcript mtime drift & git HEAD / dirty_hash drift
        for bfp in fp.get("blocks", []):
            tpath = bfp.get("transcript_path")
            if tpath and os.path.isfile(tpath):
                cur_mtime = datetime.fromtimestamp(os.path.getmtime(tpath), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                if bfp.get("transcript_mtime") and cur_mtime != bfp["transcript_mtime"]:
                    changes.append(f"Transcript updated ({bfp['transcript_mtime']} -> {cur_mtime})")
            cwd = bfp.get("cwd") or ""
            if cwd and bfp.get("git_head"):
                gi = inspect_git_dir(cwd)
                if not gi.get("exists"):
                    changes.append(f"CWD removed from disk: {cwd}")
                elif gi.get("is_git"):
                    if gi.get("head_oid") != bfp.get("git_head"):
                        changes.append(f"Git HEAD moved in {cwd} ({bfp['git_head'][:7]} -> {gi['head_oid'][:7]})")
                    if gi.get("dirty_hash") != bfp.get("git_dirty_hash"):
                        changes.append(f"Working tree dirt changed in {cwd}")

        # 3. Check live GitHub PR state / head drift
        if gh_exe:
            for pfp in fp.get("prs", []):
                ref = pfp["ref"]
                slug, _, num_s = ref.partition("#")
                rc, out, _ = run_cmd(
                    ["gh", "pr", "view", num_s, "-R", slug, "--json", "state,headRefOid,mergeable"], timeout=15
                )
                if rc == 0 and out.strip():
                    try:
                        d = json.loads(out)
                        if d.get("state") != pfp.get("state"):
                            changes.append(f"PR {ref} state changed ({pfp.get('state')} -> {d.get('state')})")
                        if d.get("headRefOid") != pfp.get("head_oid"):
                            changes.append(f"PR {ref} head moved ({str(pfp.get('head_oid'))[:7]} -> {str(d.get('headRefOid'))[:7]})")
                    except ValueError:
                        pass

        if changes:
            drifted.append(
                {
                    "index": idx,
                    "session_label": item["session_label"],
                    "window_label": item["window_label"],
                    "changes": changes,
                }
            )
        else:
            safe_to_act.append(idx)

    return {
        "ok": len(drifted) == 0 and len(missing_indices) == 0,
        "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "safe_to_act": safe_to_act,
        "drifted": drifted,
        "missing_indices": missing_indices,
    }


def backup_dirty(
    *,
    out_dir: str,
    worktree: str | None = None,
    stash_repo: str | None = None,
    stash_ref: str = "stash@{0}",
) -> dict[str, Any]:
    """Guarantee G6: Save a timestamped .patch backup before forced worktree removal or stash drop."""
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backups: list[dict[str, Any]] = []

    if worktree:
        wt = Path(worktree)
        if not wt.is_dir():
            return {"ok": False, "error": f"Worktree does not exist: {worktree}"}
        rc, diff_out, err = run_cmd(["git", "-C", str(wt), "diff", "HEAD"], timeout=15)
        if rc != 0:
            rc, diff_out, err = run_cmd(["git", "-C", str(wt), "diff"], timeout=15)
        if rc != 0:
            return {"ok": False, "error": f"git diff failed: {err.strip()}"}
        rc_u, unt_out, _ = run_cmd(["git", "-C", str(wt), "ls-files", "--others", "--exclude-standard"], timeout=10)
        untracked = [l for l in unt_out.splitlines() if l.strip()] if rc_u == 0 else []
        slug = wt.name.replace(" ", "_")
        patch_file = out_path / f"backup_wt_{slug}_{ts}.patch"
        patch_file.write_text(diff_out, encoding="utf-8")
        backups.append(
            {
                "kind": "worktree_diff",
                "source": str(wt),
                "patch_path": str(patch_file),
                "bytes": len(diff_out.encode("utf-8")),
                "untracked_files": untracked,
            }
        )

    if stash_repo:
        sr = Path(stash_repo)
        if not sr.is_dir():
            return {"ok": False, "error": f"Repo does not exist: {stash_repo}"}
        rc, st_out, err = run_cmd(["git", "-C", str(sr), "stash", "show", "-p", stash_ref], timeout=15)
        if rc != 0:
            return {"ok": False, "error": f"git stash show failed: {err.strip()}"}
        slug = sr.name.replace(" ", "_")
        safe_ref = stash_ref.replace("{", "_").replace("}", "_").replace("@", "")
        patch_file = out_path / f"backup_stash_{slug}_{safe_ref}_{ts}.patch"
        patch_file.write_text(st_out, encoding="utf-8")
        backups.append(
            {
                "kind": "stash_diff",
                "source": f"{sr} ({stash_ref})",
                "patch_path": str(patch_file),
                "bytes": len(st_out.encode("utf-8")),
            }
        )

    return {"ok": True, "backups": backups}


def _fmt_nums(nums: list[int]) -> str:
    return ", ".join(f"`#{n}`" for n in nums) if nums else "—"


def _esc(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\n", " ").strip()


def render_tables_markdown(verified: dict[str, Any]) -> str:
    """Deterministically render the 6-bucket numbered sweep tables from verified.json."""
    summary = verified.get("summary") or {}
    b_idx = summary.get("bucket_indices") or {}
    items = verified.get("items") or []
    by_bucket: dict[str, list[dict[str, Any]]] = {}
    for it in items:
        by_bucket.setdefault(it["bucket"], []).append(it)

    lines: list[str] = []
    lines.append("### Executive Summary")
    lines.append("")
    lines.append("| Bucket | Count | Numbers | Action Posture |")
    lines.append("|---|---:|---|---|")
    rows = [
        ("1. Safe to close now", "SAFE_TO_CLOSE", "Close immediately"),
        ("2a. Only merging left — ready now", "ONLY_MERGING_READY", "Merge now → cleanup"),
        ("2b. Only merging left — rebase / review-fix first", "ONLY_MERGING_PREP", "Rebase / resolve threads → merge"),
        ("3. Only cleanup left", "ONLY_CLEANUP_LEFT", "Remove worktrees/branches → close"),
        ("4. Basically done / paused — blocked on questions", "BLOCKED_ON_QUESTIONS", "Answer decision or abandon"),
        ("5. Blocked on manual steps", "BLOCKED_ON_MANUAL_STEPS", "**Leave open**"),
        ("6. Active / still in progress", "ACTIVE_IN_PROGRESS", "**Leave open**"),
    ]
    for label, key, posture in rows:
        nums = b_idx.get(key, [])
        lines.append(f"| **{label}** | **{len(nums)}** | {_fmt_nums(nums)} | {posture} |")

    retire = verified.get("whole_session_retirements") or {}
    imm = retire.get("immediate") or []
    aft = retire.get("after_cleanup") or []
    if imm:
        desc = ", ".join(f"`{r['session_label']}` ({_fmt_nums(r['indices'])})" for r in imm)
        lines.append(f"\n- **Whole Rex sessions ready to retire immediately:** {desc}")
    if aft:
        desc = ", ".join(f"`{r['session_label']}` ({_fmt_nums(r['indices'])})" for r in aft)
        lines.append(f"- **Whole Rex sessions ready to retire after cleanup:** {desc}")

    caveats = verified.get("global_caveats") or []
    overrides = verified.get("overrides") or []
    if caveats or overrides:
        lines.append("\n### Cross-Window Caveats & Accuracy Overrides")
        for c in caveats:
            lines.append(f"- {c}")
        for ov in overrides:
            lines.append(
                f"- **Invariant `{ov['rule']}` downgraded `#{ov['index']}`** (`{ov['from']}` → `{ov['to']}`): {ov['reason']}"
            )

    sections = [
        ("## 1. Safe to Close Now — Verified Done & Clean", "SAFE_TO_CLOSE", "Evidence & Notes"),
        ("## 2a. Only Merging Left — Ready Now", "ONLY_MERGING_READY", "PR State & Next Step"),
        ("## 2b. Only Merging Left — Rebase / Review-Fix First", "ONLY_MERGING_PREP", "PR State, Blockers & Next Step"),
        ("## 3. Only Cleanup Left — Local Loose Ends Remain", "ONLY_CLEANUP_LEFT", "Verified Outcome & Exact Cleanup"),
        ("## 4. Basically Done / Paused — Blocked on Questions", "BLOCKED_ON_QUESTIONS", "Status & Exact Question / Decision"),
        ("## 5. Blocked on Manual Steps — Leave Open", "BLOCKED_ON_MANUAL_STEPS", "Exact Manual Step(s) Required"),
        ("## 6. Active / Still in Progress — Leave Open", "ACTIVE_IN_PROGRESS", "Current Live Activity"),
    ]
    for heading, key, col4 in sections:
        group = by_bucket.get(key, [])
        lines.append(f"\n{heading} ({len(group)})")
        if not group:
            lines.append("\n*None.*")
            continue
        lines.append("")
        lines.append(f"| # | Rex Session | Window | {col4} |")
        lines.append("|---:|---|---|---|")
        for it in group:
            win_name = f"`{_esc(it['window_label'])}`"
            if it.get("pane_count", 1) > 1:
                win_name += f" *({it['pane_count']} panes)*"
            parts = [p for p in (it.get("summary"), it.get("evidence"), it.get("remaining")) if p]
            if it.get("caveats"):
                parts.append("Caveat: " + "; ".join(it["caveats"]))
            body = _esc(" — ".join(parts))
            lines.append(f"| **#{it['index']}** | `{_esc(it['session_label'])}` | {win_name} | {body} |")

    return "\n".join(lines) + "\n"
