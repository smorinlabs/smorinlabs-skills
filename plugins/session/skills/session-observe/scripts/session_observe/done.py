"""Fail-closed 'Work Completed' gate (O3), PR merge readiness (O2), and degraded-probe honesty (O5)."""
from __future__ import annotations

import concurrent.futures
import json
import os
import re
import shutil
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .rex_io import now_iso, redact, run_cmd, strip_ansi

GH_PR_URL_RE = re.compile(r"https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/pull/(\d+)")
GH_REMOTE_RE = re.compile(r"github\.com[:/]([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?$")
LOCAL_DIR_RE = re.compile(r"(?:(?<=[\s`'\"(])|^)((?:~/|/[A-Za-z0-9_.-]+/)[A-Za-z0-9_./~-]{2,180})")
USER_REQUEST_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.DOTALL)
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)

GH_REPO_PRS_QUERY = """
query($owner:String!, $repo:String!, $after:String) {
  repository(owner:$owner, name:$repo) {
    openPrs: pullRequests(first:50, after:$after, states:OPEN, orderBy:{field:UPDATED_AT, direction:DESC}) {
      pageInfo { hasNextPage endCursor }
      nodes {
        number title state isDraft url headRefName headRefOid baseRefName
        mergeable mergeStateStatus reviewDecision updatedAt mergedAt closedAt
        reviewThreads(first:100) {
          pageInfo { hasNextPage endCursor }
          nodes { isResolved isOutdated }
        }
        commits(last:1) {
          nodes {
            commit {
              statusCheckRollup {
                state
                contexts(first:100) {
                  pageInfo { hasNextPage endCursor }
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
    closedPrs: pullRequests(first:30, states:[MERGED, CLOSED], orderBy:{field:UPDATED_AT, direction:DESC}) {
      nodes {
        number title state isDraft url headRefName headRefOid baseRefName
        mergeable mergeStateStatus reviewDecision updatedAt mergedAt closedAt
      }
    }
  }
}
"""

GH_SINGLE_PR_QUERY = """
query($owner:String!, $repo:String!, $number:Int!) {
  repository(owner:$owner, name:$repo) {
    pullRequest(number:$number) {
      number title state isDraft url headRefName headRefOid baseRefName
      mergeable mergeStateStatus reviewDecision updatedAt mergedAt closedAt
      reviewThreads(first:100) {
        pageInfo { hasNextPage endCursor }
        nodes { isResolved isOutdated }
      }
      commits(last:1) {
        nodes {
          commit {
            statusCheckRollup {
              state
              contexts(first:100) {
                pageInfo { hasNextPage endCursor }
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
"""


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


PLACEHOLDER_SLUGS = {"owner/repo", "org/repo", "user/repo", "acme/demo-app", "example/repo", "foo/bar"}


def mine_pr_refs(text: str) -> list[str]:
    refs: set[str] = set()
    for m in GH_PR_URL_RE.finditer(text):
        owner, repo, num = m.group(1), m.group(2), m.group(3)
        slug = f"{owner}/{repo}"
        if slug.lower() in PLACEHOLDER_SLUGS:
            continue
        if len(owner) <= 1 or len(repo) <= 1:
            continue
        refs.add(f"{slug}#{num}")
    return sorted(refs)


def mine_existing_git_dirs(text: str, *, limit: int = 6) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    home = str(Path.home())
    for m in LOCAL_DIR_RE.finditer(text):
        raw = m.group(1).rstrip(".,;:)]}'\"")
        cand = os.path.join(home, raw[2:]) if raw.startswith("~/") else raw
        if cand in seen or cand in ("/", home, "/tmp", "/var", "/etc", "/usr", "/opt"):
            continue
        if os.path.isdir(cand) and os.path.exists(os.path.join(cand, ".git")):
            real = os.path.realpath(cand)
            if real not in seen:
                seen.add(real)
                found.append(real)
                if len(found) >= limit:
                    break
    return found


def parse_transcript_summary(path_str: str | None, *, now_ts: float | None = None) -> dict[str, Any]:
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
            offset = max(0, st.st_size - 131072)
            fh.seek(offset)
            tail = fh.read(131072)
        raw_lines = (head.splitlines() + tail.splitlines()[1:]) if offset else tail.splitlines()
        pr_refs: set[str] = set()
        git_dirs: set[str] = set()
        parsed_any = False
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
            blob = json.dumps(item, ensure_ascii=False)[:4000]
            for ref in mine_pr_refs(blob):
                pr_refs.add(ref)
            for gd in mine_existing_git_dirs(blob, limit=3):
                git_dirs.add(gd)
        unreadable = st.st_size > 0 and not parsed_any
        return {
            "present": True,
            "path": path_str,
            "size_bytes": st.st_size,
            "mtime": mtime_iso,
            "age_seconds": round(age_s, 1),
            "unreadable": unreadable,
            "mined_prs": sorted(pr_refs),
            "mined_git_dirs": sorted(git_dirs),
        }
    except OSError as exc:
        return {"present": True, "path": path_str, "unreadable": True, "error": str(exc)}


