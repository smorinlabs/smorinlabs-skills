#!/usr/bin/env python3
"""Deterministic structural validator for feature-harness catalogs.

Pure Python 3 standard library (zero third-party dependencies).
Checks schema markers, trunk/file parity, ID uniqueness, derived trunk glyphs,
minimal contract + per-feature/per-repo opt-outs, sunset & successor graph
integrity, optional references, branch-merge ID collisions, and advisory
cross-harness consistency with canonical project-harness repos.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

FEATURE_SCHEMA_MARKER = "<!-- feature-harness:schema=1 -->"
PROJECT_SCHEMA_MARKER = "<!-- project-harness:schema=1 -->"

VALID_AVAILABILITY = ("proposed", "preview", "available", "removed", "withdrawn")
VALID_SUPPORT = ("supported", "deprecated")

FIELD_ALIASES: dict[str, str] = {
    "why": "why",
    "what": "what",
    "user-stories": "user-stories",
    "user stories": "user-stories",
    "stories": "user-stories",
    "behavioral-guarantees": "behavioral-guarantees",
    "behavioral guarantees": "behavioral-guarantees",
    "guarantees": "behavioral-guarantees",
    "contract": "contract",
    "non-goals": "non-goals",
    "non-goals & boundaries": "non-goals",
    "non-goals and boundaries": "non-goals",
    "boundaries": "non-goals",
    "scope": "non-goals",
    "history": "history",
    "changelog": "history",
    "sunset-alternative": "sunset-alternative",
    "user alternative": "sunset-alternative",
    "alternative": "sunset-alternative",
    "migration": "sunset-alternative",
    "references": "references",
    "refs": "references",
}

SECTION_MAP: dict[str, str] = {
    "why": "why",
    "what": "what",
    "user stories": "user-stories",
    "behavioral guarantees": "behavioral-guarantees",
    "guarantees": "behavioral-guarantees",
    "non-goals & boundaries": "non-goals",
    "non-goals and boundaries": "non-goals",
    "non-goals": "non-goals",
    "boundaries": "non-goals",
    "scope": "non-goals",
    "history": "history",
    "changelog": "history",
    "retired user stories": "retired-user-stories",
    "sunset / deprecation": "sunset",
    "sunset/deprecation": "sunset",
    "sunset": "sunset",
    "deprecation": "sunset",
    "open questions": "open-questions",
    "notes": "notes",
}

TRUNK_ROW_RE = re.compile(
    r"^\s*-\s+\[(?P<glyph>[^\]]+)\]\s+\*\*(?P<fid>F\d+)\*\*\s+—\s+"
    r"\[(?P<title>[^\]]+)\]\((?P<link>[^)]+)\)(?P<tail>.*)$"
)
LEGACY_TRUNK_ROW_RE = re.compile(r"^\s*-\s+\[[^\]]+\]\s+\*\*(?P<fid>F\d+)\*\*")
FEATURE_FILE_RE = re.compile(r"^(?P<fid>F\d+)-(?P<slug>.+)\.md$")
META_BULLET_RE = re.compile(r"^\s*-\s+\*\*(?P<label>[^:*]+):\*\*\s*(?P<value>.+?)\s*$")
H1_RE = re.compile(r"^#\s+(?P<fid>F\d+)\s+(?:—|--|-|–)\s+(?P<title>.+?)\s*$")
H2_RE = re.compile(r"^##\s+(?P<heading>.+?)\s*$")
H3_RE = re.compile(r"^###\s+(?P<heading>.+?)\s*$")
STORY_ID_RE = re.compile(r"^\s*-\s+\[(?P<sid>(?P<fid>F\d+)-US\d+)\]\s*(?P<text>.*)$")
PLAIN_BULLET_RE = re.compile(r"^\s*-\s+\S+")
FID_TOKEN_RE = re.compile(r"\b(F\d+)\b")
STORY_TOKEN_RE = re.compile(r"\b(F\d+-US\d+)\b")
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]*)?\)")
NA_PREFIX_RE = re.compile(r"^(?:n/a|not\s+applicable)\b", re.IGNORECASE)

PROJECT_TRUNK_ROW_RE = re.compile(
    r"^\s*-\s+\[(?P<glyph>[? ~x>\-])\]\s+\*\*(?P<pid>P\d+[a-z]?)\*\*\s+—\s+"
    r"\[(?P<title>[^\]]+)\]\((?P<link>projects/P\d+[a-z]?-[^)]+\.md)\)"
)
PROJECT_FEATURE_REF_RE = re.compile(
    r"(?P<verb>introduces|modifies|deprecates|sunsets|relies\s+on)\s+"
    r"(?P<target>F\d+(?:-US\d+)?)",
    re.IGNORECASE,
)


@dataclass
class Finding:
    check: str
    severity: str  # "error" | "warning" | "info"
    target: str
    detail: str
    evidence: str = ""


@dataclass
class TrunkRow:
    fid: str
    glyph: str
    title: str
    link: str
    section: str  # "product-catalog" | "proposals" | "other"
    tail: str
    line_no: int
    raw: str


@dataclass
class FeatureDoc:
    fid: str
    path: Path
    rel_path: str
    h1_fid: str | None
    title: str | None
    meta: dict[str, list[str]] = field(default_factory=dict)
    availability: str | None = None
    availability_raw: str | None = None
    support: str = "supported"
    support_explicit: bool = False
    not_applicable: set[str] = field(default_factory=set)
    sections: dict[str, str] = field(default_factory=dict)
    section_na: set[str] = field(default_factory=set)
    active_stories: list[tuple[str, int, str]] = field(default_factory=list)
    retired_stories: list[tuple[str, int, str]] = field(default_factory=list)
    active_plain_story_count: int = 0
    superseded_by: list[str] = field(default_factory=list)
    supersedes: list[str] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)
    text: str = ""


def normalize_field_key(raw: str) -> str | None:
    cleaned = re.sub(r"\([^)]*\)", "", raw).strip().lower()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return FIELD_ALIASES.get(cleaned)


def strip_html_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL).strip()


ARROW_TAIL_RE = re.compile(r"→\s*([^)*\n]+)")
SUNSET_ALT_RE = re.compile(
    r"(?im)^\s*(?:-\s*)?(?:\*\*)?(?:user\s+alternative|alternative)(?:\*\*)?:\s*\S+"
)
REF_META_LABELS = (
    "trunk",
    "spec",
    "docs",
    "depends on",
    "superseded by",
    "supersedes",
    "discussion",
    "prior art",
)


def is_within_repo(repo: Path, path: Path) -> bool:
    try:
        return path.resolve().is_relative_to(repo.resolve())
    except (OSError, ValueError):
        return False


def iter_uncommented_nonfenced_lines(lines: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Return (line_no, text) pairs excluding fenced code blocks and HTML comments."""
    result: list[tuple[int, str]] = []
    in_fence: str | None = None
    in_comment = False

    for lno, raw in lines:
        stripped = raw.lstrip()
        if not in_comment:
            fence_match = re.match(r"^(`{3,}|~{3,})", stripped)
            if fence_match:
                marker = fence_match.group(1)[0]
                if in_fence is None:
                    in_fence = marker
                elif in_fence == marker:
                    in_fence = None
                continue
        if in_fence is not None:
            continue

        line = raw
        if in_comment:
            end_idx = line.find("-->")
            if end_idx == -1:
                continue
            line = line[end_idx + 3 :]
            in_comment = False

        while "<!--" in line:
            start_idx = line.find("<!--")
            end_idx = line.find("-->", start_idx + 4)
            if end_idx == -1:
                line = line[:start_idx]
                in_comment = True
                break
            line = line[:start_idx] + line[end_idx + 3 :]

        if line.strip():
            result.append((lno, line))
    return result


