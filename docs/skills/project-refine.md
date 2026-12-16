# project-refine

Walks the user through refining an existing project via one of three
sub-modes chosen by its current trunk status — refining notes/references
(any status), scoping an idea up to ready (`[?]` → `[ ]`, filling
References/Scope/Open-questions, and reading linked `FEATURES.md` /
`features/F##-*.md` contracts when a schema-marked `feature-harness` catalog
exists), or decomposing a ready/in-progress project into numbered tasks
(`T##`/`TS##`, TDD-biased to start with a test stub, plus an optional closing
contract-review task when the project declares a feature change via plain-text
`**Features:**` references). Every question is asked one at a time, and promotion from idea to
ready always requires an explicit `[y/n]` confirmation — the skill never
flips the trunk glyph on inference alone. When the user uses verbs like
"find"/"look up"/"research"/"investigate", it proactively dispatches
`project-researcher` subagents in parallel and folds the findings into
References or Open questions.

**Triggers on:** "flesh out P##", "scope P##", "promote P##", "add tasks to
P##", "decompose P##", "refine the references on P##" · **Arguments:**
`[project]` — the `P##` to refine (e.g. `project-refine P33`)

## Install

| Mode | When | How |
|---|---|---|
| Plugin (recommended) | Just use it | `/plugin install project-harness@smorinlabs-skills` |
| Dev symlink | Tweak/iterate | `git clone https://github.com/smorinlabs/smorinlabs-skills` then `ln -s "$(pwd)/smorinlabs-skills/plugins/project-harness/skills/project-refine" ~/.claude/skills/project-refine` |
| Direct copy | No marketplace access | copy `plugins/project-harness/skills/project-refine/` into `~/.claude/skills/` |

**Codex:** install from a terminal:

```sh
codex plugin marketplace add smorinlabs/smorinlabs-skills
codex plugin add project-harness@smorinlabs-skills
```

For development, link the cloned skill into `~/.agents/skills` (Codex's current
skills location).

## Example session

> "Scope P33"
> → since P33 is `[?]`, enters scope mode: runs the references-block
> helper first (searching plans/specs/git for candidates), then asks about
> Scope and Open questions one at a time, then summarizes and asks
> "Promote P33 to [ ]? [y/n]" — on `y`, renames the file, flips the trunk
> glyph, and commits both in one go.
