# repo-finder

Resolves a repo name to every local copy with orientation facts — path, origin,
default branch, checkout-vs-worktree kind (worktrees labeled with their main
repo), current branch, dirty state, last-commit age, and build tooling — via a
single config-bounded command, so agents stop exploring the filesystem with
`ls`/`find` cascades. On a local miss it falls back to the user's configured
GitHub orgs over `gh` REST-first (GraphQL only as configured fallback) and
returns the exact `owner/name` plus a ready `git clone` command. The remote
tier filters server-side (one Search API call across all configured owners)
rather than listing whole orgs, pages honestly to `--limit`, detects rate
limits authoritatively via `gh api rate_limit`, and never reports a broken
lookup as a clean miss — a degraded search exits `1` ("couldn't fully
check") while `3` always means "definitively absent everywhere searched".
Ships a
single-file, zero-dependency uv Python CLI inside the skill, conforming to the
CLI Design Standard v1.4.14 (small-CLI profile, minimal tier — see the
plugin's `docs/cli-interface.md` and `CONFORMANCE.md`).

**Optional repo index.** With an `[index]` section in the config, the skill can
also find a repo by what it does. The index is a git repo with one JSON file per
repo (format: the plugin's `docs/index-format.md`). The agent reads the list with
`repo-finder index` and judges by meaning; the script refreshes the clone at most
every 10 minutes. If the index is not downloaded, the skill asks before cloning
it. Without the section, nothing changes and the index is never mentioned.

```toml
[index]
path = "~/c/repo-index"
repo = "https://github.com/example-org/repo-index.git"
auto_add_owners = ["example-org"]   # repos to add when a lookup finds a gap
```

**Triggers on:** a repo referenced by bare name whose location isn't known yet;
the agent being about to `ls`/`find`/glob directories to locate a repo; "where
is <repo>", "which repo does X", "find the repo about X", "what repos do I have", "which org owns X", "is this a worktree",
"what's the exact name to clone"; pre-`gh repo view`/`gh repo list` identity
checks.
**Arguments:** none (the skill wraps the CLI: `find <query>` / `list` / `orgs`
/ `org <name>` / `index` / `init`).

## Install

| Mode | When | How |
|---|---|---|
| Plugin (recommended) | You just want to use it | `/plugin install repo-finder@smorinlabs-skills` |
| Dev symlink | You want to tweak/iterate | `git clone https://github.com/smorinlabs/smorinlabs-skills` then `ln -s "$(pwd)/smorinlabs-skills/plugins/repo-finder/skills/repo-finder" ~/.claude/skills/repo-finder` |
| Direct copy | No marketplace access | copy `plugins/repo-finder/skills/repo-finder/` into `~/.claude/skills/` |

**Codex:** install from a terminal:

```sh
codex plugin marketplace add smorinlabs/smorinlabs-skills
codex plugin add repo-finder@smorinlabs-skills
```

For development, link the cloned skill into `~/.agents/skills` (Codex's current
skills location).

**First run:** `scripts/repo-finder init` writes a starter config to
`$XDG_CONFIG_HOME/repo-finder/repo-finder_config.toml`; fill in your scan
roots and GitHub orgs once. Without config it scans `~/c` (or `~`) to depth 3.

## Example session

> "Check CI on the difftree action repo"
> → Instead of `ls ~/c | grep diff` + `gh repo view` probes, the agent runs
> `repo-finder find difftree`, gets all three family members
> (`difftree`, `difftree-action`, `difftree-action-test`) with paths, origins,
> and default branches in ~0.5s / ~180 tokens, and proceeds directly.
