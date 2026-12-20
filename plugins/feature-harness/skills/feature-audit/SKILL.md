---
name: feature-audit
description: Validate FEATURES.md and features/ deterministically for schema, parity, ID uniqueness, derived glyphs, minimal contract compliance (honoring Not applicable/N/A opt-outs), sunset graphs, and cross-harness references, plus optional advisory what-and-why semantic review. Use when asked "audit features", "validate FEATURES.md", "check feature drift", or "check for implementation details in features". Not for auditing project tasks (project-audit) or listing features (feature-catalog).
arguments: [scope]
argument-hint: "[F##] [--semantic] [--check-branch] [--json]"
allowed-tools: Read Edit Write Bash AskUserQuestion
---

# feature-audit

Deterministic structural validation plus optional targeted semantic review for
`FEATURES.md` and `features/`.

## Iron Law

> **NO FIX WITHOUT POST-FIX RE-VERIFICATION.** After applying any user-approved
> fix, re-run the validator script (and re-read the edited lines for semantic
> edits) to confirm the finding is actually gone before reporting it fixed.
>
> No exceptions: not "the edit is one character", not "I just wrote it myself",
> not "I pointed the user at another skill so it's resolved". Unresolved
> cross-plugin handoffs are reported as **unresolved**, never as verified fixes.
>
> Violating the letter of this rule is violating the spirit of it.

## When to use

- *"Audit features"* / *"Validate FEATURES.md."*
- *"Check F03 for drift or implementation details (`feature-audit F03 --semantic`)."*
- Before merging a branch that adds new `F##` or `F##-US##` IDs
  (`feature-audit --check-branch`).

## Workflow

### Layer 1 — Deterministic structural validation (always runs)

1. Locate [validate_features.py](scripts/validate_features.py) relative to this
   skill directory (anchored via `realpath` when resolving lexically) and run
   it via `Bash`:
   ```bash
   python3 "<skill-dir>/scripts/validate_features.py" --repo . --json
   ```
   Pass `--feature F<NN>` when scoped to one feature and `--check-branch` when
   requested. See [checks.md](references/checks.md) for all structural checks.
2. Inspect the JSON findings (`errors`, `warnings`, `advisories`):
   - **Intentionally omitted fields are never errors:** Fields marked in
     per-feature `Not applicable:` / inline `N/A` or repo-level `unused_fields`
     pass automatically. Never treat them as broken.
   - **Cross-harness advisories are not errors:** When a canonical `PROJECTS.md`
     is present, completed `[x]` projects declaring feature changes appear as
     `info` advisories (*"review whether the user promise changed"*). Do not
     pressure the user to add empty history entries when users saw no change.
   - If `FEATURES.md` lacks `<!-- feature-harness:schema=1 -->`, report clearly
     that no recognized `feature-harness` catalog exists and exit cleanly.

### Layer 2 — Targeted semantic review (on `--semantic`, single-feature scope, or user request)

Run inline against only the requested or recently changed feature files (never
spray LLM calls over dozens of unchanged files). Follow
[semantic-review.md](references/semantic-review.md):

1. Apply the **two-question what-vs-how test** across **all** sections
   (including `### History`, `### Non-goals & Boundaries`, and notes):
   - *Does a customer, developer, administrator, or other product consumer rely
     on this behavior?*
   - *Could this detail itself change internally without changing anything a
     consumer relies on?*
2. Flag likely implementation leakage, disguised internal stories (e.g.
   *"benefit from the caching layer"*), or overlapping/contradictory promises
   as **advisory findings** with quoted evidence and a concrete rewrite. Never
   auto-delete technical terms that belong to a public CLI/API/format contract.

### Walking findings & applying fixes

1. Report a crisp summary: errors, warnings, advisories (plus semantic
   suggestions if Layer 2 ran). If zero findings, report `CLEAN` with the exact
   count of validated features and exit.
2. Walk actionable findings with the user (via `AskUserQuestion` with
   recommendation first: **Fix**, **Mark `Not applicable`**, **Skip / Leave as
   unresolved**, or **Explain**). Related mechanical fixes on the same feature
   may be grouped into one reviewable diff when the user prefers, rather than
   creating noisy per-line commits.
3. For each approved edit:
   - Apply the change (or hand off to `feature-refine` if the fix narrows or
     removes an existing user promise—do not bypass `feature-refine`'s Iron Law!).
   - Commit explicitly touched paths only:
     `git commit -m "fix(features): <summary>" -- <explicit paths>`.
   - **Re-verify (Iron Law):** re-run `validate_features.py` (and re-read the
     file for semantic edits) and confirm the finding is absent.
4. Close with a factual tally: fixed & verified, marked `Not applicable`,
   skipped, and **unresolved handoffs** (e.g., cross-plugin `projects/P##` edits
   owned by `project-audit`).

## What this skill deliberately does not do

- Does not flag optional sections (`What`, `Non-goals`, `History`) or explicit
  `Not applicable` / `N/A` / `unused_fields` omissions as broken.
- Does not mutate `PROJECTS.md` or `projects/` files (surfaces findings and
  reports them as unresolved handoffs to `project-audit` / `project-refine`).
- Does not require a feature change solely because a `P##` project reached `[x]`.
- Does not automatically delete technical terminology during semantic review.

## Red Flags

| Thought | Reality |
|---|---|
| "This simple feature has no `### Non-goals` — I'll flag it as incomplete" | Non-goals is optional by default; explicit `Not applicable` / `N/A` always passes. |
| "Completed project P21 modified F03 — I'll mark F03 as broken" | Project completion ≠ product availability. Surface as an advisory review prompt only. |
| "I edited the file myself, no need to re-run the validator" | Iron Law. Re-run `validate_features.py` and confirm zero regression. |
| "I told the user to fix `projects/P21` in `project-audit`, so that finding is resolved" | A pointer is an unresolved handoff. Report it as unresolved. |
| "This story mentions HTTP 409 and `--profile` — that's technical, delete it!" | Public APIs, CLI flags, and documented formats are consumer promises. Apply the two-question test. |
| "I'll run plain `git commit` after fixing" | Always commit explicit `-- <paths>` so unrelated staged changes stay untouched. |

## See also

- `../_conventions.md` — schema v1, opt-outs, and consumer what-vs-how rules.
- [checks.md](references/checks.md) — full definitions of all deterministic checks.
- [semantic-review.md](references/semantic-review.md) — advisory what-and-why-only review procedure.
- [validate_features.py](scripts/validate_features.py) — deterministic stdlib Python validator.
- `feature-refine` — interactive edits that narrow/remove promises or change lifecycle state.

## Resolving shared references

Shared citations in this skill are relative to this file. From this `SKILL.md`,
the external shared target is `../_conventions.md`, while in-skill siblings live
at [checks.md](references/checks.md), [semantic-review.md](references/semantic-review.md),
and [validate_features.py](scripts/validate_features.py).

- In symlink placements (e.g. under `~/.claude/skills/` or `~/.agents/skills/`),
  `../` traverses through the symlink into the install tree, so relative paths
  resolve via the OS.
- When computing paths lexically (including invoking the validator script),
  anchor on the `realpath` of this `SKILL.md` first, then apply the relative
  path.
- In sibling-absent bare copies, fall back to locating the installed
  `feature-harness` plugin root and resolve the shared file there.
