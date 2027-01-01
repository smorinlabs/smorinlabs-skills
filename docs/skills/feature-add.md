# feature-add

Records product features in `FEATURES.md` and stable `features/F<NN>-<slug>.md`
files focused strictly on **what** users can do and **why** each capability
exists—never internal implementation details. Supports capturing a nonbinding
proposal (`proposed`), directly registering an already-shipped capability
(`--available` / `--preview`), or bulk-seeding a brownfield product catalog
(`--discover`) from user-facing docs, CLI help, and UI surfaces in one
confirmable batch commit. Handles first-write bootstrap (gated on explicit
confirmation) when a repo does not yet have a `feature-harness` catalog, keeps
optional sections optional, and honors explicit `Not applicable` / `N/A`
opt-outs.

**Triggers on:** "record this feature in FEATURES.md", "add a feature for X",
"document existing features", "start tracking features here" ·
**Arguments:** `[seed]` — optional seed title, plus `--available`, `--preview`,
or `--discover`

## Install

| Mode | When | How |
|---|---|---|
| Plugin (recommended) | Just use it | `/plugin install feature-harness@smorinlabs-skills` |
| Dev symlink | Tweak/iterate | `git clone https://github.com/smorinlabs/smorinlabs-skills` then `ln -s "$(pwd)/smorinlabs-skills/plugins/feature-harness/skills/feature-add" ~/.claude/skills/feature-add` |
| Direct copy | No marketplace access | copy the full `plugins/feature-harness/` directory (preserving `skills/_conventions.md`, `skills/_bootstrap.md`, and `templates/`) to a local folder, then `ln -s <copy>/skills/feature-add ~/.claude/skills/feature-add` |

**Codex:** install from a terminal:

```sh
codex plugin marketplace add smorinlabs/smorinlabs-skills
codex plugin add feature-harness@smorinlabs-skills
```

For development, link the cloned skill into `~/.agents/skills` (Codex, Muse,
OpenCode, Antigravity, and borg1 discover skills there).

## Example session

> "Record a simple dark-mode toggle in FEATURES.md as already available — no need for non-goals or guarantees."
> → confirms missing details only, writes `features/F01-dark-mode.md` with
> `Availability: available (documented as of 2026-12-15)`, `Not applicable:
> non-goals, behavioral-guarantees`, `### Why`, and `### User Stories`, appends
> the `[+]` row under `## Product Catalog` in `FEATURES.md`, and commits only
> those two explicit paths.
