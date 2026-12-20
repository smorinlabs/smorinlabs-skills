---
name: feature-refine
description: Evolve a feature's functional contract in FEATURES.md and features/F##-<slug>.md — authoring user stories, retiring individual stories, deprecating, sunsetting, superseding, or withdrawing proposals, with explicit confirmation before removing or narrowing any user promise. Use when asked "refine F##", "update user stories for F##", "retire F##-US##", "deprecate F##", "sunset F##", "supersede F##", or "withdraw F##". Not for adding a brand-new feature (feature-add) or scoping delivery tasks (project-refine).
arguments: [feature]
argument-hint: "[F##] [--evolve|--retire|--deprecate|--sunset|--withdraw]"
allowed-tools: Read Edit Write Bash Agent AskUserQuestion
---

# feature-refine

Interactively author, evolve, retire stories from, deprecate, sunset, supersede,
or withdraw a feature contract in `FEATURES.md` / `features/`.

## Iron Law

> **NO REMOVAL OR NARROWING OF AN EXISTING USER PROMISE WITHOUT EXPLICIT
> CONFIRMATION.** Before retiring a user story (`F##-US##`), removing or
> weakening a behavioral guarantee, tightening limits/eligibility/defaults,
> flipping `Support` to `deprecated`, flipping `Availability` to `removed`,
> rolling back a `preview`, or withdrawing a proposal, summarize the exact
> before/after promise change and wait for explicit user approval.
>
> No exceptions: not "it's just an evolve edit while staying `[+]`", not "the
> user implied sunsetting it", not "I'll update it and they can revert". Wait
> for explicit confirmation.
>
> Violating the letter of this rule is violating the spirit of it.

## When to use

- *"Refine F03"* / *"Add a user story to F03"* / *"Mark non-goals N/A on F03."*
- *"Activate F05"* / *"Promote F05 to preview"* (confirming real user availability).
- *"Retire public sharing (`F03-US03`) from F03."*
- *"Deprecate F02"* / *"Sunset F04"* / *"Supersede F02 with F08 and F09."*
- *"Withdraw proposal F06."*

## Sub-modes

Read `FEATURES.md` (verifying `<!-- feature-harness:schema=1 -->`), the target
`features/F<NN>-*.md` file, and optional `.feature-harness/feature-harness.config.json`.
Enter the matching sub-mode (if ambiguous, ask one `AskUserQuestion`):

1. **Evolve / Author (`--evolve`)** — add or clarify `### Why`, `### User Stories`
   (auto-numbering `[F<NN>-US<max+1>]` across active + retired stories),
   `### Behavioral Guarantees`, `### Non-goals & Boundaries`, `### History`, or
   optional references; or explicitly mark unused fields via
   `- **Not applicable:** <fields>` or `N/A — <reason>`.
   - **What & why discipline:** Keep internal architecture, source paths, and
     task lists out. If a detail could change internally without altering what
     consumers rely on, push back and omit it.
   - **Breaking change without removal:** If a promise changes incompatibly
     while staying `available`, record the previous promise, effective
     version/date, affected audience, and migration guidance in `### History`
     (triggers Iron Law confirmation!).
   - **Activating a proposal or preview (`proposed` → `preview`/`available`,
     `preview` → `available`):** Confirm effective availability, version/date,
     and audience (if restricted) explicitly—never infer availability solely
     from a completed `P##` project. Move the row from `## Proposals` to
     `## Product Catalog` and derive the trunk glyph from both `Availability`
     and `Support` (`[!]` if `Support: deprecated`, otherwise `[~]` for
     `preview` and `[+]` for `available`). **Do not rename the feature file.**
2. **Retire a single user story (`--retire`)** — when one capability inside an
   active feature is removed while the rest of the feature remains live:
   - Never delete or rewrite the `[F<NN>-US##]` ID in place (historical project
     references depend on it).
   - Move the story into `### Retired user stories` with: original story text,
     effective version/date, why removed, and user alternative (`F##-US##`,
     another feature, or `None`).
   - Append a concise `### History` note (optionally citing a `P##` project if
     one delivered the change).
   - Confirm via the Iron Law gate before editing.
