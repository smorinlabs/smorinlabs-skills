# feature-audit

Validates `FEATURES.md` and `features/` using a two-layer audit: first a
fast, zero-dependency stdlib Python validator (`validate_features.py`) covering
schema markers, trunk/file parity, feature and story ID uniqueness, derived
trunk glyphs, minimal contract completeness (explicitly honoring per-feature
`Not applicable` / inline `N/A` and repo-level `unused_fields` so omitted
fields are never flagged as broken), sunset/successor cycle checks, optional
branch ID collision checks (`--check-branch`), and schema-gated cross-harness
checks with `PROJECTS.md`; second an optional targeted semantic review
(`--semantic`) applying the two-question what-vs-how test to catch internal
implementation leakage without auto-deleting public CLI/API terms. Every
accepted fix is re-verified immediately after editing.

**Triggers on:** "audit features", "validate FEATURES.md", "check feature
drift", "check for implementation details in features" ·
**Arguments:** `[scope]` — optional `F##`, plus `--semantic`, `--check-branch`,
or `--json`

## Install

| Mode | When | How |
|---|---|---|
| Plugin (recommended) | Just use it | `/plugin install feature-harness@smorinlabs-skills` |
| Dev symlink | Tweak/iterate | `git clone https://github.com/smorinlabs/smorinlabs-skills` then `ln -s "$(pwd)/smorinlabs-skills/plugins/feature-harness/skills/feature-audit" ~/.claude/skills/feature-audit` |
| Direct copy | No marketplace access | copy the full `plugins/feature-harness/` directory (preserving `skills/_conventions.md` alongside `skills/feature-audit/`) to a local folder, then `ln -s <copy>/skills/feature-audit ~/.claude/skills/feature-audit` |

**Codex:** install from a terminal:

```sh
codex plugin marketplace add smorinlabs/smorinlabs-skills
codex plugin add feature-harness@smorinlabs-skills
```

For development, link the cloned skill into `~/.agents/skills` (Codex, Muse,
OpenCode, Antigravity, and borg1 discover skills there).

## Example session

> "Audit features --check-branch"
> → runs `validate_features.py --repo . --check-branch --json`, reports
> structural errors, warnings, and cross-harness advisories separately (ignoring
> any fields opted out via `Not applicable` or `unused_fields`), walks
> actionable findings with the user, commits accepted fixes explicitly, and
> re-runs the validator to prove every fixed finding is gone.
