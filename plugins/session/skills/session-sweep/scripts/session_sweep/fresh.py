"""Pre-action freshness gate, reversible patch backup, and Markdown renderer."""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import tarfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .collect import GH_SINGLE_PR_QUERY, _summarize_gh_pr_node, inspect_git_dir, paginate_pr_node, run_cmd, run_cmd_bytes

EMPTY_TREE_OID = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"


def ensure_private_dir(path: Path) -> None:
    """Create missing directory tree with mode 0700 without modifying existing directories."""
    if path.exists():
        return
    missing: list[Path] = []
    cur = path
    while not cur.exists() and cur != cur.parent:
        missing.append(cur)
        cur = cur.parent
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    for created in missing:
        try:
            os.chmod(created, 0o700)
        except OSError:
            pass


def write_private_file(path: Path, data: bytes | str) -> None:
    """Create or replace file with mode 0600 without chmodding pre-existing parent directories."""
    ensure_private_dir(path.parent)
    raw = data.encode("utf-8") if isinstance(data, str) else data
    tmp = path.with_name(f".{path.name}.{secrets.token_hex(4)}.tmp")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.write(fd, raw)
    finally:
        os.close(fd)
    os.replace(tmp, path)


def _create_unique_private_file(out_dir: Path, stem: str, suffix: str) -> Path:
    """Atomically reserve a unique 0600 filename (never overwrites prior backups)."""
    ensure_private_dir(out_dir)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    for _ in range(16):
        tok = secrets.token_hex(3)
        cand = out_dir / f"{stem}_{ts}_{tok}{suffix}"
        try:
            fd = os.open(str(cand), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            os.close(fd)
            return cand
        except FileExistsError:
            continue
    raise RuntimeError(f"Could not allocate unique backup filename under {out_dir}")


def check_fresh(
    verified: dict[str, Any],
    indices: list[int],
    *,
    require_rex: bool = True,
    require_gh: bool = True,
    timeout: int = 15,
) -> dict[str, Any]:
    """Guarantee G6: Fail-closed live fingerprint recheck before Phase 2 execution."""
    rex_exe = shutil.which("rex")
    rex_prefix = [rex_exe, "--autostart=false"] if rex_exe else None
    gh_exe = shutil.which("gh")

    fps = verified.get("fingerprints") or {}
    items_by_idx = {int(i["index"]): i for i in (verified.get("items") or [])}

    live_windows_cache: dict[str, tuple[bool, set[str]]] = {}
    live_blocks_cache: dict[str, tuple[bool, dict[str, set[str]]]] = {}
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

        # 1. Verify Rex window existence, live pane membership, and program_status (fail-closed)
        if rex_prefix is None:
            if require_rex:
                changes.append("rex CLI unavailable — cannot verify live window state")
        else:
            if sid not in live_windows_cache:
                rc, out, _ = run_cmd(rex_prefix + ["window", "ls", "-s", sid, "--json"], timeout=timeout)
                if rc == 0 and out.strip():
                    try:
                        wd = json.loads(out)
                        wlist = wd if isinstance(wd, list) else wd.get("windows", [])
                        live_windows_cache[sid] = (True, {w["window_id"] for w in wlist})
                    except ValueError:
                        live_windows_cache[sid] = (False, set())
                else:
                    live_windows_cache[sid] = (False, set())

            w_ok, live_wids = live_windows_cache[sid]
            if not w_ok:
                changes.append(f"rex window ls failed for session {sid} — cannot verify live window")
            elif wid not in live_wids:
                changes.append("Rex window no longer exists (already closed)")
            else:
                # Check live pane membership against fingerprinted block_ids (#4 / #25)
                if sid not in live_blocks_cache:
                    rc_b, out_b, _ = run_cmd(rex_prefix + ["block", "ls", "-s", sid, "--json"], timeout=timeout)
                    if rc_b == 0 and out_b.strip():
                        try:
                            bd = json.loads(out_b)
                            blist = bd if isinstance(bd, list) else bd.get("blocks", [])
                            by_w: dict[str, set[str]] = {}
                            for blk in blist:
                                by_w.setdefault(blk.get("window_id", ""), set()).add(blk["block_id"])
                            live_blocks_cache[sid] = (True, by_w)
                        except ValueError:
                            live_blocks_cache[sid] = (False, {})
                    else:
                        live_blocks_cache[sid] = (False, {})

                b_ok, by_w = live_blocks_cache[sid]
                if not b_ok:
                    changes.append(f"rex block ls failed for session {sid} — cannot verify pane membership")
                else:
                    live_bids = sorted(by_w.get(wid, set()))
                    exp_bids = sorted(fp.get("block_ids") or [b["block_id"] for b in fp.get("blocks", [])])
                    if live_bids != exp_bids:
                        changes.append(f"Window pane set changed (expected {len(exp_bids)} pane(s), live {len(live_bids)})")

                for bfp in fp.get("blocks", []):
                    bid = bfp["block_id"]
                    rc, out, err = run_cmd(
                        rex_prefix + ["block", "call", "-s", sid, "-b", bid, "program_status"], timeout=timeout
                    )
                    if rc != 0 or not out.strip():
                        changes.append(f"Block {bid[-8:]} program_status check failed: {(err or out).strip()[:100]}")
                        continue
                    try:
                        recs = json.loads(out).get("records") or []
                    except ValueError:
                        changes.append(f"Block {bid[-8:]} program_status returned invalid JSON")
                        continue
                    cur = recs[-1] if recs else {}
                    cur_upd = cur.get("updated_at", "")
                    cur_st = cur.get("state", "")
                    if cur_upd != bfp.get("program_updated_at", "") or cur_st == "working":
                        changes.append(
                            f"Block {bid[-8:]} status changed ({bfp.get('program_state')}@{bfp.get('program_updated_at','')[:19]} -> {cur_st}@{cur_upd[:19]})"
                        )

        # 2. High-res transcript drift & fail-closed git HEAD / content-sensitive dirty_hash drift
        for bfp in fp.get("blocks", []):
            tpath = bfp.get("transcript_path")
            if tpath:
                try:
                    st = os.stat(tpath)
                    if bfp.get("transcript_mtime_ns") is not None:
                        if (
                            st.st_mtime_ns != bfp["transcript_mtime_ns"]
                            or st.st_size != bfp.get("transcript_size")
                            or st.st_ino != bfp.get("transcript_ino")
                        ):
                            changes.append(f"Transcript changed on disk: {tpath}")
                    else:
                        cur_mtime = datetime.fromtimestamp(st.st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                        if bfp.get("transcript_mtime") and cur_mtime != bfp["transcript_mtime"]:
                            changes.append(f"Transcript updated ({bfp['transcript_mtime']} -> {cur_mtime})")
                except OSError:
                    changes.append(f"Transcript disappeared or unreadable: {tpath}")

            cwd = bfp.get("cwd") or ""
            if cwd and (bfp.get("git_head") is not None or bfp.get("git_dirty_hash") is not None):
                gi = inspect_git_dir(cwd, timeout=timeout)
                if not gi.get("exists"):
                    changes.append(f"CWD removed from disk: {cwd}")
                elif not gi.get("is_git") or not gi.get("status_ok"):
                    changes.append(f"Git verification failed in {cwd}: {gi.get('status_error') or 'not a git repo'}")
                else:
                    if bfp.get("git_head") is not None and gi.get("head_oid") != bfp.get("git_head"):
                        changes.append(
                            f"Git HEAD moved in {cwd} ({str(bfp['git_head'])[:7]} -> {str(gi.get('head_oid'))[:7]})"
                        )
                    if bfp.get("git_branch") is not None and gi.get("branch") != bfp.get("git_branch"):
                        changes.append(f"Git branch changed in {cwd} ({bfp['git_branch']} -> {gi.get('branch')})")
                    if not gi.get("dirty_fingerprint_complete", True):
                        changes.append(f"Dirty fingerprint incomplete in {cwd} (large/unreadable untracked file)")
                    elif gi.get("dirty_hash") != bfp.get("git_dirty_hash"):
                        changes.append(f"Working tree dirt changed in {cwd}")

        # 3. Live GitHub PR state, head, mergeability, and unresolved-thread drift (fail-closed)
        prs_fp = fp.get("prs") or []
        if prs_fp:
            if gh_exe is None:
                if require_gh:
                    changes.append("gh CLI unavailable — cannot verify PR freshness")
            else:
                for pfp in prs_fp:
                    ref = pfp["ref"]
                    slug, _, num_s = ref.partition("#")
                    owner, _, repo = slug.partition("/")
                    if not owner or not repo or not num_s.isdigit():
                        changes.append(f"Invalid PR reference in fingerprint: {ref}")
                        continue
                    rc, out, err = run_cmd(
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
                            f"num={int(num_s)}",
                        ],
                        timeout=timeout,
                    )
                    if rc != 0 or not out.strip():
                        changes.append(f"PR {ref} recheck failed: {(err or out).strip()[:100]}")
                        continue
                    try:
                        node = ((json.loads(out).get("data") or {}).get("repository") or {}).get("pullRequest")
                    except ValueError:
                        changes.append(f"PR {ref} recheck returned invalid JSON")
                        continue
                    if not isinstance(node, dict):
                        changes.append(f"PR {ref} not found in GraphQL response")
                        continue
                    node = paginate_pr_node(node, slug, include_files=False, timeout=timeout, runner=run_cmd)
                    live_pr = _summarize_gh_pr_node(node, slug, check_files_completeness=False)
                    if live_pr.get("state") != pfp.get("state"):
                        changes.append(f"PR {ref} state changed ({pfp.get('state')} -> {live_pr.get('state')})")
                    if live_pr.get("headRefOid") != pfp.get("head_oid"):
                        changes.append(
                            f"PR {ref} head moved ({str(pfp.get('head_oid'))[:7]} -> {str(live_pr.get('headRefOid'))[:7]})"
                        )
                    # Only check merge-readiness fields & pagination completeness for OPEN PRs;
                    # unchanged MERGED/CLOSED PRs in Bucket 3 must not block cleanup.
                    if live_pr.get("state") == "OPEN" or pfp.get("state") == "OPEN":
                        if live_pr.get("incomplete_evidence"):
                            changes.append(
                                f"PR {ref} recheck evidence incomplete ({', '.join(live_pr.get('incomplete_reasons') or [])})"
                            )
                        if pfp.get("isDraft") is not None and live_pr.get("isDraft") != pfp.get("isDraft"):
                            changes.append(f"PR {ref} draft state changed ({pfp.get('isDraft')} -> {live_pr.get('isDraft')})")
                        if pfp.get("mergeable") is not None and live_pr.get("mergeable") != pfp.get("mergeable"):
                            changes.append(f"PR {ref} mergeable changed ({pfp.get('mergeable')} -> {live_pr.get('mergeable')})")
                        if pfp.get("mergeStateStatus") is not None and live_pr.get("mergeStateStatus") != pfp.get("mergeStateStatus"):
                            changes.append(
                                f"PR {ref} mergeStateStatus changed ({pfp.get('mergeStateStatus')} -> {live_pr.get('mergeStateStatus')})"
                            )
                        if (
                            pfp.get("unresolved_thread_count") is not None
                            and live_pr.get("unresolved_thread_count") != pfp.get("unresolved_thread_count")
                        ):
                            changes.append(
                                f"PR {ref} unresolved threads changed ({pfp.get('unresolved_thread_count')} -> {live_pr.get('unresolved_thread_count')})"
                            )
                        if pfp.get("failing_checks") is not None and sorted(live_pr.get("failing_checks") or []) != sorted(pfp.get("failing_checks") or []):
                            changes.append(f"PR {ref} failing checks changed")
                        if pfp.get("pending_checks") is not None and sorted(live_pr.get("pending_checks") or []) != sorted(pfp.get("pending_checks") or []):
                            changes.append(f"PR {ref} pending checks changed")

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
    timeout: int = 20,
) -> dict[str, Any]:
    """Guarantee G6: Save full binary patches + untracked archives with unique 0600 files."""
    out_path = Path(out_dir)
    ensure_private_dir(out_path)
    backups: list[dict[str, Any]] = []

    if worktree:
        wt_in = Path(worktree)
        if not wt_in.is_dir():
            return {"ok": False, "error": f"Worktree does not exist: {worktree}"}
        rc_tl, out_tl, err_tl = run_cmd(
            ["git", "--no-optional-locks", "-C", str(wt_in), "rev-parse", "--show-toplevel"],
            timeout=timeout,
            scrub_git_env=True,
        )
        if rc_tl != 0 or not out_tl.strip():
            return {"ok": False, "error": f"Not a git worktree ({worktree}): {err_tl.strip()}"}
        wt = Path(os.path.realpath(out_tl.strip()))
        rc_head, _, _ = run_cmd(
            ["git", "--no-optional-locks", "-C", str(wt), "rev-parse", "--verify", "HEAD^{commit}"],
            timeout=timeout,
            scrub_git_env=True,
        )
        base_ref = "HEAD" if rc_head == 0 else EMPTY_TREE_OID
        rc_d, diff_bytes, err_d = run_cmd_bytes(
            ["git", "--no-optional-locks", "-C", str(wt), "diff", "--binary", base_ref],
            timeout=timeout,
            scrub_git_env=True,
        )
        if rc_d != 0:
            return {"ok": False, "error": f"git diff --binary {base_ref} failed: {err_d.decode('utf-8', errors='replace').strip()}"}
        rc_u, unt_bytes, err_u = run_cmd_bytes(
            ["git", "--no-optional-locks", "-C", str(wt), "ls-files", "--others", "--exclude-standard", "-z"],
            timeout=timeout,
            scrub_git_env=True,
        )
        if rc_u != 0:
            return {"ok": False, "error": f"git ls-files failed: {err_u.decode('utf-8', errors='replace').strip()}"}
        untracked = [p.decode("utf-8", errors="surrogateescape") for p in unt_bytes.split(b"\x00") if p]

        path_hash = hashlib.sha256(str(wt.resolve()).encode("utf-8")).hexdigest()[:6]
        slug = f"{wt.name.replace(' ', '_')}_{path_hash}"
        patch_file = _create_unique_private_file(out_path, f"backup_wt_{slug}", ".patch")
        write_private_file(patch_file, diff_bytes)

        untracked_archive: str | None = None
        if untracked:
            archive_file = _create_unique_private_file(out_path, f"backup_wt_{slug}_untracked", ".tar.gz")
            with tarfile.open(archive_file, "w:gz") as tf:
                for rel in untracked:
                    full = wt / rel
                    if full.is_symlink():
                        tf.add(full, arcname=rel, recursive=False)
                    elif full.exists():
                        tf.add(full, arcname=rel, recursive=full.is_dir())
            try:
                os.chmod(archive_file, 0o600)
            except OSError:
                pass
            untracked_archive = str(archive_file)

        backups.append(
            {
                "kind": "worktree_backup",
                "source": str(wt),
                "base_ref": base_ref,
                "patch_path": str(patch_file),
                "bytes": len(diff_bytes),
                "patch_bytes": len(diff_bytes),
                "untracked_files": untracked,
                "untracked_archive": untracked_archive,
            }
        )

    if stash_repo:
        sr = Path(stash_repo)
        if not sr.is_dir():
            return {"ok": False, "error": f"Repo does not exist: {stash_repo}"}
        rc, st_bytes, err = run_cmd_bytes(
            ["git", "--no-optional-locks", "-C", str(sr), "stash", "show", "-p", "--binary", "--include-untracked", stash_ref],
            timeout=timeout,
            scrub_git_env=True,
        )
        if rc != 0:
            return {"ok": False, "error": f"git stash show failed: {err.decode('utf-8', errors='replace').strip()}"}
        path_hash = hashlib.sha256(str(sr.resolve()).encode("utf-8")).hexdigest()[:6]
        slug = f"{sr.name.replace(' ', '_')}_{path_hash}"
        safe_ref = stash_ref.replace("{", "_").replace("}", "_").replace("@", "")
        patch_file = _create_unique_private_file(out_path, f"backup_stash_{slug}_{safe_ref}", ".patch")
        write_private_file(patch_file, st_bytes)
        backups.append(
            {
                "kind": "stash_diff",
                "source": f"{sr} ({stash_ref})",
                "patch_path": str(patch_file),
                "bytes": len(st_bytes),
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