def parse_enum_prefix(raw: str | None, valid: tuple[str, ...]) -> str | None:
    if not raw:
        return None
    token = re.split(r"[\s(\u2014\-:,]+", raw.strip().lower(), maxsplit=1)[0]
    return token if token in valid else None


def load_config(repo: Path, findings: list[Finding]) -> dict[str, Any]:
    cfg_path = repo / ".feature-harness" / "feature-harness.config.json"
    default: dict[str, Any] = {
        "schema": 1,
        "unused_fields": set(),
        "required_fields": ["why", "contract"],
    }
    if not cfg_path.is_file():
        return default
    if not is_within_repo(repo, cfg_path):
        findings.append(
            Finding(
                check="config",
                severity="error",
                target=str(cfg_path.relative_to(repo)),
                detail="Config file resolves outside the repository root.",
            )
        )
        return default
    try:
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        findings.append(
            Finding(
                check="config",
                severity="error",
                target=str(cfg_path.relative_to(repo)),
                detail=f"Could not parse config JSON: {exc}",
            )
        )
        return default

    if not isinstance(raw, dict):
        findings.append(
            Finding(
                check="config",
                severity="error",
                target=str(cfg_path.relative_to(repo)),
                detail=f"Config root must be a JSON object, got {type(raw).__name__}.",
            )
        )
        return default

    unused: set[str] = set()
    if "unused_fields" in raw:
        unused_raw = raw["unused_fields"]
        if not isinstance(unused_raw, list):
            findings.append(
                Finding(
                    check="config",
                    severity="error",
                    target=str(cfg_path.relative_to(repo)),
                    detail=f"`unused_fields` must be a JSON list, got {type(unused_raw).__name__}.",
                )
            )
        else:
            for item in unused_raw:
                norm = normalize_field_key(str(item))
                if norm:
                    unused.add(norm)
                else:
                    findings.append(
                        Finding(
                            check="config",
                            severity="warning",
                            target=str(cfg_path.relative_to(repo)),
                            detail=f"Unknown field key in unused_fields: {item!r}",
                        )
                    )

    if "required_fields" in raw:
        req_raw = raw["required_fields"]
        if not isinstance(req_raw, list):
            findings.append(
                Finding(
                    check="config",
                    severity="error",
                    target=str(cfg_path.relative_to(repo)),
                    detail=f"`required_fields` must be a JSON list, got {type(req_raw).__name__}.",
                )
            )
        else:
            req: list[str] = []
            for item in req_raw:
                norm = normalize_field_key(str(item))
                if norm:
                    req.append(norm)
                else:
                    findings.append(
                        Finding(
                            check="config",
                            severity="warning",
                            target=str(cfg_path.relative_to(repo)),
                            detail=f"Unknown field key in required_fields: {item!r}",
                        )
                    )
            default["required_fields"] = req
    default["unused_fields"] = unused
    return default


def parse_trunk(features_md: Path, findings: list[Finding]) -> tuple[bool, list[TrunkRow]]:
    text = features_md.read_text(encoding="utf-8")
    has_marker = FEATURE_SCHEMA_MARKER in text
    rows: list[TrunkRow] = []
    current_section = "other"
    in_code_block = False

    for idx, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            continue
        h2 = H2_RE.match(line)
        if h2:
            heading = h2.group("heading").strip().lower()
            if heading == "product catalog":
                current_section = "product-catalog"
            elif heading == "proposals":
                current_section = "proposals"
            else:
                current_section = "other"
            continue

        m = TRUNK_ROW_RE.match(line)
        if m:
            rows.append(
                TrunkRow(
                    fid=m.group("fid"),
                    glyph=m.group("glyph").strip(),
                    title=m.group("title").strip(),
                    link=m.group("link").strip(),
                    section=current_section,
                    tail=m.group("tail").strip(),
                    line_no=idx,
                    raw=line.strip(),
                )
            )
        elif LEGACY_TRUNK_ROW_RE.match(line) and current_section in ("product-catalog", "proposals"):
            fid = LEGACY_TRUNK_ROW_RE.match(line).group("fid")  # type: ignore[union-attr]
            findings.append(
                Finding(
                    check="trunk-row-link-format",
                    severity="error",
                    target=fid,
                    detail="Trunk row must use standard markdown-link format `- [<glyph>] **F<NN>** — [<Title>](features/F<NN>-<slug>.md)`.",
                    evidence=f"FEATURES.md:{idx}: {line.strip()}",
                )
            )
    return has_marker, rows