def inspect_git_dir(path_str: str) -> dict[str, Any]:
    """Read-only git and worktree inspection for one directory (CR13, CR14, T12)."""
    info: dict[str, Any] = {
        "path": path_str,
        "exists": bool(path_str) and os.path.isdir(path_str),
        "is_git": False,
        "git_probe_failed": False,
        "git_errors": [],
    }
    if not info["exists"]:
        return info
    rc, out, err = run_cmd(
        ["git", "-C", path_str, "rev-parse", "--show-toplevel", "--git-dir", "--git-common-dir", "--abbrev-ref", "HEAD"],
        timeout=10,
    )
    if rc != 0:
        # CR14: Distinguish verified non-repository from a failed/timed-out git probe!
        if "not a git repository" in (err or "").lower():
            return info
        info["git_probe_failed"] = True
        info["git_errors"] = [f"git rev-parse failed (exit {rc}): {redact((err or out).strip()[:120])}"]
        return info
    lines = out.strip().splitlines()
    if len(lines) < 4:
        info["git_probe_failed"] = True
        info["git_errors"] = ["git rev-parse returned incomplete output"]
        return info
    toplevel = os.path.realpath(lines[0])
    git_dir = os.path.realpath(os.path.join(path_str, lines[1]))
    common_dir = os.path.realpath(os.path.join(path_str, lines[2]))
    branch = lines[3]
    is_worktree = git_dir != common_dir

    # CR13: Read HEAD commit OID in a separate call without --abbrev-ref!
    rc_oid, out_oid, err_oid = run_cmd(["git", "-C", path_str, "rev-parse", "--verify", "HEAD"], timeout=10)
    head_oid = out_oid.strip() if rc_oid == 0 else ""
    git_errors: list[str] = []
    if rc_oid != 0 or not head_oid:
        git_errors.append(f"git rev-parse --verify HEAD failed: {redact((err_oid or out_oid).strip()[:120])}")

    rc_st, out_st, err_st = run_cmd(["git", "-C", path_str, "status", "--porcelain=v2", "--branch"], timeout=10)
    status_ok = rc_st == 0
    dirty_lines = [l for l in out_st.splitlines() if l.strip() and not l.startswith("#")] if status_ok else []
    if not status_ok:
        git_errors.append(f"git status failed: {redact((err_st or out_st).strip()[:120])}")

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
    ahead_ok = False
    merge_base_ok = False
    if default_ref:
        rc_ab, out_ab, err_ab = run_cmd(
            ["git", "-C", path_str, "rev-list", "--left-right", "--count", f"{default_ref}...HEAD"],
            timeout=10,
        )
        if rc_ab == 0 and len(out_ab.strip().split()) == 2:
            behind, ahead = (int(x) for x in out_ab.strip().split())
            ahead_ok = True
        else:
            git_errors.append(f"git rev-list ahead/behind failed: {redact((err_ab or out_ab).strip()[:120])}")
        rc_anc, _, err_anc = run_cmd(
            ["git", "-C", path_str, "merge-base", "--is-ancestor", "HEAD", default_ref],
            timeout=5,
        )
        if rc_anc in (0, 1):
            is_ancestor = rc_anc == 0
            merge_base_ok = True
        else:
            git_errors.append(f"git merge-base failed (exit {rc_anc}): {redact(err_anc.strip()[:120])}")
    else:
        git_errors.append("could not determine default remote ref (origin/HEAD, origin/main, or origin/master)")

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
            "status_ok": status_ok,
            "ahead_ok": ahead_ok,
            "merge_base_ok": merge_base_ok,
            "git_errors": git_errors,
            "github_slug": gh_slug,
        }
    )
    return info


