# feature-catalog

Reads `FEATURES.md` (requiring `<!-- feature-harness:schema=1 -->`) and
`features/` to present a strictly read-only summary of a product's living
functional contract: available and preview capabilities, deprecated and sunset
features (with replacement pointers), clearly separated nonbinding proposals,
recently changed contracts (via git commit timestamps), and—when a canonical
`PROJECTS.md` is present—any active `[~]` projects targeting those features.
Passing a feature ID or topic inspects that feature's `Why`, `User Stories`,
`Behavioral Guarantees`, `Non-goals & Boundaries` (or `Not applicable`), and
any retired stories or sunset rationale without ever modifying files.

**Triggers on:** "what features do we have?", "what can users do with X?",
"what is the contract for F##?", "is X deprecated or sunset?" ·
**Arguments:** `[target]` — optional `F##` ID or topic keyword to inspect in
detail

## Install

| Mode | When | How |
|---|---|---|
| Plugin (recommended) | Just use it | `/plugin install feature-harness@smorinlabs-skills` |
| Dev symlink | Tweak/iterate | `git clone https://github.com/smorinlabs/smorinlabs-skills` then `ln -s "$(pwd)/smorinlabs-skills/plugins/feature-harness/skills/feature-catalog" ~/.claude/skills/feature-catalog` |
| Direct copy | No marketplace access | copy the full `plugins/feature-harness/` directory (preserving `skills/_conventions.md`) to a local folder, then `ln -s <copy>/skills/feature-catalog ~/.claude/skills/feature-catalog` |

**Codex:** install from a terminal:

```sh
codex plugin marketplace add smorinlabs/smorinlabs-skills
codex plugin add feature-harness@smorinlabs-skills
```

For development, link the cloned skill into `~/.agents/skills` (Codex, Muse,
OpenCode, Antigravity, and borg1 discover skills there).

## Example session

> "What can users do with configuration profiles today?"
> → verifies `<!-- feature-harness:schema=1 -->` in `FEATURES.md`, reads
> `features/F03-configuration-profiles.md` read-only, and summarizes its
> availability (`available`), `Why`, active user stories (`F03-US01`–`F03-US02`),
> behavioral guarantees, retired stories (`F03-US03`), and any active `[~]`
> projects referencing `F03`, then hands off in prose to `feature-refine F03`
> if edits are wanted.
