"""Executable tests for feature-harness validator, schema opt-outs, and project/session-map integration."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VALIDATOR = ROOT / "plugins" / "feature-harness" / "skills" / "feature-audit" / "scripts" / "validate_features.py"
TEMPLATES = ROOT / "plugins" / "feature-harness" / "templates"
SESSION_MAP_SCRIPTS = ROOT / "plugins" / "session" / "skills" / "session-map" / "scripts"


def _load_validator():
    spec = importlib.util.spec_from_file_location("validate_features", VALIDATOR)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["validate_features"] = mod
    spec.loader.exec_module(mod)
    return mod


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _base_trunk(catalog_rows: str = "", proposal_rows: str = "") -> str:
    return (
        "<!-- feature-harness:schema=1 -->\n"
        "# Features\n\n"
        "## Product Catalog\n"
        f"{catalog_rows}\n\n"
        "## Proposals\n"
        f"{proposal_rows}\n"
    )


def test_minimal_active_feature_without_optional_sections_passes(tmp_path: Path) -> None:
    mod = _load_validator()
    _write(
        tmp_path / "FEATURES.md",
        _base_trunk("- [+] **F01** — [Dark Mode](features/F01-dark-mode.md)"),
    )
    _write(
        tmp_path / "features" / "F01-dark-mode.md",
        (
            "# F01 — Dark Mode\n\n"
            "- **Trunk:** [FEATURES.md](../FEATURES.md)\n"
            "- **Availability:** available (documented as of 2026-12-15)\n\n"
            "### Why\n\n"
            "Users working in low-light environments need reduced screen glare.\n\n"
            "### User Stories\n\n"
            "- [F01-US01] As a user, I can toggle dark mode so that the interface is comfortable at night.\n"
        ),
    )

    res = mod.validate_repo(tmp_path)
    assert res["recognized"] is True
    assert res["project_harness_compatible"] is False
    assert res["errors"] == 0
    assert res["warnings"] == 0
    assert res["findings"] == []


def test_per_feature_not_applicable_and_inline_na_override_strict_repo_config(tmp_path: Path) -> None:
    mod = _load_validator()
    _write(
        tmp_path / ".feature-harness" / "feature-harness.config.json",
        json.dumps(
            {
                "schema": 1,
                "unused_fields": ["what"],
                "required_fields": ["why", "user-stories", "behavioral-guarantees", "non-goals"],
            }
        ),
    )
    _write(
        tmp_path / "FEATURES.md",
        _base_trunk(
            "- [+] **F01** — [Simple Toggle](features/F01-simple-toggle.md)\n"
            "- [+] **F02** — [Uptime SLA](features/F02-uptime-sla.md)"
        ),
    )
    _write(
        tmp_path / "features" / "F01-simple-toggle.md",
        (
            "# F01 — Simple Toggle\n\n"
            "- **Trunk:** [FEATURES.md](../FEATURES.md)\n"
            "- **Availability:** available\n"
            "- **Not applicable:** behavioral-guarantees (self-evident from story)\n\n"
            "### Why\n\n"
            "Users want to mute notifications during focus time.\n\n"
            "### User Stories\n\n"
            "- [F01-US01] As a user, I can mute notifications so that I stay focused.\n\n"
            "### Non-goals & Boundaries\n\n"
            "N/A — single boolean preference with no edge boundaries.\n"
        ),
    )
    _write(
        tmp_path / "features" / "F02-uptime-sla.md",
        (
            "# F02 — Uptime SLA\n\n"
            "- **Trunk:** [FEATURES.md](../FEATURES.md)\n"
            "- **Availability:** available\n"
            "- **Not applicable:** user-stories (operator guarantee), non-goals\n\n"
            "### Why\n\n"
            "Enterprise operators depend on predictable service availability.\n\n"
            "### Behavioral Guarantees\n\n"
            "- API endpoints maintain 99.9% monthly availability.\n"
        ),
    )

    res = mod.validate_repo(tmp_path)
    assert res["errors"] == 0, res["findings"]
    assert res["warnings"] == 0, res["findings"]


def test_orthogonal_lifecycle_states_splits_merges_and_cycle_detection(tmp_path: Path) -> None:
    mod = _load_validator()
    _write(
        tmp_path / "FEATURES.md",
        _base_trunk(
            catalog_rows=(
                "- [+] **F01** — [Profiles](features/F01-profiles.md)\n"
                "- [~] **F02** — [Live Sync](features/F02-live-sync.md)\n"
                "- [!] **F03** — [Legacy INI](features/F03-legacy-ini.md) *(→ F01, F02)*\n"
                "- [-] **F04** — [FTP Upload](features/F04-ftp-upload.md)"
            ),
            proposal_rows=(
                "- [?] **F05** — [Offline Mode](features/F05-offline-mode.md)\n"
                "- [/] **F06** — [XML Export](features/F06-xml-export.md)"
            ),
        ),
    )
    _write(
        tmp_path / "features" / "F01-profiles.md",
        (
            "# F01 — Profiles\n\n"
            "- **Trunk:** [FEATURES.md](../FEATURES.md)\n"
            "- **Availability:** available (since v2.0)\n"
            "- **Supersedes:** F03\n\n"
            "### Why\nUsers separate environments.\n\n"
            "### User Stories\n- [F01-US01] As a user, I can select a named profile so that settings stay isolated.\n"
        ),
    )
    _write(
        tmp_path / "features" / "F02-live-sync.md",
        (
            "# F02 — Live Sync\n\n"
            "- **Trunk:** [FEATURES.md](../FEATURES.md)\n"
            "- **Availability:** preview (opt-in beta)\n"
            "- **Audience:** Pro plan users\n"
            "- **Depends on:** F01\n\n"
            "### Why\nTeams share updates across machines.\n\n"
            "### Behavioral Guarantees\nChanges sync within 10 seconds while online.\n"
        ),
    )
    # Deprecated while still available AND superseded by two features (split)
    _write(
        tmp_path / "features" / "F03-legacy-ini.md",
        (
            "# F03 — Legacy INI\n\n"
            "- **Trunk:** [FEATURES.md](../FEATURES.md)\n"
            "- **Availability:** available\n"
            "- **Support:** deprecated (indefinite legacy access)\n"
            "- **Superseded by:** F01, F02\n\n"
            "### Why\nEarly configuration format.\n\n"
            "### User Stories\n- [F03-US01] As a legacy user, I can keep using existing INI files.\n\n"
            "### Sunset / Deprecation\n"
            "- **Why:** Could not represent nested profiles or sync metadata.\n"
            "- **User alternative:** Migrate to F01 and F02.\n"
        ),
    )
    # Removed with explicit "None" user alternative (no fake replacement invented)
    _write(
        tmp_path / "features" / "F04-ftp-upload.md",
        (
            "# F04 — FTP Upload\n\n"
            "- **Trunk:** [FEATURES.md](../FEATURES.md)\n"
            "- **Availability:** removed (v3.0)\n\n"
            "### Why\nAllowed uploading exports via unencrypted FTP.\n\n"
            "### Sunset / Deprecation\n"
            "- **Why:** Insecure plaintext credentials.\n"
            "- **User alternative:** None — retired with no replacement.\n"
        ),
    )
    # Proposed feature with full pre-implementation stories is valid!
    _write(
        tmp_path / "features" / "F05-offline-mode.md",
        (
            "# F05 — Offline Mode\n\n"
            "- **Trunk:** [FEATURES.md](../FEATURES.md)\n"
            "- **Availability:** proposed\n\n"
            "### Why\nTravelers lose connectivity.\n\n"
            "### User Stories\n- [F05-US01] As a traveler, I can queue edits offline so that work is not lost.\n"
        ),
    )
    # Withdrawn unshipped proposal needs no sunset fabrication
    _write(
        tmp_path / "features" / "F06-xml-export.md",
        (
            "# F06 — XML Export\n\n"
            "- **Trunk:** [FEATURES.md](../FEATURES.md)\n"
            "- **Availability:** withdrawn\n\n"
            "### Notes\nRejected before implementation due to lack of user demand.\n"
        ),
    )

    res = mod.validate_repo(tmp_path)
    assert res["errors"] == 0, res["findings"]
    assert res["warnings"] == 0, res["findings"]

    # Introduce a successor cycle F01 -> F03 -> F01 and verify error
    _write(
        tmp_path / "features" / "F01-profiles.md",
        (tmp_path / "features" / "F01-profiles.md").read_text(encoding="utf-8")
        .replace("- **Supersedes:** F03", "- **Superseded by:** F03"),
    )
    res_cycle = mod.validate_repo(tmp_path)
    assert any(
        f["check"] == "sunset-metadata" and "Circular" in f["detail"]
        for f in res_cycle["findings"]
    ), res_cycle["findings"]


def test_partial_story_retirement_and_decoupled_project_completion(tmp_path: Path) -> None:
    mod = _load_validator()
    _write(
        tmp_path / "FEATURES.md",
        _base_trunk("- [+] **F03** — [Profiles](features/F03-profiles.md)"),
    )
    _write(
        tmp_path / "features" / "F03-profiles.md",
        (
            "# F03 — Profiles\n\n"
            "- **Trunk:** [FEATURES.md](../FEATURES.md)\n"
            "- **Availability:** available\n\n"
            "### Why\nUsers isolate settings per environment.\n\n"
            "### User Stories\n"
            "- [F03-US01] As a user, I can create a profile so that settings stay separate.\n"
            "- [F03-US02] As a user, I can switch profiles so that I target the right environment.\n\n"
            "### Retired user stories\n"
            "- [F03-US03] Share a profile via public link. Removed in v3.0 due to unintended exposure. Alternative: None.\n"
        ),
    )
    _write(
        tmp_path / "PROJECTS.md",
        (
            "<!-- project-harness:schema=1 -->\n"
            "# Projects\n\n"
            "## Project index\n"
            "- [x] **P10** — [Flagged profile tweak](projects/P10-flagged-profile-tweak.md)\n"
            "- [x] **P11** — [Retire public sharing](projects/P11-retire-public-sharing.md)\n"
            "- [x] **P12** — [Internal profile refactor](projects/P12-internal-profile-refactor.md)\n"
            "- [~] **P13** — [Old sharing follow-up](projects/P13-old-sharing-followup.md)\n"
        ),
    )
    # P10 finished behind a disabled flag -> no contract change yet -> advisory only, zero errors!
    _write(
        tmp_path / "projects" / "P10-flagged-profile-tweak.md",
        "# P10 — Flagged profile tweak\n\n**References**\n- **Trunk:** [PROJECTS.md](../PROJECTS.md)\n- **Features:** modifies F03-US01\n",
    )
    # P11 finished & references retired F03-US03 -> still resolves cleanly!
    _write(
        tmp_path / "projects" / "P11-retire-public-sharing.md",
        "# P11 — Retire public sharing\n\n**References**\n- **Trunk:** [PROJECTS.md](../PROJECTS.md)\n- **Features:** sunsets F03-US03\n",
    )
    # P12 relied on F03 for an internal refactor -> zero advisories, zero errors!
    _write(
        tmp_path / "projects" / "P12-internal-profile-refactor.md",
        "# P12 — Internal profile refactor\n\n**References**\n- **Trunk:** [PROJECTS.md](../PROJECTS.md)\n- **Features:** relies on F03-US02\n",
    )
    # P13 is still in progress targeting retired F03-US03 -> warning!
    _write(
        tmp_path / "projects" / "P13-old-sharing-followup.md",
        "# P13 — Old sharing follow-up\n\n**References**\n- **Trunk:** [PROJECTS.md](../PROJECTS.md)\n- **Features:** modifies F03-US03\n",
    )

    res = mod.validate_repo(tmp_path)
    assert res["project_harness_compatible"] is True
    assert res["errors"] == 0, res["findings"]
    assert res["warnings"] == 1
    assert any(
        f["check"] == "cross-harness" and f["target"] == "P13" and "retired story" in f["detail"]
        for f in res["findings"]
    )
    # P12 ("relies on") must NOT trigger an advisory
    assert not any(f["check"] == "cross-harness-advisory" and "P12" in f["detail"] for f in res["findings"])
    # P10 triggers info advisory only (exit code 0)
    assert any(f["check"] == "cross-harness-advisory" and "P10" in f["detail"] for f in res["findings"])
    assert mod.main(["--repo", str(tmp_path), "--json"]) == 0


def test_schema_gating_ignores_inline_projects_md_and_unmarked_features_md(tmp_path: Path) -> None:
    mod = _load_validator()
    # Missing FEATURES.md fails non-detect mode with errors=1, exit 1; detect-only exits 0
    missing_detect = mod.validate_repo(tmp_path, detect_only=True)
    assert missing_detect["recognized"] is False
    assert missing_detect["errors"] == 0
    missing_full = mod.validate_repo(tmp_path)
    assert missing_full["recognized"] is False
    assert missing_full["errors"] == 1
    assert mod.main(["--repo", str(tmp_path), "--json"]) == 1

    # Unmarked FEATURES.md
    _write(tmp_path / "FEATURES.md", "# Features\n\nJust a marketing page.\n")
    detect = mod.validate_repo(tmp_path, detect_only=True)
    assert detect["recognized"] is False

    # Valid FEATURES.md paired with inline-section PROJECTS.md (like smorinlabs-skills)
    _write(tmp_path / "FEATURES.md", _base_trunk())
    _write(tmp_path / "PROJECTS.md", "# Projects\n\n## [x] Project P01: Inline style\n")
    res = mod.validate_repo(tmp_path)
    assert res["recognized"] is True
    assert res["project_harness_compatible"] is False
    assert res["errors"] == 0


def test_branch_collision_detection_catches_concurrent_feature_and_story_ids(tmp_path: Path) -> None:
    mod = _load_validator()

    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True, text=True)

    git("init", "-b", "main")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Test User")

    _write(
        tmp_path / "FEATURES.md",
        _base_trunk("- [+] **F01** — [Auth](features/F01-auth.md)"),
    )
    _write(
        tmp_path / "features" / "F01-auth.md",
        (
            "# F01 — Auth\n\n"
            "- **Trunk:** [FEATURES.md](../FEATURES.md)\n"
            "- **Availability:** available\n\n"
            "### Why\nUsers authenticate.\n\n"
            "### User Stories\n"
            "- [F01-US01] As a user, I can sign in.\n"
        ),
    )
    git("add", ".")
    git("commit", "-m", "initial")

    # Fork feature branch before main moves forward
    git("checkout", "-b", "feat/branch-a")
    _write(
        tmp_path / "FEATURES.md",
        _base_trunk(
            "- [+] **F01** — [Auth](features/F01-auth.md)\n"
            "- [+] **F02** — [Branch A Export](features/F02-branch-a-export.md)"
        ),
    )
    _write(
        tmp_path / "features" / "F01-auth.md",
        (tmp_path / "features" / "F01-auth.md").read_text(encoding="utf-8")
        + "- [F01-US02] As a user, I can use passkeys.\n",
    )
    _write(
        tmp_path / "features" / "F02-branch-a-export.md",
        (
            "# F02 — Branch A Export\n\n"
            "- **Trunk:** [FEATURES.md](../FEATURES.md)\n"
            "- **Availability:** available\n\n"
            "### Why\nExport data.\n\n"
            "### User Stories\n- [F02-US01] As a user, I can export CSV.\n"
        ),
    )
    git("add", ".")
    git("commit", "-m", "branch-a")

    # Simulate main independently allocating F02 and F01-US02
    git("checkout", "main")
    _write(
        tmp_path / "FEATURES.md",
        _base_trunk(
            "- [+] **F01** — [Auth](features/F01-auth.md)\n"
            "- [+] **F02** — [Main Billing](features/F02-main-billing.md)"
        ),
    )
    _write(
        tmp_path / "features" / "F01-auth.md",
        (tmp_path / "features" / "F01-auth.md").read_text(encoding="utf-8")
        + "- [F01-US02] As a user, I can reset my password.\n",
    )
    _write(
        tmp_path / "features" / "F02-main-billing.md",
        (
            "# F02 — Main Billing\n\n"
            "- **Trunk:** [FEATURES.md](../FEATURES.md)\n"
            "- **Availability:** available\n\n"
            "### Why\nManage billing.\n\n"
            "### User Stories\n- [F02-US01] As an admin, I can download invoices.\n"
        ),
    )
    git("add", ".")
    git("commit", "-m", "main-diverged")

    git("checkout", "feat/branch-a")
    res = mod.validate_repo(tmp_path, check_branch="main")
    branch_errors = [f for f in res["findings"] if f["check"] == "branch-collision" and f["severity"] == "error"]
    assert any(f["target"] == "F02" for f in branch_errors), branch_errors
    assert any(f["target"] == "F01" and "F01-US02" in f["detail"] for f in branch_errors), branch_errors


def test_session_map_does_not_crawl_features_with_plain_text_refs(tmp_path: Path) -> None:
    """Regression test for the session-map recursive markdown-link trap."""
    sys.path.insert(0, str(SESSION_MAP_SCRIPTS))
    try:
        from session_map.projects import collect_projects
    finally:
        sys.path.remove(str(SESSION_MAP_SCRIPTS))

    subprocess.run(["git", "-C", str(tmp_path), "init", "-b", "main"], check=True, capture_output=True)
    _write(
        tmp_path / "PROJECTS.md",
        (
            "<!-- project-harness:schema=1 -->\n"
            "# Projects\n\n"
            "## Project index\n"
            "- [~] **P01** — [Profiles work](projects/P01-profiles-work.md)\n"
        ),
    )
    _write(
        tmp_path / "projects" / "P01-profiles-work.md",
        (
            "# P01 — Profiles work\n\n"
            "**References**\n"
            "- **Trunk:** [PROJECTS.md](../PROJECTS.md)\n"
            "- **Features:** modifies F01-US01, relies on F02\n\n"
            "### Tests & Tasks\n"
            "- [ ] [P01-TS01] Add profile tests\n"
        ),
    )
    rows = []
    for i in range(1, 31):
        fid = f"F{i:02d}"
        rows.append(f"- [+] **{fid}** — [Feature {i}](features/{fid}-feature-{i}.md)")
        _write(
            tmp_path / "features" / f"{fid}-feature-{i}.md",
            (
                f"# {fid} — Feature {i}\n\n"
                "- **Trunk:** [FEATURES.md](../FEATURES.md)\n"
                "- **Availability:** available\n\n"
                "### Why\nReason.\n\n"
                f"### User Stories\n- [{fid}-US01] As a user, I can use feature {i}.\n"
            ),
        )
    _write(tmp_path / "FEATURES.md", _base_trunk("\n".join(rows)))

    old = {"machine_id": "test-machine", "projects": {}, "plans": {}}
    metrics = {"plan_cache_hits": 0, "plans_parsed": 0}
    projects, plans, _sources = collect_projects(
        {"roots": [str(tmp_path)]}, [], old, True, {}, metrics
    )
    assert len(projects) == 1
    plan_paths = {Path(p["path"]).name for p in plans.values()}
    assert plan_paths == {"PROJECTS.md", "P01-profiles-work.md"}, plan_paths


def test_relocated_templates_pass_destination_hygiene(tmp_path: Path) -> None:
    mod = _load_validator()
    for name in ("FEATURES.md", "feature-harness-pointer.md"):
        content = (TEMPLATES / name).read_text(encoding="utf-8")
        for bad in ("{{", "TBD", "<TODO", "/Users/"):
            assert bad not in content, f"{name} contains forbidden token {bad!r}"
        _write(tmp_path / name, content)

    (tmp_path / "features").mkdir()
    res = mod.validate_repo(tmp_path)
    assert res["recognized"] is True
    assert res["errors"] == 0, res["findings"]


def test_trunk_row_pointing_to_non_feature_file_fails_parity(tmp_path: Path) -> None:
    mod = _load_validator()
    _write(tmp_path / "README.md", "# Not a feature contract\n")
    _write(
        tmp_path / "FEATURES.md",
        _base_trunk("- [+] **F01** — [Bogus](README.md)"),
    )
    (tmp_path / "features").mkdir()

    res = mod.validate_repo(tmp_path)
    assert res["errors"] >= 1
    assert any(
        f["check"] == "trunk-file-parity" and f["target"] == "F01"
        for f in res["findings"]
    ), res["findings"]


def test_fenced_examples_and_html_comments_excluded_from_story_extraction(tmp_path: Path) -> None:
    mod = _load_validator()
    _write(
        tmp_path / "FEATURES.md",
        _base_trunk(
            "- [+] **F01** — [Profiles](features/F01-profiles.md)\n"
            "- [+] **F02** — [Example Only](features/F02-example-only.md)"
        ),
    )
    # F01 has a real story PLUS a fenced code block repeating F01-US01 and an HTML comment with F99-US99
    _write(
        tmp_path / "features" / "F01-profiles.md",
        (
            "# F01 — Profiles\n\n"
            "- **Trunk:** [FEATURES.md](../FEATURES.md)\n"
            "- **Availability:** available\n\n"
            "### Why\nIsolate environments.\n\n"
            "### User Stories\n"
            "- [F01-US01] As a user, I can select a profile.\n"
            "<!-- - [F99-US99] Commented draft from another ID -->\n"
            "```markdown\n"
            "- [F01-US01] Example repeating active ID\n"
            "- [F99-US02] Example referencing another prefix\n"
            "```\n"
        ),
    )
    # F02 has ONLY a fenced bullet inside User Stories -> must fail minimum-contract!
    _write(
        tmp_path / "features" / "F02-example-only.md",
        (
            "# F02 — Example Only\n\n"
            "- **Trunk:** [FEATURES.md](../FEATURES.md)\n"
            "- **Availability:** available\n\n"
            "### Why\nTesting fence isolation.\n\n"
            "### User Stories\n"
            "```markdown\n"
            "- [F02-US01] Example only, not a real story\n"
            "```\n"
        ),
    )

    res_f01 = mod.validate_repo(tmp_path, only_feature="F01")
    assert res_f01["errors"] == 0, res_f01["findings"]
    assert res_f01["feature_count"] == 1

    res_f02 = mod.validate_repo(tmp_path, only_feature="F02")
    assert res_f02["errors"] == 1
    assert any(f["check"] == "minimum-contract" and f["target"] == "F02" for f in res_f02["findings"])


def test_branch_collision_catches_invalid_ref_and_same_path_independent_allocation(tmp_path: Path) -> None:
    mod = _load_validator()

    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True, text=True)

    git("init", "-b", "main")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Test User")
    _write(tmp_path / "FEATURES.md", _base_trunk("- [+] **F01** — [Core](features/F01-core.md)"))
    _write(
        tmp_path / "features" / "F01-core.md",
        "# F01 — Core\n\n- **Trunk:** [FEATURES.md](../FEATURES.md)\n- **Availability:** available\n\n### Why\nCore.\n\n### User Stories\n- Plain core story.\n",
    )
    git("add", ".")
    git("commit", "-m", "base")

    # Invalid ref must error (not silently skip as CLEAN)
    res_bad_ref = mod.validate_repo(tmp_path, check_branch="refs/heads/does-not-exist")
    assert res_bad_ref["errors"] == 1
    assert any(
        f["check"] == "branch-collision" and "unavailable" in f["detail"]
        for f in res_bad_ref["findings"]
    ), res_bad_ref["findings"]

    # Two branches independently add F02 at the EXACT same path with different plain stories
    git("checkout", "-b", "feat/a")
    _write(
        tmp_path / "FEATURES.md",
        _base_trunk(
            "- [+] **F01** — [Core](features/F01-core.md)\n"
            "- [+] **F02** — [Export](features/F02-export.md)"
        ),
    )
    _write(
        tmp_path / "features" / "F02-export.md",
        "# F02 — Export\n\n- **Trunk:** [FEATURES.md](../FEATURES.md)\n- **Availability:** available\n\n### Why\nCSV export.\n\n### User Stories\n- Export CSV files.\n",
    )
    git("add", ".")
    git("commit", "-m", "branch-a-f02")

    git("checkout", "main")
    _write(
        tmp_path / "FEATURES.md",
        _base_trunk(
            "- [+] **F01** — [Core](features/F01-core.md)\n"
            "- [+] **F02** — [Export](features/F02-export.md)"
        ),
    )
    _write(
        tmp_path / "features" / "F02-export.md",
        "# F02 — Export\n\n- **Trunk:** [FEATURES.md](../FEATURES.md)\n- **Availability:** available\n\n### Why\nPDF export.\n\n### User Stories\n- Export PDF reports.\n",
    )
    git("add", ".")
    git("commit", "-m", "main-f02")

    git("checkout", "feat/a")
    res_same_path = mod.validate_repo(tmp_path, check_branch="main")
    assert any(
        f["check"] == "branch-collision" and f["target"] == "F02" and "independently allocated" in f["detail"]
        for f in res_same_path["findings"]
    ), res_same_path["findings"]


def test_scoped_feature_validation_rejects_missing_id_and_reports_scoped_count(tmp_path: Path) -> None:
    mod = _load_validator()
    _write(
        tmp_path / "FEATURES.md",
        _base_trunk(
            "- [+] **F01** — [One](features/F01-one.md)\n"
            "- [+] **F02** — [Two](features/F02-two.md)"
        ),
    )
    for fid, slug in (("F01", "one"), ("F02", "two")):
        _write(
            tmp_path / "features" / f"{fid}-{slug}.md",
            f"# {fid} — {slug.title()}\n\n- **Trunk:** [FEATURES.md](../FEATURES.md)\n- **Availability:** available\n\n### Why\nWhy.\n\n### User Stories\n- [{fid}-US01] Do {slug}.\n",
        )

    res_one = mod.validate_repo(tmp_path, only_feature="F01")
    assert res_one["errors"] == 0
    assert res_one["feature_count"] == 1

    res_missing = mod.validate_repo(tmp_path, only_feature="F99")
    assert res_missing["errors"] == 1
    assert res_missing["feature_count"] == 0
    assert any(f["check"] == "scope" and f["target"] == "F99" for f in res_missing["findings"])


def test_repo_unused_references_and_metadata_backed_required_fields(tmp_path: Path) -> None:
    mod = _load_validator()
    # Part A: repo unused_fields: ["references"] exempts missing Trunk bullet
    _write(
        tmp_path / ".feature-harness" / "feature-harness.config.json",
        json.dumps({"schema": 1, "unused_fields": ["references"]}),
    )
    _write(tmp_path / "FEATURES.md", _base_trunk("- [+] **F01** — [Minimal](features/F01-minimal.md)"))
    _write(
        tmp_path / "features" / "F01-minimal.md",
        "# F01 — Minimal\n\n- **Availability:** available\n\n### Why\nLean.\n\n### User Stories\n- [F01-US01] Use it.\n",
    )
    res_a = mod.validate_repo(tmp_path)
    assert res_a["errors"] == 0, res_a["findings"]

    # Part B: metadata-backed required_fields (sunset-alternative & references) pass when present
    _write(
        tmp_path / ".feature-harness" / "feature-harness.config.json",
        json.dumps({"schema": 1, "required_fields": ["why", "references", "sunset-alternative"]}),
    )
    _write(tmp_path / "FEATURES.md", _base_trunk("- [-] **F01** — [Old FTP](features/F01-old-ftp.md)"))
    (tmp_path / "features" / "F01-minimal.md").unlink()
    _write(
        tmp_path / "features" / "F01-old-ftp.md",
        (
            "# F01 — Old FTP\n\n"
            "- **Trunk:** [FEATURES.md](../FEATURES.md)\n"
            "- **Availability:** removed\n\n"
            "### Why\nLegacy file transfer.\n\n"
            "### Sunset / Deprecation\n"
            "- **Why:** Plaintext credentials.\n"
            "- **User alternative:** None — retired with no replacement.\n"
        ),
    )
    res_b = mod.validate_repo(tmp_path)
    assert res_b["errors"] == 0, res_b["findings"]


def test_symlink_outside_repo_rejected_and_stale_successor_arrow_warned(tmp_path: Path) -> None:
    mod = _load_validator()
    repo = tmp_path / "repo"
    outside = tmp_path / "outside.md"
    _write(outside, "# F02 — Secret\n\n- **Availability:** available\n\n### Why\nOutside.\n")

    _write(
        repo / "FEATURES.md",
        _base_trunk(
            "- [+] **F01** — [New](features/F01-new.md)\n"
            "- [!] **F03** — [Old](features/F03-old.md) *(→ F01, F99)*"
        ),
    )
    _write(
        repo / "features" / "F01-new.md",
        "# F01 — New\n\n- **Trunk:** [FEATURES.md](../FEATURES.md)\n- **Availability:** available\n\n### Why\nNew.\n\n### User Stories\n- [F01-US01] Use new.\n",
    )
    _write(
        repo / "features" / "F03-old.md",
        (
            "# F03 — Old\n\n"
            "- **Trunk:** [FEATURES.md](../FEATURES.md)\n"
            "- **Availability:** available\n"
            "- **Support:** deprecated\n"
            "- **Superseded by:** F01\n\n"
            "### Why\nOld.\n\n"
            "### User Stories\n- [F03-US01] Use old.\n\n"
            "### Sunset / Deprecation\n- **Why:** Replaced by F01.\n"
        ),
    )
    # Symlink escaping the repository inside features/
    (repo / "features" / "F02-escape.md").symlink_to(outside)

    res = mod.validate_repo(repo)
    assert any(
        f["check"] == "trunk-file-parity" and f["target"] == "F02" and "outside the repository" in f["detail"]
        for f in res["findings"]
    ), res["findings"]
    assert any(
        f["check"] == "derived-glyph-parity" and f["target"] == "F03" and "stale" in f["detail"] and "F99" in f["detail"]
        for f in res["findings"]
    ), res["findings"]


def test_malformed_config_types_and_fenced_project_feature_examples(tmp_path: Path) -> None:
    mod = _load_validator()
    _write(tmp_path / "FEATURES.md", _base_trunk("- [+] **F01** — [Core](features/F01-core.md)"))
    _write(
        tmp_path / "features" / "F01-core.md",
        "# F01 — Core\n\n- **Trunk:** [FEATURES.md](../FEATURES.md)\n- **Availability:** available\n\n### Why\nCore.\n\n### User Stories\n- [F01-US01] Use core.\n",
    )

    # Non-object root JSON must produce a config error instead of raising
    _write(tmp_path / ".feature-harness" / "feature-harness.config.json", "[]")
    res_list = mod.validate_repo(tmp_path)
    assert res_list["errors"] == 1
    assert any(f["check"] == "config" and "JSON object" in f["detail"] for f in res_list["findings"])

    # Non-list unused_fields / required_fields must produce config errors instead of raising
    _write(
        tmp_path / ".feature-harness" / "feature-harness.config.json",
        json.dumps({"schema": 1, "unused_fields": None, "required_fields": "why"}),
    )
    res_bad_types = mod.validate_repo(tmp_path)
    assert res_bad_types["errors"] == 2
    assert any(f["check"] == "config" and "unused_fields" in f["detail"] for f in res_bad_types["findings"])
    assert any(f["check"] == "config" and "required_fields" in f["detail"] for f in res_bad_types["findings"])

    # Remove bad config and test fenced/commented Features examples in project files
    (tmp_path / ".feature-harness" / "feature-harness.config.json").unlink()
    _write(
        tmp_path / "PROJECTS.md",
        "<!-- project-harness:schema=1 -->\n# Projects\n\n## Project index\n- [~] **P01** — [Docs](projects/P01-docs.md)\n",
    )
    _write(
        tmp_path / "projects" / "P01-docs.md",
        (
            "# P01 — Docs\n\n"
            "**References**\n"
            "- **Trunk:** [PROJECTS.md](../PROJECTS.md)\n"
            "- **Features:** relies on F01-US01\n\n"
            "### Notes\n"
            "<!-- - **Features:** modifies F99-US01 -->\n"
            "```markdown\n"
            "- **Features:** modifies F99-US01\n"
            "```\n"
        ),
    )
    res_proj = mod.validate_repo(tmp_path)
    assert res_proj["errors"] == 0, res_proj["findings"]
    assert res_proj["warnings"] == 0, res_proj["findings"]