def _summarize_gh_pr_node(node: dict[str, Any], repo_slug: str) -> dict[str, Any]:
    threads_conn = node.get("reviewThreads") or {}
    threads = threads_conn.get("nodes") or []
    threads_has_next = bool((threads_conn.get("pageInfo") or {}).get("hasNextPage"))
    unresolved = [t for t in threads if not t.get("isResolved")]
    rollup_nodes = (node.get("commits") or {}).get("nodes") or []
    rollup = ((rollup_nodes[-1].get("commit") or {}).get("statusCheckRollup") or {}) if rollup_nodes else {}
    rollup_state = str(rollup.get("state") or "").upper()
    contexts_conn = rollup.get("contexts") or {}
    contexts = contexts_conn.get("nodes") or []
    contexts_has_next = bool((contexts_conn.get("pageInfo") or {}).get("hasNextPage"))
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
        "mergedAt": node.get("mergedAt"),
        "closedAt": node.get("closedAt"),
        "unresolved_thread_count": len(unresolved),
        "threads_has_next_page": threads_has_next,
        "checks_rollup_state": rollup_state,
        "contexts_has_next_page": contexts_has_next,
        "failing_checks": failing_checks,
        "pending_checks": pending_checks,
    }


def fetch_exact_pr(repo_slug: str, pr_number: int) -> tuple[dict[str, Any] | None, str]:
    """Fetch one exact PR by owner/repo and number via GraphQL (T3, T4)."""
    if not shutil.which("gh"):
        return None, "gh CLI not found on PATH"
    owner, _, repo = repo_slug.partition("/")
    if not owner or not repo:
        return None, f"invalid repo slug: {repo_slug}"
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
            f"number={pr_number}",
        ],
        timeout=20,
    )
    if rc != 0:
        return None, redact((err or out).strip()[:250])
    try:
        data = json.loads(out)
        node = ((data.get("data") or {}).get("repository") or {}).get("pullRequest")
        if not isinstance(node, dict):
            return None, f"PR {repo_slug}#{pr_number} not found"
        return _summarize_gh_pr_node(node, repo_slug), ""
    except ValueError as exc:
        return None, str(exc)


