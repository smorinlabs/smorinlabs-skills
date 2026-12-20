# feature-refine

Interactively authors, evolves, and transitions a feature's living functional
contract in `FEATURES.md` and `features/F<NN>-<slug>.md` without ever renaming
the feature file. Supports four sub-modes—evolving stories/guarantees and
marking optional fields `Not applicable` (`--evolve`), retiring a single user
story into `### Retired user stories` (`--retire`) so historical project
references keep resolving, deprecating/sunsetting/superseding including splits
and merges (`--deprecate` / `--sunset`), and withdrawing unshipped proposals
(`--withdraw`). Enforces an Iron Law requiring explicit user confirmation
before removing or narrowing **any** existing user promise, and dispatches the
read-only `feature-researcher` subagent only for substantive independent
product questions.

**Triggers on:** "refine F##", "update user stories for F##", "retire
F##-US##", "deprecate F##", "sunset F##", "supersede F##", "withdraw F##" ·
**Arguments:** `[feature]` — target `F##`, plus optional `--evolve`,
`--retire`, `--deprecate`, `--sunset`, or `--withdraw`

## Install

| Mode | When | How |
|---|---|---|
| Plugin (recommended) | Just use it | `/plugin install feature-harness@smorinlabs-skills` |
| Dev symlink | Tweak/iterate | `git clone https://github.com/smorinlabs/smorinlabs-skills` then `ln -s "$(pwd)/smorinlabs-skills/plugins/feature-harness/skills/feature-refine" ~/.claude/skills/feature-refine` |
| Direct copy | No marketplace access | copy the full `plugins/feature-harness/` directory (preserving `skills/_conventions.md` and `agents/feature-researcher.md`) to a local folder, then `ln -s <copy>/skills/feature-refine ~/.claude/skills/feature-refine` |

**Codex:** install from a terminal:

```sh
codex plugin marketplace add smorinlabs/smorinlabs-skills
codex plugin add feature-harness@smorinlabs-skills
```

For development, link the cloned skill into `~/.agents/skills` (Codex, Muse,
OpenCode, Antigravity, and borg1 discover skills there).

## Example session

> "Retire public profile sharing (F03-US03) from F03 because it leaked settings."
> → summarizes the exact promise removal and asks for explicit confirmation,
> moves `F03-US03` into `### Retired user stories` with rationale and
> alternative (`None` or replacement story), keeps `F03` `available`, commits
> explicitly touched paths, and verifies the edited contract.
