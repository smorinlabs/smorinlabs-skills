#!/usr/bin/env python3
"""Plan or apply Muse CI files to a local Git worktree; never changes GitHub."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

SKILL = Path(__file__).resolve().parents[1]
TEMPLATES = SKILL / "templates"
LEGACY = SKILL / "references/legacy/snapshots.json"
MANAGED = SKILL / "references/managed/snapshots.json"
TRIAGE_LEGACY = SKILL / "references/legacy/audit-triage.json"
TRIAGE_MANAGED = SKILL / "references/managed/audit-triage.json"
TRIAGE_POLICY = ".github/muse-audit-triage/policy.json"
TRIAGE_OLD_POLICY = ".opencode/audit-triage/policy.json"
TRIAGE_FILES = {
    ".github/workflows/audit-triage.yml": ".github/workflows/audit-triage.yml",
    ".github/scripts/muse_audit_triage.py": ".github/scripts/muse_audit_triage.py",
    ".github/muse-audit-triage/runtime.py": ".github/scripts/muse_ci.py",
    TRIAGE_POLICY: TRIAGE_POLICY,
    ".github/muse-audit-triage/triage-settings.json": ".github/muse-audit-triage/triage-settings.json",
    ".github/muse-audit-triage/NOTICE": ".github/muse-audit-triage/NOTICE",
}
TRIAGE_SWITCHES = ("MUSE_CI_ENABLED", "MUSE_AUDIT_TRIAGE_ENABLED")
TRIAGE_MARKER = "<!-- muse-github-setup:audit-triage:start -->"
TRIAGE_END = "<!-- muse-github-setup:audit-triage:end -->"
TRIAGE_OWNERS = "# Muse audit-triage configuration (muse-github-setup)."
MARKER = "<!-- muse-github-setup:security:start -->"
END_MARKER = "<!-- muse-github-setup:security:end -->"
OWNERS_MARKER = "# Muse CI security-sensitive configuration (muse-github-setup)."
OWNERS_FILES = (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS")
OWNED_PATHS = ("/.github/workflows/muse-*.yml", "/.github/scripts/muse_ci.py",
               "/.github/muse-ci/", "/AGENTS.md")
OLD_OWNED_PATHS = ("/.github/workflows/opencode-*.yml", "/.github/scripts/muse_ci.py",
                   "/.opencode/muse-ci/", "/opencode.json", "/AGENTS.md")
TEMPLATE_FILES = (
    ".github/scripts/muse_ci.py", ".github/workflows/muse-pr-review.yml",
    ".github/workflows/muse-followup.yml", ".github/workflows/muse-fix-pr.yml",
    ".github/muse-ci/policy.json", ".github/muse-ci/review-settings.json",
    ".github/muse-ci/fix-settings.json", ".github/muse-ci/NOTICE",
)
OPTIONAL = {".github/workflows/muse-fix-pr.yml", ".github/muse-ci/fix-settings.json"}
OLD_POLICY = ".opencode/muse-ci/policy.json"
NEW_POLICY = ".github/muse-ci/policy.json"
DEFAULT_MODEL = "muse-ember-1.1"
LEGACY_MODEL = "muse-spark-1.3-contributor"
MODELS = {
    "muse-ember-1.1": "Muse Ember 1.1",
    "muse-spark-1.3": "Muse Spark 1.3 Standard",
    "muse-wonder-1.0": "Muse Wonder 1.0",
}
RETIRED_MODELS = {
    "muse-spark-1.3-contributor": "Muse Spark 1.3 Contributor",
}
ALL_MODELS = {**MODELS, **RETIRED_MODELS}


class Conflict(ValueError):
    pass


def destination(root: Path, name: str) -> Path:
    result = root / name
    current = result
    while current != root:
        if current.is_symlink():
            raise Conflict(f"Refusing a symlink at {current.relative_to(root)}")
        current = current.parent
    return result


def with_model(body: str, model: str) -> str:
    target_name = ALL_MODELS[model]
    if LEGACY_MODEL in body or RETIRED_MODELS[LEGACY_MODEL] in body:
        return body.replace(RETIRED_MODELS[LEGACY_MODEL], target_name).replace(LEGACY_MODEL, model)
    return body.replace(MODELS[DEFAULT_MODEL], target_name).replace(DEFAULT_MODEL, model)


def active_model(model: str | None) -> str | None:
    return model if model in MODELS else None


def render(body: str, organization: str, model: str) -> str:
    return with_model(body.replace("__MUSE_ORG__", organization), model)


def policy_model(root: Path, name: str) -> str | None:
    path = destination(root, name)
    if not path.exists():
        return None
    try:
        model = json.loads(path.read_text())["model"]
        model = model.removeprefix("model_api/")
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise Conflict(f"Cannot determine model from {name}; reconcile its policy") from error
    if model not in ALL_MODELS:
        raise Conflict(f"Unknown model in {name}; reconcile its policy")
    return model


def owners_change(root: Path, codeowner: str, migrate: bool = False) -> dict[str, str]:
    login = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?"
    if not re.fullmatch(rf"@{login}(?:/[A-Za-z0-9][A-Za-z0-9_.-]*)?", codeowner):
        raise Conflict("codeowner must be the owner's @login or @organization/team")
    existing = [name for name in OWNERS_FILES if destination(root, name).exists()]
    if len(existing) > 1:
        raise Conflict(f"Several CODEOWNERS files exist ({', '.join(existing)}); GitHub reads only the first")
    name = existing[0] if existing else OWNERS_FILES[0]
    current = destination(root, name).read_text() if existing else ""
    def block(paths: tuple[str, ...]) -> str:
        return "\n".join([OWNERS_MARKER, "# CODEOWNERS is not enforcement on its own; branch rules must require review.",
                           *(f"{path} {codeowner}" for path in paths)]) + "\n"
    new = block((*OWNED_PATHS, "/" + name))
    def replace_block(existing: str) -> dict[str, str]:
        before, after = current.split(existing, 1)
        if any(line.strip() and not line.lstrip().startswith("#") for line in after.splitlines()):
            # CODEOWNERS uses the last matching rule. Keep unrelated rows in
            # order, then make the explicitly requested managed ownership win.
            remaining = before + after
            separator = ""
            if remaining and not remaining.endswith("\n\n"):
                separator = "\n" if remaining.endswith("\n") else "\n\n"
            return {name: remaining + separator + new}
        return {} if existing == new else {name: before + new + after}
    if OWNERS_MARKER in current:
        if current.count(OWNERS_MARKER) != 1:
            raise Conflict(f"Existing Muse block in {name} differs; reconcile its owners explicitly")
        if new in current:
            return replace_block(new)
        if migrate:
            # Early installer versions did not include the CODEOWNERS file itself.
            for paths in ((*OLD_OWNED_PATHS, "/" + name), OLD_OWNED_PATHS):
                old = block(paths)
                if old in current:
                    return replace_block(old)
        raise Conflict(f"Existing Muse block in {name} differs; reconcile its owners explicitly")
    return {name: current.rstrip() + ("\n\n" if current else "") + new}


def plan(root: Path, organization: str, with_fixes: bool = False, model: str | None = None,
         codeowner: str | None = None, migrate_opencode: bool = False) -> dict[str, str | None]:
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?", organization):
        raise Conflict("organization must be the actual GitHub organization login")
    if model is not None and model not in MODELS:
        raise Conflict(f"model must be one of: {', '.join(MODELS)}")
    snapshots = json.loads(LEGACY.read_text())
    previous = json.loads(MANAGED.read_text())
    old_names = [name for name in snapshots if name != "AGENTS.muse.md"]
    # The helper has the same destination in both generations; it alone is not proof of a legacy install.
    legacy_present = any(destination(root, n).exists() for n in old_names if n != ".github/scripts/muse_ci.py")
    if legacy_present and not migrate_opencode:
        raise Conflict("Legacy OpenCode Muse files exist; use --migrate-opencode after reviewing the cutover")
    legacy_model = policy_model(root, OLD_POLICY) if legacy_present else None
    installed_model = policy_model(root, NEW_POLICY)
    if legacy_present and legacy_model is None:
        raise Conflict("Legacy policy is missing; cannot preserve its model")
    if model is None and legacy_model and installed_model and legacy_model != installed_model:
        raise Conflict("Legacy and new policy models conflict; select --model explicitly after review")
    selected = model or active_model(legacy_model) or active_model(installed_model) or DEFAULT_MODEL
    # Preserve the optional fix workflow across migration and repeated installs.
    with_fixes = (with_fixes or destination(root, ".github/workflows/opencode-fix-pr.yml").exists()
                  or destination(root, ".github/workflows/muse-fix-pr.yml").exists())
    changes: dict[str, str | None] = {}
    recognized: set[str] = set()
    if legacy_present:
        for name in old_names:
            target = destination(root, name)
            if not target.exists():
                continue
            current = target.read_bytes().decode("utf-8")
            # Legacy files are validated against their original model, not the selected replacement.
            if not any(current == render(body, organization, legacy_model) for body in snapshots[name]):
                raise Conflict(f"Existing legacy {name} differs; preserve it and prepare a reviewed reconciliation")
            recognized.add(name)
            if name != ".github/scripts/muse_ci.py":
                changes[name] = None
    for name in TEMPLATE_FILES:
        if not with_fixes and name in OPTIONAL:
            continue
        template = (TEMPLATES / name).read_bytes().decode("utf-8")
        body = render(template, organization, selected)
        target = destination(root, name)
        current = target.read_bytes().decode("utf-8") if target.exists() else None
        if current is not None and current != body and name not in recognized:
            known = (
                not legacy_present
                and installed_model is not None
                and (
                    current == render(template, organization, installed_model)
                    or any(
                        current == render(old, organization, installed_model)
                        for old in previous.get(name, [])
                    )
                )
            )
            if not known:
                raise Conflict(f"Existing {name} differs; preserve it and prepare a reviewed update")
        if current != body:
            changes[name] = body
    instructions = destination(root, "AGENTS.md")
    current = instructions.read_bytes().decode("utf-8") if instructions.exists() else ""
    security = (TEMPLATES / "AGENTS.muse.md").read_bytes().decode("utf-8")
    marker_counts = current.count(MARKER), current.count(END_MARKER)
    if marker_counts != (0, 0):
        if marker_counts != (1, 1) or current.index(END_MARKER) < current.index(MARKER):
            raise Conflict("Existing Muse AGENTS.md section differs; preserve its project-specific edits")
        start = current.index(MARKER)
        end = current.index(END_MARKER, start) + len(END_MARKER)
        existing_block = current[start:end]
        if existing_block != security.strip():
            known_legacy = migrate_opencode and any(existing_block == old.strip() for old in snapshots["AGENTS.muse.md"])
            known_managed = installed_model is not None and any(
                existing_block == render(old, organization, installed_model).strip()
                for old in previous.get("AGENTS.muse.md", [])
            )
            if not (known_legacy or known_managed):
                raise Conflict("Existing Muse AGENTS.md section differs; preserve its project-specific edits")
            changes["AGENTS.md"] = current[:start] + security.strip() + current[end:]
    else:
        separator = ("\n" if current.endswith("\n") else "\n\n") if current else ""
        changes["AGENTS.md"] = current + separator + security
    if codeowner is not None:
        changes.update(owners_change(root, codeowner, migrate_opencode))
    return changes


def apply(root: Path, changes: dict[str, str | None]) -> None:
    # Validate all destination paths before making any changes.
    for name in changes:
        destination(root, name)
    for name, content in changes.items():
        target = destination(root, name)
        if content is None:
            target.unlink()
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(prefix=".muse-install-", dir=target.parent)
        try:
            with os.fdopen(descriptor, "wb") as file:
                file.write(content.encode("utf-8"))
            if target.exists():
                os.chmod(temporary, target.stat().st_mode & 0o777)
            else:
                os.chmod(temporary, 0o644)
            os.replace(temporary, target)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)


def triage_render(body: str, organization: str, model: str, activation: str) -> str:
    return render(body, organization, model).replace("__MUSE_TRIAGE_ENABLED__", activation)


def triage_render_target(name: str, body: str, organization: str, model: str, activation: str) -> str:
    if name == ".github/scripts/muse_audit_triage.py":
        return body.replace("__MUSE_ORG__", organization).replace("__MUSE_TRIAGE_ENABLED__", activation)
    return triage_render(body, organization, model, activation)


def triage_snapshot_matches(current: str, variants: list, organization: str,
                            model: str, activation: str) -> bool:
    # Private installation variants are identified without publishing their contents.
    canonical = current.replace(organization, "__MUSE_ORG__").replace(activation, "__MUSE_TRIAGE_ENABLED__")
    canonical = canonical.replace(ALL_MODELS[model], RETIRED_MODELS[LEGACY_MODEL]).replace(model, LEGACY_MODEL)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return any(
        current == triage_render(variant, organization, model, activation)
        if isinstance(variant, str) else
        isinstance(variant, dict) and variant == {"sha256": digest}
        for variant in variants
    )


def triage_plan(root: Path, organization: str, model: str | None = None,
                codeowner: str | None = None, migrate_opencode: bool = False) -> dict[str, str | None]:
    """Migrate an explicitly requested audit job without installing PR reviews."""
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?", organization):
        raise Conflict("organization must be the actual GitHub organization login")
    if model is not None and model not in MODELS:
        raise Conflict("Unsupported audit-triage model")
    old = destination(root, TRIAGE_OLD_POLICY)
    new = destination(root, TRIAGE_POLICY)
    if not old.exists() and not new.exists():
        raise Conflict("Audit triage requires an existing reviewed installation; fresh automatic repair is not enabled")
    if old.exists() and new.exists():
        raise Conflict("Both old and new audit-triage policies exist; reconcile before migrating")
    if old.exists() and not migrate_opencode:
        raise Conflict("Legacy audit triage exists; use --migrate-opencode after reviewing the cutover")
    installed_name = TRIAGE_OLD_POLICY if old.exists() else TRIAGE_POLICY
    existing_model = policy_model(root, installed_name)
    selected = model or active_model(existing_model) or DEFAULT_MODEL
    if selected not in MODELS:
        raise Conflict("Unsupported audit-triage model")
    policy = json.loads(destination(root, installed_name).read_bytes().decode("utf-8"))
    if policy.get("organization") != organization:
        raise Conflict("Audit-triage policy organization differs from the requested owner")
    workflow = destination(root, ".github/workflows/audit-triage.yml")
    if not workflow.is_file():
        raise Conflict("Audit-triage workflow is missing")
    switches = re.findall(r"vars\.(MUSE_(?:AUDIT_TRIAGE_|CI_)ENABLED)\s*==\s*'true'", workflow.read_bytes().decode("utf-8"))
    if len(switches) != 1 or switches[0] not in TRIAGE_SWITCHES:
        raise Conflict("Audit-triage activation variable is unknown or ambiguous")
    activation = switches[0]
    if not old.exists() and policy.get("activation_variable") != activation:
        raise Conflict("Audit-triage activation variable conflicts with its policy")
    changes: dict[str, str | None] = {}
    recognized: set[str] = set()
    snapshots = json.loads(TRIAGE_LEGACY.read_bytes().decode("utf-8"))
    previous_triage = json.loads(TRIAGE_MANAGED.read_bytes().decode("utf-8"))
    if old.exists():
        for name, variants in snapshots.items():
            path = destination(root, name)
            if not path.is_file() or not triage_snapshot_matches(
                path.read_bytes().decode("utf-8"), variants, organization, existing_model, activation
            ):
                raise Conflict(f"Existing legacy {name} differs; preserve it and prepare a reviewed reconciliation")
            recognized.add(name)
            if name not in TRIAGE_FILES:
                changes[name] = None
    else:
        # An incomplete cutover must not silently leave a second agent/configuration.
        for name in snapshots:
            if name not in TRIAGE_FILES and destination(root, name).exists():
                raise Conflict(f"Obsolete audit-triage file remains: {name}; reconcile before updating")
    for name, source in TRIAGE_FILES.items():
        template = (TEMPLATES / source).read_bytes().decode("utf-8")
        body = triage_render_target(name, template, organization, selected, activation)
        path = destination(root, name)
        current = path.read_bytes().decode("utf-8") if path.exists() else None
        if current is not None and current != body and name not in recognized:
            known = (
                not old.exists()
                and existing_model is not None
                and (
                    current == triage_render_target(name, template, organization, existing_model, activation)
                    or any(
                        current == triage_render(prev, organization, existing_model, activation)
                        for prev in previous_triage.get(name, [])
                    )
                )
            )
            if not known:
                raise Conflict(f"Existing {name} differs; preserve it and prepare a reviewed update")
        if current != body:
            changes[name] = body
    instructions = destination(root, "AGENTS.md")
    current = instructions.read_bytes().decode("utf-8") if instructions.exists() else ""
    security = (TEMPLATES / "AGENTS.audit-triage.md").read_bytes().decode("utf-8")
    counts = current.count(TRIAGE_MARKER), current.count(TRIAGE_END)
    if counts == (0, 0):
        separator = ("\n" if current.endswith("\n") else "\n\n") if current else ""
        changes["AGENTS.md"] = current + separator + security
    elif counts != (1, 1) or security.strip() not in current:
        raise Conflict("Existing audit-triage AGENTS.md section differs; reconcile it explicitly")
    if codeowner is not None:
        # Reuse existing owner validation without changing the review ownership block.
        login = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?"
        if not re.fullmatch(rf"@{login}(?:/[A-Za-z0-9][A-Za-z0-9_.-]*)?", codeowner):
            raise Conflict("codeowner must be the owner's @login or @organization/team")
        found = [name for name in OWNERS_FILES if destination(root, name).exists()]
        if len(found) > 1:
            raise Conflict("Several CODEOWNERS files exist; reconcile their precedence")
        name = found[0] if found else OWNERS_FILES[0]
        current = destination(root, name).read_bytes().decode("utf-8") if found else ""
        block = "\n".join([TRIAGE_OWNERS,
            *(f"/{p} {codeowner}" for p in (".github/workflows/audit-triage.yml",
              ".github/scripts/muse_audit_triage.py", ".github/muse-audit-triage/", "AGENTS.md", name))]) + "\n"
        if TRIAGE_OWNERS in current:
            if current.count(TRIAGE_OWNERS) != 1 or block not in current:
                raise Conflict("Existing audit-triage CODEOWNERS block differs; reconcile owners explicitly")
            # Last matching CODEOWNERS rule wins; append this authorized block last.
            remaining = current.replace(block, "", 1)
        else:
            remaining = current
        separator = "" if not remaining or remaining.endswith("\n\n") else ("\n" if remaining.endswith("\n") else "\n\n")
        updated = remaining + separator + block
        if updated != current:
            changes[name] = updated
    return changes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worktree", type=Path)
    parser.add_argument("--organization", required=True)
    parser.add_argument("--with-fixes", action="store_true", help="Include the manual new-PR workflow")
    parser.add_argument("--model", choices=MODELS, help="Muse model; omitted preserves an existing policy model")
    parser.add_argument("--migrate-opencode", action="store_true", help="Plan removal of recognized legacy Muse files")
    parser.add_argument("--audit-triage", action="store_true", help="Migrate only an existing audit-triage job; does not install reviews")
    owners = parser.add_mutually_exclusive_group(required=True)
    owners.add_argument("--codeowner", help="Owner's @login or @organization/team for the Muse CODEOWNERS block")
    owners.add_argument("--no-codeowner", action="store_true", help="Leave CODEOWNERS unchanged")
    parser.add_argument("--apply", action="store_true", help="Write the listed files; default only prints a plan")
    args = parser.parse_args()
    root = args.worktree.resolve()
    try:
        probe = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        if probe.returncode or Path(probe.stdout.strip()).resolve() != root:
            raise Conflict("worktree must name the Git repository root")
        if args.audit_triage:
            if args.with_fixes:
                raise Conflict("--audit-triage is separate from --with-fixes review installation")
            existing = policy_model(root, TRIAGE_OLD_POLICY) or policy_model(root, TRIAGE_POLICY)
            selected = args.model or active_model(existing) or DEFAULT_MODEL
            changes = triage_plan(root, args.organization, args.model, args.codeowner, args.migrate_opencode)
        else:
            existing = active_model(policy_model(root, OLD_POLICY)) or active_model(policy_model(root, NEW_POLICY))
            selected = args.model or existing or DEFAULT_MODEL
            changes = plan(root, args.organization, args.with_fixes, args.model, args.codeowner, args.migrate_opencode)
        for name, content in changes.items():
            print(("delete " if content is None else "update " if (root / name).exists() else "create ") + name)
        print(f"model: {selected}")
        if args.apply:
            apply(root, changes)
        print(f"{'Applied' if args.apply else 'Planned'} {len(changes)} file changes. No GitHub settings or workflow runs were changed.")
    except (OSError, ValueError) as error:
        print(f"Muse setup stopped: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
