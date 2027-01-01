---
name: feature-catalog
description: Read FEATURES.md and features/ to summarize what users can do today, inspect a specific feature's user stories and behavioral guarantees, or check deprecated and sunset capabilities. Strictly read-only. Use when asked "what features do we have?", "what can users do with X?", "what is the contract for F##?", or "is X deprecated or sunset?". Not for building features (superpowers:brainstorming), choosing next work tasks (project-next), or editing contracts (feature-refine).
arguments: [target]
argument-hint: "[F##|topic]"
allowed-tools: Read Bash
---

# feature-catalog

Read-only orientation over a repository's `FEATURES.md` functional contract.

## When to use

- *"What features do we have?"* / *"Show the feature catalog."*
- *"What can users do with configuration profiles today?"*
- *"What is the functional contract for F03?"*
- *"Was FTP sync sunset, and why?"*
- Before planning or scoping work so new changes honor existing user promises.

## Workflow

1. **Verify schema compatibility first.** Read `FEATURES.md` at the repo root
   and confirm it contains `<!-- feature-harness:schema=1 -->`.
   - If `FEATURES.md` is missing, say so in one line and point the user at
     `feature-add` to initialize the catalog—do **not** create files or run
     bootstrap.
   - If `FEATURES.md` exists without the schema marker, report that it is not
     a `feature-harness` catalog and stop without modifying it.
2. **Branch on `[target]`:**
   - **No argument (overview mode):**
     1. Parse `## Product Catalog` and `## Proposals` in `FEATURES.md`.
     2. Compute recency via `git log -1 --format=%ct -- features/<file>` for
        cataloged files (untracked files count as "now").
     3. Check dynamically whether a canonical `PROJECTS.md` exists (contains
        `<!-- project-harness:schema=1 -->` or canonical markdown-link project
        rows). If yes, scan active `[~]` project files in `projects/` for
        `- **Features:**` references so the overview can annotate which live
        features currently have active work targeting them.
     4. Present a scannable digest:
        - **Available (`[+]`) & Preview (`[~]`):** concise list (group or show
          top highlights if >12), annotating active `[~]` `P##` projects.
        - **Deprecated (`[!]`) & Recently Sunset (`[-]`):** always surfaced
          prominently with any `(→ F<MM>)` replacement so no one builds on
          retiring promises.
        - **Proposals (`[?]`):** nonbinding unshipped proposals (explicitly
          separated from live promises).
        - **Recently changed:** top 3 feature files by git commit timestamp.
   - **Specific `F##` or `<topic>` argument (inspection mode):**
     1. Locate matching `features/F<NN>-*.md` file(s) by ID or title/keyword.
     2. Read the file(s) in full and summarize strictly in **what and why**
        terms: Availability & Support (plus Audience if scoped), `### Why`,
        active `### User Stories`, `### Behavioral Guarantees`,
        `### Non-goals & Boundaries` (or noted `Not applicable`), any
        `### Retired user stories` or `### Sunset / Deprecation`, and any
        active `[~]` `P##` projects referencing it.
3. **Hand off in prose with full context.** Based on the user's follow-up,
   point at the right next skill without invoking it:
   - Record a new capability or seed existing features → `feature-add`
   - Update stories, retire a story, deprecate, sunset, or withdraw → `feature-refine F<NN>`
   - Validate catalog structure or check for implementation leakage → `feature-audit`
   - Plan implementation work against this contract → `project-add` or `project-refine`

## What this skill deliberately does not do

- Does not edit, create, or bootstrap `FEATURES.md`, `features/`, `AGENTS.md`,
  or `CLAUDE.md`.
- Does not invent or infer undocumented features from source code (use
  `feature-add --discover` for brownfield inventory).
- Does not treat `Proposals` (`[?]`) as live product guarantees.

## Red Flags

| Thought | Reality |
|---|---|
| "No FEATURES.md yet — let me scaffold it quickly" | Read-only skill. Report absence and point at `feature-add`. |
| "I found a `features/` directory with `.feature` files, I'll treat it as a catalog" | Require `<!-- feature-harness:schema=1 -->` in `FEATURES.md`. Never guess from directory names. |
| "Let me read the source code to explain how F03 works" | Features describe what users can do and why, not how code implements it. Read `features/F03-*.md`. |
| "I'll lump `[?]` proposals in with `[+]` active features" | Always separate nonbinding proposals from current product promises. |

## See also

- `../_conventions.md` — schema v1, derived glyphs, and opt-out rules.
- `feature-add` — capture a proposal, register a shipped feature, or run brownfield onboarding.
- `feature-refine` — edit a contract, retire a story, deprecate, sunset, or withdraw.
- `feature-audit` — validate catalog integrity and run advisory what/why reviews.

## Resolving shared references

Shared citations in this skill are relative to this file. From this `SKILL.md`,
the shared target is `../_conventions.md`.

- In symlink placements (e.g. under `~/.claude/skills/` or `~/.agents/skills/`),
  `../` traverses through the symlink into the install tree, so relative paths
  resolve via the OS.
- When computing paths lexically, anchor on the `realpath` of this `SKILL.md`
  first, then apply the relative path.
- In sibling-absent bare copies, fall back to locating the installed
  `feature-harness` plugin root and resolve the shared file there.
