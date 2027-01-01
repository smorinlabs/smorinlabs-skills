---
name: feature-add
description: Record a product feature in FEATURES.md and features/F##-<slug>.md with its what, why, and user stories — capturing a new proposal, registering an already-shipped feature, or bulk-seeding a brownfield product catalog. Use when asked "record this feature in FEATURES.md", "add a feature for X", "document existing features", or "start tracking features here". Not for building or implementing a feature (superpowers:brainstorming), capturing work tasks (project-add), or editing an existing feature (feature-refine).
arguments: [seed]
argument-hint: "[seed-title] [--available|--preview|--discover]"
allowed-tools: Read Edit Write Bash AskUserQuestion
---

# feature-add

Add one or more features to a repository's `FEATURES.md` functional contract
while keeping capture low-friction, what-and-why pure, and brownfield-friendly.

## When to use

- *"Record what configuration profiles promise in FEATURES.md."*
- *"Add a proposed feature for offline mode."*
- *"Register already-shipped feature X (`--available`)."*
- *"Document our existing undocumented features (`--discover`)."*
- First-time setup of `FEATURES.md` in a repo.

## Modes

1. **Single feature (default, `--available`, or `--preview`):** registers one
   proposal (`Availability: proposed`, default) or directly registers an
   already-live capability (`Availability: available (documented as of <YYYY-MM-DD>)`
   or `Availability: preview`).
2. **Brownfield bulk onboarding (`--discover`):** surveys user-facing surfaces
   (`README.md`, `docs/`, CLI `--help` text, public routes/commands, or
   user-provided list) to propose a confirmable batch of already-shipped
   capabilities and register approved ones in one clean commit.

## Workflow

1. **Bootstrap check (first authorized write).** Check `FEATURES.md` for
   `<!-- feature-harness:schema=1 -->`. If missing, follow `../_bootstrap.md`
   before writing any feature file (every write gated on explicit user
   confirmation). Never overwrite an unrelated `FEATURES.md` or clobber a
   non-feature-harness `features/` directory.
2. **Load repo field preferences (if present).** Check for
   `.feature-harness/feature-harness.config.json` to honor any `unused_fields`
   or custom `required_fields`.
3. **Gather only missing information (accept complete input in one turn).**
   If the user already supplied the title, why, stories, or availability in
   their message, confirm/use them instead of re-asking. Otherwise ask one
   focused question at a time via `AskUserQuestion` when options exist:
   - **Title:** consumer-facing capability name (not an internal subsystem).
   - **Availability:** `proposed` (nonbinding), `available` (already shipped),
     or `preview` (beta/limited—ask `Audience` if restricted).
   - **Why:** what user problem or goal justifies this capability (full
     clarity—no artificial 80-character cap).
   - **User Stories (or Behavioral Guarantees):** what a user should be able to
     do and why. Required on `available`/`preview` unless explicitly opted out:
     if the user declines one of the two, provide the other; if declining both,
     record `- **Not applicable:** contract` (or `user-stories, behavioral-guarantees`).
     Optional on raw `proposed` stubs (full pre-implementation proposals with
     stories are welcome too!).
   - **Optional sections & explicit opt-outs:** Do **not** force `### What`,
     `### Non-goals & Boundaries`, `### Behavioral Guarantees` (when stories
     exist), or `### History`. If the user says a field doesn't apply, record
     `- **Not applicable:** <field> (<reason>)` in metadata or omit optional
     sections cleanly.
4. **Brownfield `--discover` flow (when requested):**
   - Inspect only user-facing surfaces (docs, README, CLI commands, UI routes,
     existing product specs)—translate into consumer **what & why**, stripping
     internal modules/implementation details.
   - Present the candidate list to the user for approval/trimming via
     `AskUserQuestion` before writing anything.
   - Register each approved capability directly as
     `available (documented as of <YYYY-MM-DD>)` (or `preview` if flagged) with
     `### Why` and draft `### User Stories`.
