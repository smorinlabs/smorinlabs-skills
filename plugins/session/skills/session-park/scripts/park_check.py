"""Read-only verification for Session Park. Python 3.11+, standard library."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys


class Unverified(Exception):
    """A prerequisite for a meaningful comparison was missing."""


def git(repo, *args):
    # Do not let inherited repository overrides select a different checkout.
    env = {k: v for k, v in os.environ.items()
           if k not in {"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE"}}
    env["GIT_TERMINAL_PROMPT"] = "0"
    result = subprocess.run(["git", "--no-optional-locks", "-C", repo, *args],
                            env=env, capture_output=True, stdin=subprocess.DEVNULL,
                            timeout=30)
    if result.returncode:
        # Git diagnostics can contain remote credentials.
        raise Unverified("git probe failed")
    return result.stdout.decode().splitlines()


def branch_tip(repo, remote, branch, expected):
    if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", expected):
        raise Unverified("expected a full lowercase commit ID")
    if remote.startswith("-") or remote not in git(repo, "remote"):
        raise Unverified("expected a configured remote name")
    ref = "refs/heads/" + branch
    git(repo, "check-ref-format", ref)
    rows = git(repo, "ls-remote", "--refs", "--", remote, ref)
    matches = [line.split("\t")[0] for line in rows if line.endswith("\t" + ref)]
    if not rows:
        return {"match": False, "reason": "branch not advertised"}
    if len(matches) != 1 or not re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", matches[0]):
        raise Unverified("ambiguous remote response")
    return {"match": matches[0] == expected, "actual": matches[0], "expected": expected}


def fingerprint(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def inventory(root):
    """Read a trusted, quiescent tree without following symbolic links."""
    files = {}

    def visit(path):
        before = path.lstat()
        if stat.S_ISDIR(before.st_mode):
            for child in sorted(path.iterdir()):
                visit(child)
        elif stat.S_ISREG(before.st_mode):
            with path.open("rb") as stream:
                if fingerprint(os.fstat(stream.fileno())) != fingerprint(before):
                    raise Unverified("file changed before hashing")
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            files[path.relative_to(root).as_posix()] = {"bytes": before.st_size, "sha256": digest}
        else:
            raise Unverified("symlink or special file in payload")
        if fingerprint(path.lstat()) != fingerprint(before):
            raise Unverified("payload changed during inventory")

    if not stat.S_ISDIR(root.lstat().st_mode):
        raise Unverified("expected a directory")
    visit(root)
    if not files:
        raise Unverified("empty payload")
    return files


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise Unverified("duplicate manifest key")
    return result


def verify(manifest, root):
    # Compare keys only. Never use an untrusted manifest path to open a file.
    data = json.loads(manifest.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    if (not isinstance(data, dict) or set(data) != {"format", "files"}
            or data["format"] != "session-park-v1"
            or not isinstance(data["files"], dict) or not data["files"]):
        raise Unverified("invalid or empty manifest")
    expected = data["files"]
    for name, entry in expected.items():
        if (not name or name.startswith("/") or any(part in ("", ".", "..") for part in name.split("/"))
                or not isinstance(entry, dict) or set(entry) != {"bytes", "sha256"}
                or type(entry["bytes"]) is not int or entry["bytes"] < 0
                or not isinstance(entry["sha256"], str)
                or not re.fullmatch("[a-f0-9]{64}", entry["sha256"])):
            raise Unverified("invalid manifest entry")
    actual = inventory(root)
    return {"match": actual == expected, "expected_files": len(expected),
            "observed_files": len(actual), "missing": sorted(expected.keys() - actual.keys()),
            "extra": sorted(actual.keys() - expected.keys()),
            "changed": sorted(k for k in actual.keys() & expected.keys() if actual[k] != expected[k])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    branch = commands.add_parser("branch", help="compare an exact remote branch tip")
    branch.add_argument("repo", type=Path)
    for name in ("remote", "branch", "commit"):
        branch.add_argument(name)
    create = commands.add_parser("manifest", help="emit relative paths, byte counts and SHA-256")
    create.add_argument("root", type=Path)
    check = commands.add_parser("verify", help="compare a restored directory with a trusted manifest")
    check.add_argument("manifest", type=Path)
    check.add_argument("root", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "branch":
            result = branch_tip(args.repo, args.remote, args.branch, args.commit)
        elif args.action == "manifest":
            result = {"format": "session-park-v1", "files": inventory(args.root)}
        else:
            result = verify(args.manifest, args.root)
    except (Unverified, OSError, ValueError, subprocess.SubprocessError, RecursionError) as exc:
        reason = str(exc) if isinstance(exc, Unverified) else type(exc).__name__
        print(json.dumps({"error": reason}), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 1 if result.get("match") is False else 0


if __name__ == "__main__":
    sys.exit(main())