def fetch_exact_pr_readiness(
    repo_slug: str,
    pr_number: int,
    *,
    git_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Live-fetch one exact PR and evaluate merge readiness right before approval (T3)."""
    pr, err = fetch_exact_pr(repo_slug, pr_number)
    if pr is None:
        return {
            "ready": False,
            "reasons": [f"Live PR verification failed for {repo_slug}#{pr_number}: {err}"],
            "pr_ref": f"{repo_slug}#{pr_number}",
            "repo": repo_slug,
            "pr_number": pr_number,
            "head_oid": "",
        }
    return check_pr_merge_readiness(pr, git_info=git_info)


def collect_github_prs(
    repo_slugs: set[str],
    extra_pr_refs: set[str],
    *,
    max_pages_per_repo: int = 3,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    """Batch-collect GitHub PR state via paginated GraphQL plus exact PR fetches (T4)."""
    mined_only_slugs: set[str] = set()
    all_slugs = set(repo_slugs)
    for ref in extra_pr_refs:
        slug, _, _ = ref.partition("#")
        if "/" in slug:
            if slug not in repo_slugs:
                mined_only_slugs.add(slug)
            all_slugs.add(slug)
    if not all_slugs:
        return {}, {"status": "ok", "repos_queried": 0, "repos_ok": 0, "errors": {}}
    if not shutil.which("gh"):
        return {}, {"status": "degraded", "reason": "gh CLI not found on PATH", "errors": {}}

    prs_by_repo: dict[str, list[dict[str, Any]]] = {}
    errors: dict[str, str] = {}
    truncated_repos: list[str] = []
    ignored_synthetic: list[str] = []

    def fetch_repo(slug: str) -> tuple[str, list[dict[str, Any]] | None, str, bool]:
        owner, _, repo = slug.partition("/")
        if not owner or not repo:
            return slug, None, "invalid repo slug", False
        items: list[dict[str, Any]] = []
        seen_nums: set[int] = set()
        cursor: str | None = None
        truncated = False
        for page_idx in range(max_pages_per_repo):
            cmd = [
                "gh",
                "api",
                "graphql",
                "-f",
                f"query={GH_REPO_PRS_QUERY}",
                "-F",
                f"owner={owner}",
                "-F",
                f"repo={repo}",
            ]
            if cursor:
                cmd.extend(["-F", f"after={cursor}"])
            rc, out, err = run_cmd(cmd, timeout=25)
            if rc != 0:
                return slug, None, redact((err or out).strip()[:250]), False
            try:
                data = json.loads(out)
                repo_obj = (data.get("data") or {}).get("repository") or {}
                conn = repo_obj.get("openPrs") or {}
                nodes = conn.get("nodes") or []
                for n in nodes:
                    if isinstance(n, dict) and n.get("number") not in seen_nums:
                        seen_nums.add(n["number"])
                        items.append(_summarize_gh_pr_node(n, slug))
                if page_idx == 0:
                    for cn in ((repo_obj.get("closedPrs") or {}).get("nodes") or []):
                        if isinstance(cn, dict) and cn.get("number") not in seen_nums:
                            seen_nums.add(cn["number"])
                            items.append(_summarize_gh_pr_node(cn, slug))
                pinfo = conn.get("pageInfo") or {}
                if pinfo.get("hasNextPage") and pinfo.get("endCursor"):
                    cursor = str(pinfo["endCursor"])
                    continue
                cursor = None
                break
            except ValueError as exc:
                return slug, None, str(exc), False
        else:
            truncated = True
        if cursor is not None:
            truncated = True
        return slug, items, "", truncated

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for slug, items, err, truncated in ex.map(fetch_repo, sorted(all_slugs)):
            if items is not None:
                prs_by_repo[slug] = items
                if truncated:
                    truncated_repos.append(slug)
            elif slug in mined_only_slugs and "Could not resolve to a Repository" in err:
                # Synthetic/example URL mined from transcript text — do not poison real probe health.
                ignored_synthetic.append(slug)
            else:
                errors[slug] = err

    # Exact-PR fallback for any explicitly referenced PR that fell outside paginated repo pages (T4)
    seen_refs = {f"{slug}#{pr['number']}" for slug, plist in prs_by_repo.items() for pr in plist}
    for ref in sorted(extra_pr_refs):
        if ref in seen_refs:
            continue
        slug, _, num_s = ref.partition("#")
        if slug in errors or slug in ignored_synthetic or not num_s.isdigit():
            continue
        pr, err = fetch_exact_pr(slug, int(num_s))
        if pr is not None:
            prs_by_repo.setdefault(slug, []).append(pr)
        elif slug not in mined_only_slugs:
            errors[ref] = err

    status = "ok"
    if errors or truncated_repos:
        status = "degraded" if prs_by_repo else "error"
    probe: dict[str, Any] = {
        "status": status,
        "repos_queried": len(all_slugs) - len(ignored_synthetic),
        "repos_ok": len(prs_by_repo),
        "repos_succeeded": sorted(prs_by_repo.keys()),
        "errors": errors,
    }
    if truncated_repos:
        probe["truncated_repos"] = sorted(truncated_repos)
    if ignored_synthetic:
        probe["ignored_synthetic_slugs"] = sorted(ignored_synthetic)
    return prs_by_repo, probe


def collect_brot_db(brot_db_path: Path | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Read-only inspection of brot.db active (non-cleaned) objects."""
    if brot_db_path is None:
        xdg = os.environ.get("XDG_DATA_HOME")
        base = Path(xdg) if xdg else Path.home() / ".local" / "share"
        brot_db_path = base / "brot" / "brot.db"
    if not brot_db_path.is_file():
        return [], {"status": "absent", "path": str(brot_db_path)}
    try:
        # CR15: Encode filesystem path as file:// URI before appending ?mode=ro
        db_uri = f"{brot_db_path.resolve().as_uri()}?mode=ro"
        con = sqlite3.connect(db_uri, uri=True)
        con.row_factory = sqlite3.Row
        cols = {r[1] for r in con.execute("PRAGMA table_info(objects)").fetchall()}
        if "locator_key" not in cols:
            con.close()
            return [], {"status": "degraded", "reason": "unexpected objects schema", "path": str(brot_db_path)}
        rows = con.execute(
            "SELECT id, type, subtype, locator_key, status, orphaned FROM objects "
            "WHERE status NOT IN ('cleaned', 'gone') ORDER BY id"
        ).fetchall()
        objs: list[dict[str, Any]] = []
        for r in rows:
            lkey = r["locator_key"] or ""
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


def check_pr_merge_readiness(
    pr: dict[str, Any] | None,
    *,
    git_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Mechanical PR merge readiness check for O2 (--allow-merge), fail-closed on pagination/git errors (T3, T4, T12)."""
    if not pr:
        return {
            "ready": False,
            "reasons": ["No matching open PR found via GitHub probe"],
            "pr_ref": "",
            "repo": "",
            "pr_number": None,
            "head_oid": "",
        }
    reasons: list[str] = []
    repo = str(pr.get("repo") or "")
    pr_num = pr.get("number")
    ref = f"{repo}#{pr_num if pr_num is not None else '?'}"
    if str(pr.get("state") or "").upper() != "OPEN":
        reasons.append(f"{ref} is not OPEN (state={pr.get('state')})")
    if pr.get("isDraft"):
        reasons.append(f"{ref} is still a draft PR")
    mergeable = str(pr.get("mergeable") or "").upper()
    mstate = str(pr.get("mergeStateStatus") or "").upper()
    if mergeable == "CONFLICTING" or mstate == "DIRTY":
        reasons.append(f"{ref} has merge conflicts")
    elif mergeable != "MERGEABLE":
        reasons.append(f"{ref} mergeability is {mergeable or 'UNKNOWN'}")
    if pr.get("threads_has_next_page"):
        reasons.append(f"{ref} has >100 review threads (incomplete pagination — refusing blind merge)")
    unres = int(pr.get("unresolved_thread_count") or 0)
    if unres > 0:
        reasons.append(f"{ref} has {unres} unresolved review thread(s)")
    if pr.get("contexts_has_next_page"):
        reasons.append(f"{ref} has >100 status check contexts (incomplete pagination — refusing blind merge)")
    rollup_state = str(pr.get("checks_rollup_state") or "").upper()
    if rollup_state and rollup_state not in ("SUCCESS", "NEUTRAL", "SKIPPED"):
        reasons.append(f"{ref} overall check rollup state is {rollup_state}")
    failing = pr.get("failing_checks") or []
    pending = pr.get("pending_checks") or []
    if failing:
        reasons.append(f"{ref} has failing check(s): {', '.join(failing[:4])}")
    if pending:
        reasons.append(f"{ref} has pending check(s): {', '.join(pending[:4])}")
    if git_info and git_info.get("is_git"):
        if git_info.get("status_ok") is False or git_info.get("git_errors"):
            reasons.append(f"Git verification failed for checkout ({'; '.join(git_info.get('git_errors') or ['git status failed'])})")
        elif git_info.get("dirty_count", 0) > 0:
            reasons.append(f"Working tree has {git_info['dirty_count']} uncommitted file(s)")
        head = git_info.get("head_oid") or ""
        pr_head = pr.get("headRefOid") or ""
        if head and pr_head and head != pr_head:
            reasons.append(f"Local HEAD ({head[:7]}) differs from PR head ({pr_head[:7]})")
    return {
        "ready": len(reasons) == 0,
        "reasons": reasons,
        "pr_ref": ref,
        "repo": repo,
        "pr_number": int(pr_num) if isinstance(pr_num, int) else None,
        "head_oid": str(pr.get("headRefOid") or ""),
    }


def match_brot_objects_for_window(
    brot_objects: list[dict[str, Any]],
    git_infos: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Find active brot.db objects belonging to this window's worktrees or branches."""
    matched: list[dict[str, Any]] = []
    seen_ids: set[Any] = set()
    wt_paths = {
        os.path.realpath(gi["toplevel"])
        for gi in git_infos
        if gi.get("is_git") and gi.get("is_worktree") and gi.get("toplevel")
    }
    branches = {
        gi["branch"]
        for gi in git_infos
        if gi.get("is_git") and gi.get("branch") not in ("", "main", "master", "HEAD")
    }
    for obj in brot_objects:
        if obj.get("exists_on_disk") is False:
            continue
        lkey = obj.get("locator_key") or ""
        hit = False
        if lkey.startswith("worktree:"):
            wt = lkey[len("worktree:") :].split("?", 1)[0]
            if wt and os.path.realpath(wt) in wt_paths:
                hit = True
        elif lkey.startswith("branch:"):
            for br in branches:
                if lkey.endswith(f":{br}") or lkey.endswith(f"/{br}"):
                    hit = True
                    break
        if hit and obj["id"] not in seen_ids:
            seen_ids.add(obj["id"])
            matched.append(obj)
    return matched


def format_done_markdown(
    *,
    session_label: str,
    window_label: str,
    why_done: str,
    evidence: list[str],
) -> str:
    """Format mandatory O6 per-window completion report with rationale and evidence."""
    lines = [
        f"**Window Done:** `{session_label}` / `{window_label}`",
        f"- **Why done:** {why_done}",
        "- **Evidence:**",
    ]
    for ev in evidence:
        lines.append(f"  - {ev}")
    return "\n".join(lines)


def evaluate_window_done(
    *,
    session_label: str,
    window_label: str,
    window_gone: bool = False,
    pane_state: str = "idle_candidate",
    stop_mode: str = "work_completed",
    has_active_child: bool = False,
    active_process_reason: str = "",
    process_probe_ok: bool = True,
    program_status_probe_ok: bool = True,
    program_state: str = "",
    transcript_summary: dict[str, Any] | None = None,
    git_infos: list[dict[str, Any]] | None = None,
    shared_worktree_paths: set[str] | None = None,
    related_prs: list[dict[str, Any]] | None = None,
    matched_brot: list[dict[str, Any]] | None = None,
    probes: dict[str, Any] | None = None,
    min_idle_seconds: float = 60.0,
) -> dict[str, Any]:
    """Fail-closed O3 + O5 evaluator determining whether a watched window is truly done.

    Returns:
      {
        "done": bool,
        "status": "WORK_COMPLETE" | "INCOMPLETE" | "NEEDS_USER" | "DEGRADED",
        "why_done": str,
        "evidence": list[str],
        "blocking_reasons": list[str],
        "done_markdown": str,
      }
    """
    probes = probes or {}
    git_infos = git_infos or []
    shared_wt = shared_worktree_paths or set()
    related_prs = related_prs or []
    matched_brot = matched_brot or []
    ts = transcript_summary or {}

    # 1. Window closed / gone is always complete in every mode.
    if window_gone or pane_state == "gone":
        why = "Rex window/block closed and is no longer present on the server."
        ev = ["Rex server reports this window/block no longer exists."]
        return {
            "done": True,
            "status": "WORK_COMPLETE",
            "why_done": why,
            "evidence": ev,
            "blocking_reasons": [],
            "done_markdown": format_done_markdown(
                session_label=session_label, window_label=window_label, why_done=why, evidence=ev
            ),
        }

    # 2. --until-closed mode never marks an open window done.
    if stop_mode == "until_closed":
        return {
            "done": False,
            "status": "INCOMPLETE",
            "why_done": "",
            "evidence": [],
            "blocking_reasons": ["--until-closed active and Rex window is still open"],
            "done_markdown": "",
        }

    # 3. O5 Degraded-probe honesty: never declare done when probes failed.
    rex_probe = probes.get("rex") or {}
    if rex_probe.get("status") in ("degraded", "error"):
        return {
            "done": False,
            "status": "DEGRADED",
            "why_done": "",
            "evidence": [],
            "blocking_reasons": [f"⚠ Rex probe degraded: {rex_probe.get('error', 'unknown error')}"],
            "done_markdown": "",
        }
    if not process_probe_ok:
        return {
            "done": False,
            "status": "DEGRADED",
            "why_done": "",
            "evidence": [],
            "blocking_reasons": [
                f"⚠ Process probe degraded ({active_process_reason or 'process RPC/ps failed'}) — cannot verify idle state (O5)"
            ],
            "done_markdown": "",
        }
    if not program_status_probe_ok:
        return {
            "done": False,
            "status": "DEGRADED",
            "why_done": "",
            "evidence": [],
            "blocking_reasons": [
                "⚠ Rex program_status probe failed — cannot verify pane status (O5)"
            ],
            "done_markdown": "",
        }
    if ts.get("unreadable"):
        return {
            "done": False,
            "status": "DEGRADED",
            "why_done": "",
            "evidence": [],
            "blocking_reasons": ["⚠ Agent transcript unreadable — refusing to declare window done (O5)"],
            "done_markdown": "",
        }

    # 4. Active / blocked states are never done.
    if pane_state.startswith("blocked_"):
        status = "NEEDS_USER" if pane_state in ("blocked_question_open", "blocked_auth_or_error") else "INCOMPLETE"
        return {
            "done": False,
            "status": status,
            "why_done": "",
            "evidence": [],
            "blocking_reasons": [f"Pane is currently blocked ({pane_state})"],
            "done_markdown": "",
        }
    age_s = ts.get("age_seconds")
    # Guard against stale TUI heartbeats (inspired by session-sweep G3):
    # only treat program_status=="working" as active when no transcript proves >=120s quiet.
    working_status_live = (program_state or "").lower() == "working" and not (
        isinstance(age_s, (int, float)) and age_s >= 120.0
    )
    if pane_state == "running" or working_status_live or has_active_child:
        reasons = []
        if pane_state == "running":
            reasons.append("Pane shows active running output/spinner")
        if working_status_live:
            reasons.append("Rex program_status reports working")
        if has_active_child:
            reasons.append(active_process_reason or "Active foreground/child process still running")
        return {
            "done": False,
            "status": "INCOMPLETE",
            "why_done": "",
            "evidence": [],
            "blocking_reasons": reasons,
            "done_markdown": "",
        }

    # T9: Open agent panes MUST have a readable bound transcript with numeric age_seconds!
    # Missing/unmatched transcript or absent/degraded session-inventory fails closed as DEGRADED.
    if pane_state != "exited":
        inv_status = (probes.get("inventory") or {}).get("status")
        if not ts.get("present") or not isinstance(age_s, (int, float)):
            inv_note = f" (inventory probe: {inv_status})" if inv_status else ""
            return {
                "done": False,
                "status": "DEGRADED",
                "why_done": "",
                "evidence": [],
                "blocking_reasons": [
                    f"⚠ No readable bound transcript with valid age for open pane{inv_note} — cannot prove {min_idle_seconds:.0f}s quiet (O5)"
                ],
                "done_markdown": "",
            }
        if age_s < min_idle_seconds:
            return {
                "done": False,
                "status": "INCOMPLETE",
                "why_done": "",
                "evidence": [],
                "blocking_reasons": [
                    f"Transcript updated {age_s:.0f}s ago (< {min_idle_seconds:.0f}s quiet threshold)"
                ],
                "done_markdown": "",
            }
    elif isinstance(age_s, (int, float)) and age_s < min_idle_seconds:
        return {
            "done": False,
            "status": "INCOMPLETE",
            "why_done": "",
            "evidence": [],
            "blocking_reasons": [
                f"Transcript updated {age_s:.0f}s ago (< {min_idle_seconds:.0f}s quiet threshold)"
            ],
            "done_markdown": "",
        }

    # 5. --stop-on-idle mode: idle + no active process + verified quiet transcript is enough.
    if stop_mode == "stop_on_idle":
        ev = [
            f"Pane state verified `{pane_state}` with no active child processes or modals",
        ]
        if isinstance(age_s, (int, float)):
            ev.append(f"Agent transcript quiet for {age_s:.0f}s (mtime {ts.get('mtime', '')})")
        why = "Pane returned cleanly to idle/exited state (--stop-on-idle mode)."
        return {
            "done": True,
            "status": "WORK_COMPLETE",
            "why_done": why,
            "evidence": ev,
            "blocking_reasons": [],
            "done_markdown": format_done_markdown(
                session_label=session_label, window_label=window_label, why_done=why, evidence=ev
            ),
        }

    # 6. Default O3 fail-closed work_completed gate (PR merged + cleaned up!).
    blocking: list[str] = []
    evidence: list[str] = []

    # T13: Degraded brot.db probe fails closed (distinct from absent or intentional --no-brot skipped).
    brot_probe = probes.get("brot") or {}
    if brot_probe.get("status") in ("degraded", "error"):
        return {
            "done": False,
            "status": "DEGRADED",
            "why_done": "",
            "evidence": [],
            "blocking_reasons": [
                f"⚠ brot.db probe degraded ({brot_probe.get('reason') or 'read error'}) — cannot verify cleanup records (O5)"
            ],
            "done_markdown": "",
        }

    gh_probe = probes.get("github") or {}
    gh_degraded = gh_probe.get("status") in ("degraded", "error")
    gh_errors = gh_probe.get("errors") or {}
    gh_truncated = set(gh_probe.get("truncated_repos") or [])
    gh_succeeded = set(gh_probe.get("repos_succeeded") or [])

    # Check GitHub probe degradation/truncation on any feature branch / worktree / mined PR (T4, CR17, O5).
    has_feature_work = any(
        gi.get("is_git") and (gi.get("is_worktree") or gi.get("branch") not in ("", "main", "master", "HEAD"))
        for gi in git_infos
    )
    if gh_degraded and (has_feature_work or related_prs):
        slugs = {gi.get("github_slug", "") for gi in git_infos if gi.get("github_slug")}
        # CR17: Global failure (e.g. gh missing, reason set, or target slug not confirmed in repos_succeeded)
        # MUST fail closed as DEGRADED; an unrelated repo error does NOT block a confirmed-succeeded slug.
        global_failure = bool(gh_probe.get("reason")) or gh_probe.get("status") == "error"
        slug_unverified = bool(slugs) and any(
            (s in gh_errors) or (s in gh_truncated) or (gh_succeeded and s not in gh_succeeded)
            for s in slugs
        )
        if global_failure or not slugs or slug_unverified:
            return {
                "done": False,
                "status": "DEGRADED",
                "why_done": "",
                "evidence": [],
                "blocking_reasons": [
                    f"⚠ GitHub PR probe degraded/truncated ({gh_probe.get('reason') or gh_errors or sorted(gh_truncated)}) — cannot verify PR merge state (O5)"
                ],
                "done_markdown": "",
            }

    # Check PR states
    open_prs = [p for p in related_prs if str(p.get("state") or "").upper() == "OPEN"]
    merged_prs = [p for p in related_prs if str(p.get("state") or "").upper() == "MERGED"]
    closed_prs = [p for p in related_prs if str(p.get("state") or "").upper() == "CLOSED"]

    for pr in open_prs:
        ref = f"{pr.get('repo', '')}#{pr.get('number', '?')}"
        blocking.append(
            f"PR {ref} is still OPEN (mergeable={pr.get('mergeable') or 'UNKNOWN'}, "
            f"unresolved_threads={pr.get('unresolved_thread_count', 0)}, "
            f"failing_checks={len(pr.get('failing_checks') or [])})"
        )
    for pr in merged_prs:
        ref = f"{pr.get('repo', '')}#{pr.get('number', '?')}"
        evidence.append(f"PR {ref} verified MERGED (mergedAt {pr.get('mergedAt') or 'recorded'})")
    for pr in closed_prs:
        ref = f"{pr.get('repo', '')}#{pr.get('number', '?')}"
        evidence.append(f"PR {ref} is CLOSED")

    # Check git worktrees, dirty state, unpushed commits, and T12 git probe health!
    merged_branches = {p.get("headRefName") for p in merged_prs if p.get("headRefName")}
    for gi in git_infos:
        if not gi.get("exists"):
            evidence.append(f"Previous worktree/directory removed from disk: {gi.get('path')}")
            continue
        if gi.get("git_probe_failed"):
            return {
                "done": False,
                "status": "DEGRADED",
                "why_done": "",
                "evidence": [],
                "blocking_reasons": [
                    f"⚠ Git probe failed in {gi.get('path')}: {'; '.join(gi.get('git_errors') or ['git rev-parse failed'])} (O5)"
                ],
                "done_markdown": "",
            }
        if not gi.get("is_git"):
            continue
        top = gi.get("toplevel") or gi.get("path")
        br = gi.get("branch") or ""
        # T12: Failed required git checks fail closed as DEGRADED!
        if gi.get("status_ok") is False or gi.get("ahead_ok") is False or gi.get("merge_base_ok") is False or gi.get("git_errors"):
            return {
                "done": False,
                "status": "DEGRADED",
                "why_done": "",
                "evidence": [],
                "blocking_reasons": [
                    f"⚠ Git verification failed in {top}: {'; '.join(gi.get('git_errors') or ['required git check failed'])} (O5)"
                ],
                "done_markdown": "",
            }
        if gi.get("is_worktree"):
            if os.path.realpath(top) in shared_wt:
                evidence.append(f"Worktree {top} is shared with another window (preserved)")
            else:
                blocking.append(f"Solely-owned linked worktree still exists on disk: {top} (branch `{br}`)")
        if gi.get("dirty_count", 0) > 0:
            blocking.append(f"Working tree has {gi['dirty_count']} uncommitted file(s) in {top}")
        if (
            gi.get("ahead", 0) > 0
            and not gi.get("is_ancestor_of_origin_default")
            and br not in merged_branches
        ):
            blocking.append(
                f"Branch `{br}` has {gi['ahead']} unmerged commit(s) ahead of {gi.get('default_ref') or 'default branch'}"
            )
        if not gi.get("is_worktree") and gi.get("dirty_count", 0) == 0 and (
            gi.get("ahead", 0) == 0 or gi.get("is_ancestor_of_origin_default") or br in merged_branches
        ):
            evidence.append(f"Git checkout clean on `{br}` in {top} (0 dirty files, 0 unmerged commits)")

    # Check active brot.db objects
    if matched_brot:
        ids = ", ".join(str(b["id"]) for b in matched_brot[:5])
        blocking.append(f"{len(matched_brot)} active brot.db object(s) not yet cleaned ({ids})")
    elif brot_probe.get("status") == "ok":
        evidence.append("brot.db: 0 active uncleaned objects for this window")

    if blocking:
        return {
            "done": False,
            "status": "INCOMPLETE",
            "why_done": "",
            "evidence": evidence,
            "blocking_reasons": blocking,
            "done_markdown": "",
        }

    # All objective O3 gates passed!
    evidence.append(f"Pane state verified `{pane_state}` with no active child processes or modals")
    if isinstance(age_s, (int, float)):
        evidence.append(f"Agent transcript quiet for {age_s:.0f}s (mtime {ts.get('mtime', '')})")
    if merged_prs:
        refs = ", ".join(f"{p.get('repo', '')}#{p.get('number', '?')}" for p in merged_prs)
        why = f"PR(s) {refs} merged and local worktree/branch/brot cleanup verified complete."
    elif pane_state == "exited":
        why = "Agent exited cleanly with zero open PRs, unpushed commits, or uncleaned worktrees."
    else:
        why = "Task finished cleanly with zero open PRs, uncommitted edits, active timers, or uncleaned worktrees."

    return {
        "done": True,
        "status": "WORK_COMPLETE",
        "why_done": why,
        "evidence": evidence,
        "blocking_reasons": [],
        "done_markdown": format_done_markdown(
            session_label=session_label, window_label=window_label, why_done=why, evidence=evidence
        ),
    }