def parse_feature_file(repo: Path, path: Path, fid: str) -> FeatureDoc:
    text = path.read_text(encoding="utf-8")
    rel_path = path.relative_to(repo).as_posix()
    doc = FeatureDoc(fid=fid, path=path, rel_path=rel_path, h1_fid=None, title=None, text=text)

    lines = text.splitlines()
    current_section: str | None = None
    section_lines: dict[str, list[tuple[int, str]]] = {}
    in_code_block = False
    in_header_zone = True

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code_block = not in_code_block
            if current_section is not None:
                section_lines.setdefault(current_section, []).append((idx, line))
            continue
        if in_code_block:
            if current_section is not None:
                section_lines.setdefault(current_section, []).append((idx, line))
            continue

        if doc.h1_fid is None:
            h1 = H1_RE.match(line)
            if h1:
                doc.h1_fid = h1.group("fid")
                doc.title = h1.group("title").strip()
                continue

        h3 = H3_RE.match(line)
        if h3:
            in_header_zone = False
            heading_key = h3.group("heading").strip().lower()
            current_section = SECTION_MAP.get(heading_key, f"custom:{heading_key}")
            section_lines.setdefault(current_section, [])
            continue

        if in_header_zone:
            mb = META_BULLET_RE.match(line)
            if mb:
                label = mb.group("label").strip().lower()
                val = mb.group("value").strip()
                doc.meta.setdefault(label, []).append(val)
                continue

        if current_section is not None:
            section_lines.setdefault(current_section, []).append((idx, line))

    # Metadata extraction
    avail_vals = doc.meta.get("availability", [])
    if avail_vals:
        doc.availability_raw = avail_vals[0]
        doc.availability = parse_enum_prefix(avail_vals[0], VALID_AVAILABILITY)

    support_vals = doc.meta.get("support", [])
    if support_vals:
        doc.support_explicit = True
        parsed_support = parse_enum_prefix(support_vals[0], VALID_SUPPORT)
        doc.support = parsed_support if parsed_support else support_vals[0].strip().lower()

    for na_line in doc.meta.get("not applicable", []) + doc.meta.get("omitted", []):
        for part in re.split(r"[,;]+", na_line):
            norm = normalize_field_key(part)
            if norm:
                doc.not_applicable.add(norm)

    for sup_line in doc.meta.get("superseded by", []):
        doc.superseded_by.extend(FID_TOKEN_RE.findall(sup_line))

    for pre_line in doc.meta.get("supersedes", []):
        doc.supersedes.extend(FID_TOKEN_RE.findall(pre_line))

    for dep_line in doc.meta.get("depends on", []):
        stories = STORY_TOKEN_RE.findall(dep_line)
        covered_fids = {s.split("-")[0] for s in stories}
        doc.depends_on.extend(stories)
        for fid_tok in FID_TOKEN_RE.findall(dep_line):
            if fid_tok not in covered_fids or f"{fid_tok}-US" not in dep_line:
                if fid_tok not in doc.depends_on:
                    doc.depends_on.append(fid_tok)

    # Section body processing
    for sec_key, slines in section_lines.items():
        body = strip_html_comments("\n".join(line for _, line in slines))
        doc.sections[sec_key] = body
        if body and NA_PREFIX_RE.match(body):
            doc.section_na.add(sec_key)
        if sec_key == "user-stories":
            for lno, sline in iter_uncommented_nonfenced_lines(slines):
                sm = STORY_ID_RE.match(sline)
                if sm:
                    doc.active_stories.append((sm.group("sid"), lno, sm.group("text").strip()))
                elif PLAIN_BULLET_RE.match(sline) and not NA_PREFIX_RE.match(sline.lstrip("- ").strip()):
                    doc.active_plain_story_count += 1
        elif sec_key == "retired-user-stories":
            for lno, sline in iter_uncommented_nonfenced_lines(slines):
                sm = STORY_ID_RE.match(sline)
                if sm:
                    doc.retired_stories.append((sm.group("sid"), lno, sm.group("text").strip()))

    return doc


def expected_section_and_glyph(doc: FeatureDoc) -> tuple[str, str] | None:
    av = doc.availability
    if av == "proposed":
        return ("proposals", "?")
    if av == "withdrawn":
        return ("proposals", "/")
    if av == "removed":
        return ("product-catalog", "-")
    if av in ("available", "preview"):
        if doc.support == "deprecated":
            return ("product-catalog", "!")
        return ("product-catalog", "+" if av == "available" else "~")
    return None


def detect_canonical_projects(repo: Path) -> tuple[bool, dict[str, tuple[str, Path]]]:
    projects_md = repo / "PROJECTS.md"
    if not projects_md.is_file() or not is_within_repo(repo, projects_md):
        return False, {}
    text = projects_md.read_text(encoding="utf-8")
    has_marker = PROJECT_SCHEMA_MARKER in text
    entries: dict[str, tuple[str, Path]] = {}
    for line in text.splitlines():
        m = PROJECT_TRUNK_ROW_RE.match(line)
        if m:
            pid = m.group("pid")
            glyph = m.group("glyph")
            target = repo / m.group("link")
            entries[pid] = (glyph, target)
    return (has_marker or bool(entries)), entries


