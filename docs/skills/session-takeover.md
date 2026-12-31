# session-takeover

Continues an earlier session's work in the current one. Use it when the other
session ran out of quota, when you lost track of it, or when you want to find an
old session and carry on. The old session does not have to write anything, and
it can belong to a different tool: Codex can take over a Claude Code session.

1. **Find.** In Rex, it looks at the other panes in the current Rex session,
   then other Rex sessions, then saved sessions. Outside Rex it searches only
   saved sessions. You can override either default.
2. **Confirm.** It always asks before taking over, even when only one matches.
3. **Reconstruct.** It reads your requests, the last replies, and unfinished
   steps, checks them against git and open PRs, and shows a short summary.
4. **Tell the old session.** In Rex, it sends a "Session moved" note that says
   where the work went and not to continue. It sends nothing while the old agent
   is working or showing a prompt.
5. **Continue** from the next step. Approvals from the old session do not carry over.
6. **Close.** It asks before closing the old tab. The transcript, branches, and
   worktrees stay.

**Arguments:** `[query] [--rex | --no-rex] [--session <label|id>]
[--window <label|id>] [--tool <claude|codex|muse|opencode|agy|borg1>]`

| Argument | Meaning |
|---|---|
| `query` | Words from the topic, folder, or tab. If no saved title matches, the newest 60 transcripts are searched for the phrase. |
| `--rex` | Search Rex even when this session is not in Rex. |
| `--no-rex` | Search only saved sessions, even in Rex. |
| `--session`, `--window` | Look only in this Rex session or tab. |
| `--tool` | Only sessions of this tool. |

You can say the same things in plain words, such as "look in Rex" or "the Codex one".

**Triggers on:** "take over that session", "continue the work from the other
session", "my other session hit its limit, pick it up here". NOT listing sessions
([session-agent-list](session-agent-list.md)), writing a brief
([session-handoff](session-handoff.md)), or moving the same conversation
([session-move](session-move.md)).

**Limits:**

- Muse and OpenCode transcripts are read through each tool's export command.
- In Muse, Antigravity, and borg1 it cannot tell whether someone typed after the
  notice, so it asks you again before closing the tab.
- An OpenCode tab in Rex cannot be messaged or closed. Its saved session can
  still be taken over.
- A Rex pane on another computer cannot be taken over.
- When you run it from Muse, the current session can appear in the saved list,
  because Muse does not tell the skill its own session ID.

**Requires:** `uv` or Python 3.11+, and the other skills of the session plugin.
The Rex steps need the `rex` CLI.

## Install

| Mode | When | How |
|---|---|---|
| Plugin (recommended) | You just want to use it | `/plugin install session@smorinlabs-skills` |
| Dev symlink | You want to tweak/iterate | `git clone https://github.com/smorinlabs/smorinlabs-skills` then `ln -s "$(pwd)/smorinlabs-skills/plugins/session/skills/session-takeover" ~/.claude/skills/session-takeover` |
| Direct copy | No marketplace access | copy every folder in `plugins/session/skills/` into `~/.claude/skills/` |

**Codex:** install from a terminal:

```sh
codex plugin marketplace add smorinlabs/smorinlabs-skills
codex plugin add session@smorinlabs-skills
```

**Antigravity (`agy`):** install the `session` plugin directly:

```sh
agy plugin install https://github.com/smorinlabs/smorinlabs-skills/tree/main/plugins/session
```

For development, link the cloned skill into `~/.agents/skills` (Codex's current
skills location). **Muse, OpenCode, Antigravity, and borg1** also load skills from
`~/.agents/skills`, so the same dev symlink serves them (borg1 also loads
`~/.borg1/skills`).

## Example session

> Your Claude Code tab stops at its usage limit halfway through a login fix. In
> a Codex tab beside it, you say "take over the other tab".
> → The skill finds one other agent here, "Login redirect fix", and asks whether
> to take it over. It reports that the fix is committed but two tests still fail,
> sends the old tab the "Session moved" note, and continues with the tests. Then
> it asks whether to close the old tab.
