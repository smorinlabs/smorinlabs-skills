# repo-index-update

Maintains the optional repo index that [`repo-finder`](repo-finder.md) searches,
so that an agent can find a repo by what it does. The agent drafts a one-line
summary and topics from each README; the script reads GitHub facts, validates the
entry, and pushes one commit to the index repo.

- **Safe for parallel use:** every change is made in a temporary worktree from the
  latest index and pushed without force. If another update gets in first, it
  starts again, at most three times. Uncommitted work in your clone is not touched.
- **Your text stays yours:** entries you approve are marked `reviewed` and locked.
- **Private stays private:** facts about a private repo are refused unless the
  index repo is confirmed to be private.

**Triggers on:** "add this repo to the index", "update the repo index", "what is
missing from the repo index", "review index drafts"; a `repo-finder` result marked
`not indexed (auto-add)`.
**Arguments:** none (the skill wraps the CLI: `facts` / `add` / `edit` / `review`
/ `check` / `refresh`).

## Set up an index

1. Create a GitHub repo, private if it will list private repos, containing
   `index.json` with `{"schema_version": 1}`. The entry format is in the plugin's
   `docs/index-format.md`.
2. Add the `[index]` section to `repo-finder_config.toml`:

   ```toml
   [index]
   path = "~/c/repo-index"
   repo = "https://github.com/example-org/repo-index.git"
   auto_add_owners = ["example-org"]   # added without asking when a lookup finds a gap
   ```

3. Clone the repo to `path`. You need permission to push to its default branch; if
   a rule requires pull requests, the script reports the rejection and stops.

## Install

| Mode | When | How |
|---|---|---|
| Plugin (recommended) | You just want to use it | `/plugin install repo-finder@smorinlabs-skills` installs both skills |
| Dev symlink | You want to tweak/iterate | `git clone https://github.com/smorinlabs/smorinlabs-skills` then `ln -s "$(pwd)/smorinlabs-skills/plugins/repo-finder/skills/repo-index-update" ~/.claude/skills/repo-index-update` |
| Direct copy | No marketplace access | copy `plugins/repo-finder/skills/repo-index-update/` into `~/.claude/skills/` |

**Codex:** install from a terminal:

```sh
codex plugin marketplace add smorinlabs/smorinlabs-skills
codex plugin add repo-finder@smorinlabs-skills
```

## Example session

> "Where is the photo sorting repo?"
> → `repo-finder` finds `example-org/photo-sorter` on GitHub but not in the index.
> The agent answers, reads the facts, adds an entry, and says: "I also added
> `photo-sorter` to the repo index."
