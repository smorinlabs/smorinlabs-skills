# Bootstrap procedure (first authorized write)

Shared by `feature-add` and `feature-refine`. Runs only when the user authorizes
writing feature-contract files and the repo does not yet have a recognized
`feature-harness` catalog (`FEATURES.md` containing
`<!-- feature-harness:schema=1 -->`). Never runs during read-only
`feature-catalog`.

## Detection

Check the repo root before mutating anything:

1. Does `FEATURES.md` exist and contain `<!-- feature-harness:schema=1 -->`?
   - **Yes:** catalog is already initialized. Skip bootstrap completely.
2. Does `FEATURES.md` exist **without** `<!-- feature-harness:schema=1 -->`?
   - Stop and ask before touching it: *"Found an existing `FEATURES.md` without a
     `feature-harness` schema marker. Convert/adopt it into a `feature-harness`
     catalog, keep it separate, or abort?"* Never overwrite an unrelated file.
3. Does a `features/` directory already exist containing non-feature-harness
   files (for example Cucumber `.feature` specs or application source code)?
   - Warn the user and confirm before writing `features/F<NN>-*.md` alongside
     them (or abort if the directory belongs to another tool).

## Three-step bootstrap (every write gated on explicit confirmation)

### Step 1: Scaffold `FEATURES.md` and `features/`

Ask: *"No `feature-harness` catalog yet. Scaffold `FEATURES.md` (from
`../templates/FEATURES.md`) and `features/` at the repo root? [y/n]"*

- On `y`: copy `../templates/FEATURES.md` to `./FEATURES.md`, ensure `features/`
  exists, and stage them for the initial bootstrap commit (or fold into the
  first feature commit if the user prefers one commit).
- On `n`: stop cleanly—do not write feature files without a trunk.

### Step 2: Optional `AGENTS.md` / `CLAUDE.md` pointer block

For each of `AGENTS.md` and `CLAUDE.md` that is missing or does not contain the
literal string `feature-harness`, ask:

*"Your `<file>` does not mention `feature-harness`. Append the short pointer
block from `../templates/feature-harness-pointer.md` so future agent sessions
route feature-contract edits through these skills? [y/n]"*

- On `y`: append `../templates/feature-harness-pointer.md` (with a leading blank
  line if the file already has content; create the file if absent).
- On `n`: skip without writing.

### Step 3: Optional field preferences (`.feature-harness/feature-harness.config.json`)

Ask once (with the minimal default recommended):

*"Use the default minimal contract (`Why` + `User Stories` or `Behavioral
Guarantees`; all other sections optional), or customize unused/required fields
in `.feature-harness/feature-harness.config.json`?"*

- **Minimal defaults (Recommended):** no config file required—repos stay clean
  until custom preferences are wanted.
- **Customize:** write `.feature-harness/feature-harness.config.json` with the
  user's chosen `unused_fields` and/or `required_fields`, and commit alongside
  the scaffold using explicit paths (`git commit -m "chore(features): scaffold
  FEATURES.md catalog" -- <explicit paths>`).

## Dynamic capability checks (no stale completion markers)

Do **not** store `init_done` or `project_harness_detected` boolean flags that go
stale when `PROJECTS.md` is added later or `AGENTS.md` is edited. Detect
`FEATURES.md`, `PROJECTS.md` schema compatibility, and optional
`.feature-harness/feature-harness.config.json` dynamically on each run.
