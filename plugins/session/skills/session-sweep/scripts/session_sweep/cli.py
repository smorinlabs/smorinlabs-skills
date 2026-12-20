"""CLI entrypoint for session-sweep (Small-CLI minimal tier, stdlib Python >=3.11)."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .collect import build_clusters, collect_fleet
from .fresh import backup_dirty, check_fresh, render_tables_markdown, write_private_file
from .verify import verify_verdicts

MAX_INDEX_RANGE_SPAN = 10000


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


def _parse_indices(raw: str, *, max_allowed: int | None = None) -> list[int]:
    out: list[int] = []
    for tok in raw.replace("#", "").split(","):
        tok = tok.strip()
        if not tok:
            continue
        if "-" in tok:
            a_s, _, b_s = tok.partition("-")
            a, b = int(a_s), int(b_s)
            if a <= 0 or b <= 0 or a > b:
                raise ValueError(f"Invalid range {tok}")
            if (b - a + 1) > MAX_INDEX_RANGE_SPAN:
                raise ValueError(f"Range {tok} exceeds maximum span ({MAX_INDEX_RANGE_SPAN})")
            if max_allowed is not None and b > max_allowed:
                raise ValueError(f"Range {tok} exceeds report window count ({max_allowed})")
            out.extend(range(a, b + 1))
        else:
            val = int(tok)
            if val <= 0:
                raise ValueError(f"Invalid index {tok}")
            out.append(val)
    return list(dict.fromkeys(out))


def build_parser() -> argparse.ArgumentParser:
    p = _JsonArgumentParser(
        prog="session-sweep",
        description="Read-only fleet collector, accuracy verifier, and freshness gate for Rex session sweeps.",
        allow_abbrev=False,
    )
    p.add_argument("--version", action="version", version=f"session-sweep {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    c_col = sub.add_parser("collect", help="Collect Rex, process, transcript, git, GitHub PR, and brot.db facts.", allow_abbrev=False)
    c_col.add_argument("--out-dir", required=True, help="Directory (mode 0700) to write sweep-facts.json and cluster packets (mode 0600).")
    c_col.add_argument("--session", action="append", default=[], help="Optional Rex session label or ID filter (repeatable; full fleet still scanned for shared checkout ownership).")
    c_col.add_argument("--max-per-cluster", type=int, default=12, help="Max windows per semantic audit cluster (default 12).")
    c_col.add_argument("--no-gh", action="store_true", help="Skip GitHub GraphQL PR lookups (marks github probe skipped).")
    c_col.add_argument("--no-brot", action="store_true", help="Skip global read-only brot.db inspection.")
    c_col.add_argument("--timeout", type=int, default=20, help="Per-subprocess timeout in seconds for Rex, git, process, session-inventory, and GitHub queries (default 20).")

    c_clu = sub.add_parser("clusters", help="Rebuild repo-clustered Evidence Packets from an existing sweep-facts.json.", allow_abbrev=False)
    c_clu.add_argument("--facts", required=True, help="Path to sweep-facts.json.")
    c_clu.add_argument("--out-dir", required=True, help="Directory to write cluster_<id>.json files.")
    c_clu.add_argument("--max-per-cluster", type=int, default=12, help="Max windows per cluster (default 12).")

    c_ver = sub.add_parser("verify", help="Enforce hard accuracy guarantees G1–G5 against subagent verdicts.", allow_abbrev=False)
    c_ver.add_argument("--facts", required=True, help="Path to sweep-facts.json.")
    c_ver.add_argument("--verdicts", required=True, help="Path to combined verdicts JSON file.")
    c_ver.add_argument("--out", required=True, help="Output path for verified.json.")
    c_ver.add_argument("--strict", action="store_true", help="Exit 1 if any G4 schema/partition violation is present.")

    c_ren = sub.add_parser("render-tables", help="Render the 6-bucket numbered Markdown tables from verified.json.", allow_abbrev=False)
    c_ren.add_argument("--verified", required=True, help="Path to verified.json.")
    c_ren.add_argument("-o", "--output", choices=("md", "json"), default="md", help="Output format (default md).")

    c_fr = sub.add_parser("check-fresh", help="Re-verify live fingerprints before Phase 2 execution.", allow_abbrev=False)
    c_fr.add_argument("--verified", required=True, help="Path to verified.json.")
    c_fr.add_argument("--indices", required=True, help="Comma-separated window indices or bounded ranges (e.g. 2,3,8-12).")
    c_fr.add_argument("--timeout", type=int, default=15, help="Per-subprocess timeout in seconds for Rex, git, and GitHub rechecks (default 15).")

    c_bk = sub.add_parser("backup-dirty", help="Write unique 0600 binary .patch (+ untracked archive) backup before forced cleanup.", allow_abbrev=False)
    c_bk.add_argument("--out-dir", required=True, help="Scratch directory (mode 0700) to store backup artifacts.")
    c_bk.add_argument("--worktree", help="Dirty git worktree path to back up (tracked binary diff + untracked tar.gz).")
    c_bk.add_argument("--stash-repo", help="Git repository path containing stash to back up (binary + untracked).")
    c_bk.add_argument("--stash-ref", default="stash@{0}", help="Stash ref to back up (default stash@{0}).")

    return p


def _ensure_private_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path, 0o700)
    except OSError:
        pass


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "collect":
            out_dir = Path(args.out_dir)
            _ensure_private_dir(out_dir)
            facts = collect_fleet(
                session_filters=args.session or None,
                use_gh=not args.no_gh,
                use_brot=not args.no_brot,
                timeout=args.timeout,
            )
            facts_path = out_dir / "sweep-facts.json"
            write_private_file(facts_path, json.dumps(facts, indent=2))
            clusters = build_clusters(facts, max_per_cluster=args.max_per_cluster)
            cluster_files: list[str] = []
            for cl in clusters:
                cf = out_dir / f"cluster_{cl['cluster_id']:02d}.json"
                write_private_file(cf, json.dumps(cl, indent=2))
                cluster_files.append(str(cf))
            summary_out = {
                "ok": True,
                "collected_at": facts["collected_at"],
                "facts_path": str(facts_path),
                "cluster_files": cluster_files,
                "summary": facts["summary"],
                "probes": facts["probes"],
                "clusters": [
                    {
                        "cluster_id": cl["cluster_id"],
                        "window_indices": cl["window_indices"],
                        "needs_semantic_audit": cl["needs_semantic_audit"],
                        "file": cluster_files[i],
                    }
                    for i, cl in enumerate(clusters)
                ],
            }
            sys.stdout.write(json.dumps(summary_out, indent=2) + "\n")
            return 0

        if args.command == "clusters":
            facts = json.loads(Path(args.facts).read_text(encoding="utf-8"))
            out_dir = Path(args.out_dir)
            _ensure_private_dir(out_dir)
            clusters = build_clusters(facts, max_per_cluster=args.max_per_cluster)
            files = []
            for cl in clusters:
                cf = out_dir / f"cluster_{cl['cluster_id']:02d}.json"
                write_private_file(cf, json.dumps(cl, indent=2))
                files.append(str(cf))
            sys.stdout.write(
                json.dumps(
                    {
                        "ok": True,
                        "cluster_count": len(clusters),
                        "cluster_files": files,
                        "clusters": [
                            {
                                "cluster_id": cl["cluster_id"],
                                "window_indices": cl["window_indices"],
                                "needs_semantic_audit": cl["needs_semantic_audit"],
                            }
                            for cl in clusters
                        ],
                    },
                    indent=2,
                )
                + "\n"
            )
            return 0

        if args.command == "verify":
            facts = json.loads(Path(args.facts).read_text(encoding="utf-8"))
            verdicts = json.loads(Path(args.verdicts).read_text(encoding="utf-8"))
            result = verify_verdicts(facts, verdicts)
            out_path = Path(args.out)
            write_private_file(out_path, json.dumps(result, indent=2))
            sys.stdout.write(
                json.dumps(
                    {
                        "ok": result["ok"],
                        "verified_path": str(out_path),
                        "summary": result["summary"],
                        "overrides": result["overrides"],
                        "violations": result["violations"],
                    },
                    indent=2,
                )
                + "\n"
            )
            if args.strict and not result["ok"]:
                return 1
            return 0

        if args.command == "render-tables":
            verified = json.loads(Path(args.verified).read_text(encoding="utf-8"))
            if args.output == "json":
                sys.stdout.write(json.dumps(verified, indent=2) + "\n")
            else:
                sys.stdout.write(render_tables_markdown(verified))
            return 0

        if args.command == "check-fresh":
            verified = json.loads(Path(args.verified).read_text(encoding="utf-8"))
            known_max = max((int(k) for k in (verified.get("fingerprints") or {}).keys() if str(k).isdigit()), default=0)
            try:
                indices = _parse_indices(args.indices, max_allowed=known_max or None)
            except ValueError as exc:
                return _err("USAGE_ERROR", str(exc), exit_code=2)
            res = check_fresh(verified, indices, timeout=args.timeout)
            sys.stdout.write(json.dumps(res, indent=2) + "\n")
            return 0 if res["ok"] else 1

        if args.command == "backup-dirty":
            if not args.worktree and not args.stash_repo:
                return _err("USAGE_ERROR", "Provide at least one of --worktree or --stash-repo", exit_code=2)
            res = backup_dirty(
                out_dir=args.out_dir,
                worktree=args.worktree,
                stash_repo=args.stash_repo,
                stash_ref=args.stash_ref,
            )
            sys.stdout.write(json.dumps(res, indent=2) + "\n")
            return 0 if res["ok"] else 1

        return _err("USAGE_ERROR", f"Unknown command: {args.command}", exit_code=2)
    except (OSError, RuntimeError, ValueError) as exc:
        return _err("RUNTIME_ERROR", str(exc), exit_code=1)