5. **Allocate ID and write stable file.**
   - Compute `F<max+1>` from local `FEATURES.md` and `features/F*.md` (always
     monotonic; IDs are provisional on feature branches and immutable once
     merged to the default branch; zero-pad to at least 2 digits, e.g. `F01`).
   - Compute a stable kebab-case filename `features/F<NN>-<slug>.md` (no
     trailing hyphen; this path stays stable across future status and title
     changes).
   - Render from `../../templates/feature-contract.md`, substituting values and
     stripping every unused optional section so zero `{{...}}` placeholders or
     empty headings remain.
   - Number stories monotonically `[F<NN>-US01]`, `[F<NN>-US02]`, … when stories
     are provided.
6. **Update `FEATURES.md` in the derived section with the derived glyph:**
   - `proposed` → `## Proposals`, `- [?] **F<NN>** — [<Title>](features/F<NN>-<slug>.md)`
   - `preview` → `## Product Catalog`, `- [~] **F<NN>** — [<Title>](features/F<NN>-<slug>.md)`
   - `available` → `## Product Catalog`, `- [+] **F<NN>** — [<Title>](features/F<NN>-<slug>.md)`
7. **Isolated commit and verification.**
   - Stage and commit **only** the explicit feature files touched:
     `git add FEATURES.md features/F<NN>-<slug>.md`
     `git commit -m "docs(features): add F<NN> — <title>" -- FEATURES.md features/F<NN>-<slug>.md`
     (For `--discover`, group the approved batch into one isolated commit naming
     the range, e.g. `docs(features): seed brownfield catalog (F01–F12)`.)
   - Confirm in one line with the provisional ID, availability, and local commit
     SHA. Mention `feature-audit --check-branch` before merging if working on a
     branch alongside other contributors.

## What this skill deliberately does not do

- Does not write implementation plans, source code, or project tasks (point at
  `project-add`, `project-refine`, or implementation skills).
- Does not invent implementation details (`Code` paths, DB tables, internal
  modules) inside feature files.
- Does not force padding optional sections when the user wants a lean contract.
- Does not sweep unrelated staged changes into the commit.

## Red Flags

| Thought | Reality |
|---|---|
| "The user gave me everything in one paragraph, let me still ask 4 questions" | Ask only for missing info. Confirm and write. |
| "I'll add a trailing hyphen `F05-offline-.md` because it's a proposal" | Never. Filenames stay stable from day 1 so inbound links never rot. |
| "This is a brownfield product with 20 features — I'll make 20 separate commits one by one" | Use `--discover` to approve the batch and land one clean brownfield seed commit. |
| "User didn't mention non-goals — I'll invent boilerplate `### Non-goals & Boundaries`" | Optional sections stay omitted (or marked `Not applicable`) unless the user provides them. |
| "I'll run plain `git commit -m ...` without pathspecs" | Bare `git commit` can capture unrelated staged work. Always pass explicit `-- <paths>`. |
| "User said 'capture this idea for refactoring the DB' — I'll add it to FEATURES.md" | Internal refactors belong in `project-add`, not `FEATURES.md`, unless a user-visible promise changes. |

## See also

- `../_conventions.md` — schema v1, minimal floor, and opt-out rules.
- `../_bootstrap.md` — first-write bootstrap procedure.
- `../../templates/FEATURES.md` — starter trunk copied during bootstrap.
- `../../templates/feature-contract.md` — per-feature template.
- `feature-refine` — evolve stories, retire a story, deprecate, sunset, or withdraw.
- `feature-catalog` — inspect existing capabilities before adding duplicates.
- `feature-audit` — validate the catalog and check branch ID collisions.

## Resolving shared references

Shared citations in this skill are relative to this file. From this `SKILL.md`,
the shared targets are `../_conventions.md`, `../_bootstrap.md`,
`../../templates/FEATURES.md`, and `../../templates/feature-contract.md`.

- In symlink placements (e.g. under `~/.claude/skills/` or `~/.agents/skills/`),
  `../` traverses through the symlink into the install tree, so relative paths
  resolve via the OS.
- When computing paths lexically, anchor on the `realpath` of this `SKILL.md`
  first, then apply the relative path.
- In sibling-absent bare copies, fall back to locating the installed
  `feature-harness` plugin root and resolve the shared files there.