3. **Deprecate / Sunset / Supersede (`--deprecate`, `--sunset`)** — orthogonal
   dimensions stay separate:
   - **Deprecate (`Support: deprecated`, still live):** keep `Availability` as
     `available` (or `preview`), record `Why`, effective/planned timeline (or
     indefinite legacy access), affected audience, and `User alternative` (or
     `None`). Optionally set `Superseded by: F<MM>` (or multiple IDs on a
     split) while the feature stays `[!]` live!
   - **Sunset (`Availability: removed`):** preserve the file permanently (never
     delete). Record `Why`, effective date/version, `User alternative` (permit
     `None`—never invent a replacement), and retained boundary ("what must stay
     gone"). Move/update the trunk glyph to `[-]` (keeping `*(→ F<MM>)*` if
     superseded).
   - **Feature splits & merges:** Splits permit multiple `Superseded by` IDs
     (mapping stories to new owners in `### History` / `### Retired user stories`).
     Merges permit multiple `Supersedes` IDs on the consolidated feature while
     preserving all predecessor IDs and historical meaning. Reject self-links
     and cycles.
   - Confirm exact diff via the Iron Law gate before editing.
4. **Withdraw proposal (`--withdraw`)** — for a `proposed` (never shipped)
   feature that will not be built (or a rolled-back internal experiment):
   - Set `Availability: withdrawn` (distinct from `removed` so unshipped ideas
     never fabricate sunset history). Record why it was withdrawn.
   - Keep the row in `## Proposals` with derived glyph `[/]`.
   - Confirm via the Iron Law gate before editing.

## Research dispatch (`../../agents/feature-researcher.md`)

Dispatch `feature-researcher` via `Agent` **only** for substantive, independent
product questions that require inspecting multiple docs, specs, CLI/API
surfaces, or git history (pass `Feature`, `Question`, and `Context` inline).
Never dispatch on incidental words inside user stories (e.g. *"As a user, I can
find saved profiles"* is a story, not a research command). Present returned
findings and ask before folding them into the contract.

## Applying & verifying edits

1. Update the per-feature file and, if derived section/glyph/successor changed,
   update the corresponding row in `FEATURES.md`. Never rename the file.
2. Keep optional fields optional: skip prompting for repo `unused_fields` and
   preserve any per-feature `Not applicable` / `N/A` markers.
3. Before committing, inspect `git diff -- FEATURES.md features/F<NN>-<slug>.md`
   to confirm the staged delta matches only the approved change (if concurrent
   edits altered either file after approval, stop and re-confirm before
   committing). Then commit only the explicitly edited paths:
   `git commit -m "docs(features): <verb> F<NN> — <summary>" -- FEATURES.md features/F<NN>-<slug>.md`
   (omit `FEATURES.md` if unchanged).
4. Re-read edited lines (or run `feature-audit F<NN>`) and report observed
   state.

## What this skill deliberately does not do

- Does not create brand-new feature IDs (point at `feature-add`, except when
  a split requires first registering new successor IDs via `feature-add`).
- Does not edit `PROJECTS.md` or `projects/` files (point at `project-refine`
  with the exact `Features:` line to add or update).
- Does not force filling optional sections when the feature is simple.

## Red Flags

| Thought | Reality |
|---|---|
| "I'm just deleting one guarantee while keeping `[+]` — no confirmation needed" | Iron Law covers ANY removal or narrowing of a user promise, even without a glyph change. |
| "I'll delete `F03-US03` from `### User Stories` to keep the list clean" | Move it to `### Retired user stories`. Deleting breaks historical project references. |
| "P21 is marked `[x]` so I'll flip F03 to `available` automatically" | Project completion ≠ product availability. Confirm effective user availability first. |
| "This unshipped proposal was rejected — I'll mark it `removed` (sunset)" | Use `Availability: withdrawn` (`[/]`) under `## Proposals`. Never fabricate sunset history. |
| "User wrote 'find profiles' in a story — I'll dispatch `feature-researcher`" | Dispatch only for substantive research questions, never incidental story verbs. |
| "The title changed — I'll rename `features/F03-old.md` to match" | Never rename feature files; stable paths preserve inbound references. |

## See also

- `../_conventions.md` — schema v1, orthogonal dimensions, opt-outs, and story retirement rules.
- `../../agents/feature-researcher.md` — read-only what-and-why research subagent.
- `feature-add` — register new features or run brownfield discovery.
- `feature-catalog` — inspect related features before modifying contracts.
- `feature-audit` — validate the updated contract and check cross-references.

## Resolving shared references

Shared citations in this skill are relative to this file. From this `SKILL.md`,
the shared targets are `../_conventions.md` and
`../../agents/feature-researcher.md`.

- In symlink placements (e.g. under `~/.claude/skills/` or `~/.agents/skills/`),
  `../` traverses through the symlink into the install tree, so relative paths
  resolve via the OS.
- When computing paths lexically, anchor on the `realpath` of this `SKILL.md`
  first, then apply the relative path.
- In sibling-absent bare copies, fall back to locating the installed
  `feature-harness` plugin root and resolve the shared files there.
