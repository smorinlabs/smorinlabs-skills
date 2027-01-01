# using-project-harness

Bootstraps the project-harness bundle on first use in a repo — scaffolding
a `PROJECTS.md` trunk if missing, adding a pointer block to
`AGENTS.md`/`CLAUDE.md`, asking once which planning system is in use, and
nudging toward the references-block convention — then routes every
subsequent project-state change (capture, orient, refine, audit) to the
right one of the other four skills. It never edits `PROJECTS.md` or
`projects/` itself; hand-edits bypass the discipline that keeps the trunk
reliable, so this skill insists on routing through the sibling skills
instead. Its “project” trigger means tracked work: VM/Lima/sandbox execution
environment setup and repositories to run inside a guest route to the
`sandbox-*` workflow rather than this bundle. Those skills come from a separate
sandbox plugin and are not shipped by project-harness. When a repo also tracks
product functional contracts in `FEATURES.md` (`feature-harness` plugin), this
bundle points to `feature-catalog`, `feature-add`, and `feature-refine` in
prose and supports plain-text typed `**Features:**` references (slot 10 after
`Prior art`).

**Triggers on:** mentions of a project, plan, roadmap, milestone, or
backlog; starting a session in a repo with project-management state;
before editing PROJECTS.md or projects/ by hand; "set up project-harness",
"init project-harness". **Does not trigger on:** creating or controlling a
Lima/VM sandbox, installing guest agents, choosing guest repositories, or
launching a sandbox goal. · **Arguments:** none

## Install

| Mode | When | How |
|---|---|---|
| Plugin (recommended) | Just use it | `/plugin install project-harness@smorinlabs-skills` |
| Dev symlink | Tweak/iterate | `git clone https://github.com/smorinlabs/smorinlabs-skills` then `ln -s "$(pwd)/smorinlabs-skills/plugins/project-harness/skills/using-project-harness" ~/.claude/skills/using-project-harness` |
| Direct copy | No marketplace access | copy `plugins/project-harness/skills/using-project-harness/` into `~/.claude/skills/` |

**Codex:** install from a terminal:

```sh
codex plugin marketplace add smorinlabs/smorinlabs-skills
codex plugin add project-harness@smorinlabs-skills
```

For development, link the cloned skill and each sibling skill in
`plugins/project-harness/skills/` into `~/.agents/skills` (Codex's current
skills location).

## Example session

> "Let's start tracking projects in this repo"
> → runs the four-step bootstrap (scaffolds `PROJECTS.md` from the
> template, offers to add the pointer block to `CLAUDE.md`, asks once
> whether the user uses Superpowers / another system / none, and points at
> the references-block format), then routes: "what's next?" →
> `project-next`, "add an idea" → `project-add`, and so on.

> "Set up a Lima VM for this application project"
> → does not bootstrap project-harness. It routes VM lifecycle to
> `sandbox-lima`, guest agents/auth to `sandbox-prepare`, and the repositories
> and goal to `sandbox-project` when that separate sandbox plugin is installed.
> Project-harness becomes relevant only if the user separately wants that work
> recorded in PROJECTS.md.