def check_branch_collisions(
    repo: Path,
    branch_ref: str,
    trunk_rows: list[TrunkRow],
    docs: dict[str, FeatureDoc],
    findings: list[Finding],
) -> None:
    ref_check = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--verify", "--quiet", f"{branch_ref}^{{commit}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if ref_check.returncode != 0:
        findings.append(
            Finding(
                check="branch-collision",
                severity="error",
                target=branch_ref,
                detail=(
                    f"Git ref `{branch_ref}` is unavailable; fetch it or pass a valid ref "
                    "to run `--check-branch`."
                ),
            )
        )
        return

    proc = subprocess.run(
        ["git", "-C", str(repo), "show", f"{branch_ref}:FEATURES.md"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        findings.append(
            Finding(
                check="branch-collision",
                severity="info",
                target=branch_ref,
                detail=f"Ref `{branch_ref}` exists but has no FEATURES.md; skipping branch ID collision check.",
            )
        )
        return

    base_map: dict[str, str] = {}
    for line in proc.stdout.splitlines():
        m = TRUNK_ROW_RE.match(line)
        if m:
            base_map[m.group("fid")] = m.group("link")

    mb_proc = subprocess.run(
        ["git", "-C", str(repo), "merge-base", "HEAD", branch_ref],
        capture_output=True,
        text=True,
        check=False,
    )
    merge_base = mb_proc.stdout.strip() if mb_proc.returncode == 0 else None

    mb_map: dict[str, str] = {}
    if merge_base:
        mb_trunk = subprocess.run(
            ["git", "-C", str(repo), "show", f"{merge_base}:FEATURES.md"],
            capture_output=True,
            text=True,
            check=False,
        )
        if mb_trunk.returncode == 0:
            for line in mb_trunk.stdout.splitlines():
                m = TRUNK_ROW_RE.match(line)
                if m:
                    mb_map[m.group("fid")] = m.group("link")

    for row in trunk_rows:
        if row.fid not in base_map:
            continue
        if base_map[row.fid] != row.link:
            findings.append(
                Finding(
                    check="branch-collision",
                    severity="error",
                    target=row.fid,
                    detail=(
                        f"{row.fid} points to {row.link} locally but {base_map[row.fid]} on {branch_ref}. "
                        "Renumber the provisional local feature before merging."
                    ),
                    evidence=f"FEATURES.md:{row.line_no}",
                )
            )
        elif merge_base and row.fid not in mb_map:
            p_base = subprocess.run(
                ["git", "-C", str(repo), "show", f"{branch_ref}:{base_map[row.fid]}"],
                capture_output=True,
                text=True,
                check=False,
            )
            local_text = docs[row.fid].text if row.fid in docs else None
            if p_base.returncode != 0 or local_text is None or p_base.stdout != local_text:
                findings.append(
                    Finding(
                        check="branch-collision",
                        severity="error",
                        target=row.fid,
                        detail=(
                            f"{row.fid} at `{row.link}` was independently allocated on both HEAD and "
                            f"`{branch_ref}` since the merge-base with different contents. "
                            "Renumber the provisional local feature before merging."
                        ),
                        evidence=f"FEATURES.md:{row.line_no}",
                    )
                )

    for fid, doc in docs.items():
        if fid not in base_map:
            continue
        p2 = subprocess.run(
            ["git", "-C", str(repo), "show", f"{branch_ref}:{base_map[fid]}"],
            capture_output=True,
            text=True,
            check=False,
        )
        if p2.returncode != 0:
            continue
        base_stories: dict[str, str] = {}
        for _, line in iter_uncommented_nonfenced_lines(list(enumerate(p2.stdout.splitlines(), start=1))):
            sm = STORY_ID_RE.match(line)
            if sm:
                base_stories[sm.group("sid")] = sm.group("text").strip()

        mb_stories: set[str] = set()
        if merge_base:
            p3 = subprocess.run(
                ["git", "-C", str(repo), "show", f"{merge_base}:{base_map[fid]}"],
                capture_output=True,
                text=True,
                check=False,
            )
            if p3.returncode == 0:
                for _, line in iter_uncommented_nonfenced_lines(list(enumerate(p3.stdout.splitlines(), start=1))):
                    sm = STORY_ID_RE.match(line)
                    if sm:
                        mb_stories.add(sm.group("sid"))

        for sid, lno, text in doc.active_stories + doc.retired_stories:
            if sid in base_stories and sid not in mb_stories and base_stories[sid] != text:
                findings.append(
                    Finding(
                        check="branch-collision",
                        severity="error",
                        target=fid,
                        detail=(
                            f"Story ID `{sid}` was independently added on `{branch_ref}` with different text. "
                            "Renumber the provisional local story ID before merging."
                        ),
                        evidence=f"{doc.rel_path}:{lno}",
                    )
                )


def validate_repo(
    repo: Path,
    only_feature: str | None = None,
    check_branch: str | None = None,
    detect_only: bool = False,
) -> dict[str, Any]:
    findings: list[Finding] = []
    features_md = repo / "FEATURES.md"
    features_dir = repo / "features"

    if not features_md.is_file() or not is_within_repo(repo, features_md):
        detail = (
            "FEATURES.md resolves outside the repository root."
            if features_md.exists() or features_md.is_symlink()
            else "No FEATURES.md found at repository root."
        )
        return {
            "recognized": False,
            "schema": None,
            "repo": str(repo),
            "feature_count": 0,
            "errors": 0 if detect_only else 1,
            "warnings": 0,
            "advisories": 1 if detect_only else 0,
            "findings": [
                asdict(
                    Finding(
                        check="schema-marker",
                        severity="info" if detect_only else "error",
                        target="FEATURES.md",
                        detail=detail,
                    )
                )
            ],
        }

    has_marker, trunk_rows = parse_trunk(features_md, findings)
    if not has_marker:
        findings.append(
            Finding(
                check="schema-marker",
                severity="info" if detect_only else "error",
                target="FEATURES.md",
                detail=f"FEATURES.md is missing the schema marker `{FEATURE_SCHEMA_MARKER}`.",
            )
        )
        if detect_only:
            return {
                "recognized": False,
                "schema": None,
                "repo": str(repo),
                "feature_count": 0,
                "errors": 0,
                "warnings": 0,
                "advisories": len(findings),
                "findings": [asdict(f) for f in findings],
            }

    if detect_only:
        projects_ok, _ = detect_canonical_projects(repo)
        return {
            "recognized": has_marker,
            "schema": 1 if has_marker else None,
            "project_harness_compatible": projects_ok,
            "repo": str(repo),
            "feature_count": len(trunk_rows),
            "errors": 0,
            "warnings": 0,
            "advisories": 0,
            "findings": [],
        }

    config = load_config(repo, findings)
    unused_fields: set[str] = config["unused_fields"]
    required_fields: list[str] = config["required_fields"]

    # Index trunk rows & check duplicate feature IDs
    trunk_by_fid: dict[str, TrunkRow] = {}
    for row in trunk_rows:
        if row.fid in trunk_by_fid:
            findings.append(
                Finding(
                    check="id-uniqueness",
                    severity="error",
                    target=row.fid,
                    detail=f"Duplicate trunk row for {row.fid}.",
                    evidence=f"FEATURES.md:{row.line_no}",
                )
            )
        else:
            trunk_by_fid[row.fid] = row

    # Discover feature files on disk (enforce repo containment before opening)
    disk_files: dict[str, list[Path]] = {}
    if features_dir.is_dir():
        for p in sorted(features_dir.iterdir()):
            if p.suffix != ".md":
                continue
            m = FEATURE_FILE_RE.match(p.name)
            if not m:
                continue
            if not is_within_repo(repo, p):
                findings.append(
                    Finding(
                        check="trunk-file-parity",
                        severity="error",
                        target=m.group("fid"),
                        detail=f"Feature file `features/{p.name}` resolves outside the repository root.",
                        evidence=f"features/{p.name}",
                    )
                )
                continue
            if p.is_file():
                disk_files.setdefault(m.group("fid"), []).append(p)

    for fid, paths in disk_files.items():
        if len(paths) > 1:
            findings.append(
                Finding(
                    check="id-uniqueness",
                    severity="error",
                    target=fid,
                    detail=f"Multiple files share feature ID {fid}: {', '.join(p.name for p in paths)}.",
                )
            )

    # Parse all in-repo feature docs
    docs: dict[str, FeatureDoc] = {}
    for fid, paths in disk_files.items():
        docs[fid] = parse_feature_file(repo, paths[0], fid)

    if only_feature and only_feature not in docs and only_feature not in trunk_by_fid:
        findings.append(
            Finding(
                check="scope",
                severity="error",
                target=only_feature,
                detail=f"Requested feature `{only_feature}` not found in FEATURES.md or features/.",
            )
        )

    # Trunk <-> file parity
    for row in trunk_rows:
        if only_feature and row.fid != only_feature:
            continue
        target_path = (repo / row.link).resolve()
        inside_repo = is_within_repo(repo, repo / row.link)
        if not inside_repo or not target_path.is_file():
            findings.append(
                Finding(
                    check="trunk-file-parity",
                    severity="error",
                    target=row.fid,
                    detail=f"Trunk link `{row.link}` does not resolve to an existing file in this repo.",
                    evidence=f"FEATURES.md:{row.line_no}",
                )
            )
        elif row.fid not in docs:
            findings.append(
                Finding(
                    check="trunk-file-parity",
                    severity="error",
                    target=row.fid,
                    detail=(
                        f"Trunk link `{row.link}` does not resolve to a matching feature contract "
                        f"`features/{row.fid}-*.md`."
                    ),
                    evidence=f"FEATURES.md:{row.line_no}",
                )
            )
        elif docs[row.fid].path.resolve() != target_path:
            findings.append(
                Finding(
                    check="trunk-file-parity",
                    severity="error",
                    target=row.fid,
                    detail=f"Trunk links to `{row.link}`, which does not match `{docs[row.fid].rel_path}`.",
                    evidence=f"FEATURES.md:{row.line_no}",
                )
            )

    for fid, doc in docs.items():
        if only_feature and fid != only_feature:
            continue
        if fid not in trunk_by_fid:
            findings.append(
                Finding(
                    check="trunk-file-parity",
                    severity="error",
                    target=fid,
                    detail=f"Feature file `{doc.rel_path}` has no corresponding row in FEATURES.md.",
                    evidence=doc.rel_path,
                )
            )

    # Global story index for cross-references
    all_active_stories: dict[str, str] = {}  # sid -> fid
    all_retired_stories: dict[str, str] = {}  # sid -> fid
    for fid, doc in docs.items():
        seen_in_doc: set[str] = set()
        for kind, entries in (("active", doc.active_stories), ("retired", doc.retired_stories)):
            for sid, lno, _ in entries:
                prefix = sid.split("-")[0]
                if not only_feature or fid == only_feature:
                    if prefix != fid:
                        findings.append(
                            Finding(
                                check="id-uniqueness",
                                severity="error",
                                target=fid,
                                detail=f"Story ID `{sid}` does not match file prefix `{fid}`.",
                                evidence=f"{doc.rel_path}:{lno}",
                            )
                        )
                    if sid in seen_in_doc:
                        findings.append(
                            Finding(
                                check="id-uniqueness",
                                severity="error",
                                target=fid,
                                detail=f"Duplicate story ID `{sid}` inside `{doc.rel_path}` (active + retired IDs must be unique).",
                                evidence=f"{doc.rel_path}:{lno}",
                            )
                        )
                seen_in_doc.add(sid)
                if kind == "active":
                    all_active_stories[sid] = fid
                else:
                    all_retired_stories[sid] = fid

    # Per-feature checks
    for fid, doc in docs.items():
        if only_feature and fid != only_feature:
            continue

        # H1 check
        if doc.h1_fid is None:
            findings.append(
                Finding(
                    check="minimum-contract",
                    severity="error",
                    target=fid,
                    detail=f"Missing `# {fid} — <Title>` H1 heading.",
                    evidence=doc.rel_path,
                )
            )
        elif doc.h1_fid != fid:
            findings.append(
                Finding(
                    check="minimum-contract",
                    severity="error",
                    target=fid,
                    detail=f"H1 ID `{doc.h1_fid}` does not match filename ID `{fid}`.",
                    evidence=doc.rel_path,
                )
            )

        # Trunk back-pointer check (required unless opted out per-feature or via repo unused_fields)
        trunk_vals = doc.meta.get("trunk", [])
        if not trunk_vals and "references" not in (doc.not_applicable | unused_fields):
            findings.append(
                Finding(
                    check="minimum-contract",
                    severity="error",
                    target=fid,
                    detail="Missing `- **Trunk:** [FEATURES.md](../FEATURES.md)` metadata bullet.",
                    evidence=doc.rel_path,
                )
            )

        # Availability & Support enum checks
        if doc.availability is None:
            findings.append(
                Finding(
                    check="minimum-contract",
                    severity="error",
                    target=fid,
                    detail=(
                        f"Missing or invalid `Availability` metadata ({doc.availability_raw!r}). "
                        f"Expected one of: {', '.join(VALID_AVAILABILITY)}."
                    ),
                    evidence=doc.rel_path,
                )
            )
        if doc.support_explicit and doc.support not in VALID_SUPPORT:
            findings.append(
                Finding(
                    check="minimum-contract",
                    severity="error",
                    target=fid,
                    detail=(
                        f"Invalid `Support` metadata ({doc.support!r}). "
                        f"Expected one of: {', '.join(VALID_SUPPORT)}."
                    ),
                    evidence=doc.rel_path,
                )
            )

        # Derived trunk glyph & section parity
        row = trunk_by_fid.get(fid)
        expected = expected_section_and_glyph(doc)
        if row and expected:
            exp_section, exp_glyph = expected
            if row.section != exp_section:
                findings.append(
                    Finding(
                        check="derived-glyph-parity",
                        severity="error",
                        target=fid,
                        detail=(
                            f"Trunk row is under `{row.section}`, but Availability `{doc.availability}` "
                            f"belongs under `{exp_section}`."
                        ),
                        evidence=f"FEATURES.md:{row.line_no}",
                    )
                )
            if row.glyph != exp_glyph:
                findings.append(
                    Finding(
                        check="derived-glyph-parity",
                        severity="error",
                        target=fid,
                        detail=(
                            f"Trunk glyph is `[{row.glyph}]`, but metadata "
                            f"(Availability={doc.availability}, Support={doc.support}) derives `[{exp_glyph}]`."
                        ),
                        evidence=f"FEATURES.md:{row.line_no}",
                    )
                )
            displayed_arrows: list[str] = []
            for am in ARROW_TAIL_RE.finditer(row.tail):
                displayed_arrows.extend(FID_TOKEN_RE.findall(am.group(1)))
            expected_arrows = list(dict.fromkeys(doc.superseded_by))
            displayed_set = set(displayed_arrows)
            expected_set = set(expected_arrows)
            if expected_set != displayed_set:
                missing_in_tail = [s for s in expected_arrows if s not in displayed_set]
                stale_in_tail = [s for s in displayed_arrows if s not in expected_set]
                parts = []
                if missing_in_tail:
                    parts.append(f"missing `→ {', '.join(missing_in_tail)}`")
                if stale_in_tail:
                    parts.append(f"stale `→ {', '.join(stale_in_tail)}`")
                findings.append(
                    Finding(
                        check="derived-glyph-parity",
                        severity="warning",
                        target=fid,
                        detail=(
                            f"Trunk replacement arrow disagrees with `Superseded by` "
                            f"({'; '.join(parts)})."
                        ),
                        evidence=f"FEATURES.md:{row.line_no}",
                    )
                )

        # Minimal contract checks honoring per-feature Not applicable / inline N/A AND repo unused_fields
        opted_out = doc.not_applicable | doc.section_na

        def field_exempt(key: str) -> bool:
            return key in opted_out or key in unused_fields

        def has_section_content(key: str) -> bool:
            body = doc.sections.get(key, "")
            return bool(body) and key not in doc.section_na

        for req_key in required_fields:
            if req_key == "why":
                if doc.availability == "withdrawn":
                    continue
                if not field_exempt("why") and not has_section_content("why"):
                    findings.append(
                        Finding(
                            check="minimum-contract",
                            severity="error",
                            target=fid,
                            detail=(
                                "Missing `### Why` section. Add rationale or mark "
                                "`Not applicable: why` if intentionally omitted."
                            ),
                            evidence=doc.rel_path,
                        )
                    )
            elif req_key == "contract":
                if doc.availability not in ("preview", "available"):
                    continue
                has_stories = bool(doc.active_stories) or doc.active_plain_story_count > 0
                has_guarantees = has_section_content("behavioral-guarantees")
                exempt = (
                    field_exempt("contract")
                    or (field_exempt("user-stories") and field_exempt("behavioral-guarantees"))
                )
                if not exempt and not (has_stories or has_guarantees):
                    findings.append(
                        Finding(
                            check="minimum-contract",
                            severity="error",
                            target=fid,
                            detail=(
                                f"Live/preview feature ({doc.availability}) needs at least one of "
                                "`### User Stories` or `### Behavioral Guarantees` (or explicit `Not applicable`)."
                            ),
                            evidence=doc.rel_path,
                        )
                    )
            else:
                # Custom repo-configured required field (section-backed or metadata-backed)
                if doc.availability in ("proposed", "withdrawn", "removed") and req_key in (
                    "user-stories",
                    "behavioral-guarantees",
                ):
                    continue
                if req_key == "sunset-alternative" and not (
                    doc.support == "deprecated" or doc.availability == "removed"
                ):
                    continue
                if not field_exempt(req_key):
                    if req_key == "user-stories":
                        present = bool(doc.active_stories) or doc.active_plain_story_count > 0
                    elif req_key == "sunset-alternative":
                        present = bool(SUNSET_ALT_RE.search(doc.sections.get("sunset", "")))
                    elif req_key == "references":
                        present = any(bool(doc.meta.get(lbl)) for lbl in REF_META_LABELS)
                    else:
                        present = has_section_content(req_key)
                    if not present:
                        findings.append(
                            Finding(
                                check="minimum-contract",
                                severity="error",
                                target=fid,
                                detail=(
                                    f"Repo config requires `{req_key}`, which is missing. "
                                    f"Add it or mark `Not applicable: {req_key}`."
                                ),
                                evidence=doc.rel_path,
                            )
                        )

        # Sunset / deprecation metadata checks
        if doc.support == "deprecated" or doc.availability == "removed":
            sunset_body = doc.sections.get("sunset", "")
            has_why = bool(re.search(r"(?im)\*\*why\b|\breason\b", sunset_body)) or bool(sunset_body)
            if not has_why and not field_exempt("why"):
                findings.append(
                    Finding(
                        check="sunset-metadata",
                        severity="error",
                        target=fid,
                        detail=(
                            f"Feature is {doc.availability}/{doc.support} but lacks a `### Sunset / Deprecation` "
                            "section recording why it was deprecated or removed."
                        ),
                        evidence=doc.rel_path,
                    )
                )

        # Successor / predecessor / dependency resolution
        for succ in doc.superseded_by:
            if succ == fid:
                findings.append(
                    Finding(
                        check="sunset-metadata",
                        severity="error",
                        target=fid,
                        detail=f"Self-referential `Superseded by: {succ}`.",
                        evidence=doc.rel_path,
                    )
                )
            elif succ not in docs:
                findings.append(
                    Finding(
                        check="refs-resolve",
                        severity="error",
                        target=fid,
                        detail=f"`Superseded by` references unknown feature `{succ}`.",
                        evidence=doc.rel_path,
                    )
                )
            elif docs[succ].availability in ("removed", "withdrawn"):
                findings.append(
                    Finding(
                        check="sunset-metadata",
                        severity="warning",
                        target=fid,
                        detail=f"`Superseded by` points to `{succ}`, which is `{docs[succ].availability}`.",
                        evidence=doc.rel_path,
                    )
                )

        for pred in doc.supersedes:
            if pred == fid:
                findings.append(
                    Finding(
                        check="refs-resolve",
                        severity="error",
                        target=fid,
                        detail=f"Self-referential `Supersedes: {pred}`.",
                        evidence=doc.rel_path,
                    )
                )
            elif pred not in docs:
                findings.append(
                    Finding(
                        check="refs-resolve",
                        severity="error",
                        target=fid,
                        detail=f"`Supersedes` references unknown feature `{pred}`.",
                        evidence=doc.rel_path,
                    )
                )

        for dep in doc.depends_on:
            if "-US" in dep:
                if dep not in all_active_stories and dep not in all_retired_stories:
                    findings.append(
                        Finding(
                            check="refs-resolve",
                            severity="error",
                            target=fid,
                            detail=f"`Depends on` references unknown story `{dep}`.",
                            evidence=doc.rel_path,
                        )
                    )
                elif dep in all_retired_stories and doc.availability in ("preview", "available"):
                    findings.append(
                        Finding(
                            check="refs-resolve",
                            severity="warning",
                            target=fid,
                            detail=f"Active/preview feature depends on retired story `{dep}`.",
                            evidence=doc.rel_path,
                        )
                    )
            else:
                if dep not in docs:
                    findings.append(
                        Finding(
                            check="refs-resolve",
                            severity="error",
                            target=fid,
                            detail=f"`Depends on` references unknown feature `{dep}`.",
                            evidence=doc.rel_path,
                        )
                    )
                elif docs[dep].availability in ("removed", "withdrawn") and doc.availability in (
                    "preview",
                    "available",
                ):
                    findings.append(
                        Finding(
                            check="refs-resolve",
                            severity="warning",
                            target=fid,
                            detail=f"Active/preview feature depends on `{dep}`, which is `{docs[dep].availability}`.",
                            evidence=doc.rel_path,
                        )
                    )

        # Optional local Spec / Docs path resolution
        for label in ("spec", "docs", "prior art"):
            for val in doc.meta.get(label, []):
                for target in MD_LINK_RE.findall(val):
                    if re.match(r"^[a-zA-Z]+:", target) or target.startswith("~"):
                        continue
                    resolved = (doc.path.parent / target).resolve()
                    if not resolved.exists():
                        findings.append(
                            Finding(
                                check="refs-resolve",
                                severity="error",
                                target=fid,
                                detail=f"`{label.title()}` link `{target}` does not resolve to an existing file.",
                                evidence=doc.rel_path,
                            )
                        )

    # Cycle detection across Superseded by graph
    visited_state: dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done

    def dfs_cycle(node: str, trail: list[str]) -> None:
        visited_state[node] = 1
        for nxt in docs.get(node, FeatureDoc(node, repo, "", None, None)).superseded_by:
            if nxt not in docs or nxt == node:
                continue
            if visited_state.get(nxt, 0) == 1:
                cycle = " -> ".join(trail[trail.index(nxt) :] + [nxt])
                if not only_feature or only_feature in trail:
                    findings.append(
                        Finding(
                            check="sunset-metadata",
                            severity="error",
                            target=node,
                            detail=f"Circular `Superseded by` chain detected: {cycle}.",
                        )
                    )
            elif visited_state.get(nxt, 0) == 0:
                dfs_cycle(nxt, trail + [nxt])
        visited_state[node] = 2

    for fid in sorted(docs):
        if visited_state.get(fid, 0) == 0:
            dfs_cycle(fid, [fid])

    # Optional branch collision check
    if check_branch:
        check_branch_collisions(repo, check_branch, trunk_rows, docs, findings)

    # Opportunistic, schema-gated cross-harness project check
    projects_compatible, project_entries = detect_canonical_projects(repo)
    if projects_compatible:
        for pid, (pglyph, ppath) in sorted(project_entries.items()):
            if not is_within_repo(repo, ppath):
                findings.append(
                    Finding(
                        check="cross-harness",
                        severity="error",
                        target=pid,
                        detail=f"Project {pid} target resolves outside the repository root.",
                    )
                )
                continue
            if not ppath.is_file():
                continue
            ptext = ppath.read_text(encoding="utf-8")
            for _, line in iter_uncommented_nonfenced_lines(list(enumerate(ptext.splitlines(), start=1))):
                mb = META_BULLET_RE.match(line)
                if not mb or mb.group("label").strip().lower() != "features":
                    continue
                for ref_m in PROJECT_FEATURE_REF_RE.finditer(mb.group("value")):
                    verb = re.sub(r"\s+", " ", ref_m.group("verb").strip().lower())
                    target = ref_m.group("target")
                    base_fid = target.split("-")[0]
                    if only_feature and base_fid != only_feature:
                        continue
                    if "-US" in target:
                        if target not in all_active_stories and target not in all_retired_stories:
                            findings.append(
                                Finding(
                                    check="cross-harness",
                                    severity="error",
                                    target=pid,
                                    detail=f"Project {pid} references unknown story `{target}`.",
                                    evidence=ppath.relative_to(repo).as_posix(),
                                )
                            )
                            continue
                        if target in all_retired_stories and pglyph in (" ", "~"):
                            findings.append(
                                Finding(
                                    check="cross-harness",
                                    severity="warning",
                                    target=pid,
                                    detail=(
                                        f"Active/planned project {pid} ({verb}) references retired story `{target}`."
                                    ),
                                    evidence=ppath.relative_to(repo).as_posix(),
                                )
                            )
                    else:
                        if base_fid not in docs:
                            findings.append(
                                Finding(
                                    check="cross-harness",
                                    severity="error",
                                    target=pid,
                                    detail=f"Project {pid} references unknown feature `{base_fid}`.",
                                    evidence=ppath.relative_to(repo).as_posix(),
                                )
                            )
                            continue

                    fdoc = docs.get(base_fid)
                    if not fdoc:
                        continue
                    if pglyph in (" ", "~") and (
                        fdoc.support == "deprecated" or fdoc.availability in ("removed", "withdrawn")
                    ):
                        if verb != "sunsets":
                            findings.append(
                                Finding(
                                    check="cross-harness",
                                    severity="warning",
                                    target=pid,
                                    detail=(
                                        f"Active/planned project {pid} (`{verb} {target}`) targets "
                                        f"{base_fid} ({fdoc.availability}/{fdoc.support})."
                                    ),
                                    evidence=ppath.relative_to(repo).as_posix(),
                                )
                            )
                    elif pglyph == "x" and verb in ("introduces", "modifies", "deprecates", "sunsets"):
                        history_text = fdoc.sections.get("history", "")
                        if pid not in history_text and pid not in fdoc.text:
                            findings.append(
                                Finding(
                                    check="cross-harness-advisory",
                                    severity="info",
                                    target=base_fid,
                                    detail=(
                                        f"Completed project {pid} declared `{verb} {target}` and is not "
                                        f"mentioned in {base_fid}. Review whether the user promise changed "
                                        "(no update needed if users experienced no change)."
                                    ),
                                    evidence=ppath.relative_to(repo).as_posix(),
                                )
                            )

    scoped_count = (1 if only_feature in docs else 0) if only_feature else len(docs)
    errors = sum(1 for f in findings if f.severity == "error")
    warnings = sum(1 for f in findings if f.severity == "warning")
    advisories = sum(1 for f in findings if f.severity == "info")
    return {
        "recognized": has_marker,
        "schema": 1 if has_marker else None,
        "project_harness_compatible": projects_compatible,
        "repo": str(repo),
        "feature_count": scoped_count,
        "errors": errors,
        "warnings": warnings,
        "advisories": advisories,
        "findings": [asdict(f) for f in findings],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a feature-harness FEATURES.md catalog.")
    parser.add_argument("--repo", default=".", help="Path to repository root (default: cwd)")
    parser.add_argument("--feature", help="Restrict validation to one feature ID (e.g. F03)")
    parser.add_argument(
        "--check-branch",
        nargs="?",
        const="origin/main",
        help="Check provisional IDs against a base git ref (default: origin/main)",
    )
    parser.add_argument(
        "--detect-only",
        action="store_true",
        help="Only check whether the repo has a recognized feature-harness schema marker",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    parser.add_argument(
        "--strict-warnings",
        action="store_true",
        help="Exit non-zero on warnings as well as errors",
    )
    args = parser.parse_args(argv)

    result = validate_repo(
        Path(args.repo).resolve(),
        only_feature=args.feature,
        check_branch=args.check_branch,
        detect_only=args.detect_only,
    )

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        status = "CLEAN" if result["errors"] == 0 and result["warnings"] == 0 else "FINDINGS"
        print(
            f"{status}: {result['feature_count']} features checked — "
            f"{result['errors']} errors, {result['warnings']} warnings, {result['advisories']} advisories"
        )
        for item in result["findings"]:
            ev = f" ({item['evidence']})" if item["evidence"] else ""
            print(f"  [{item['severity'].upper()}] {item['check']} {item['target']}: {item['detail']}{ev}")

    if result["errors"] > 0:
        return 1
    if args.strict_warnings and result["warnings"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
