# session-spinoff

The launcher of the session suite. An idea comes up mid-session — a bug in
another repo, a feature worth building, something that needs fixing — and you
don't want it to derail what you're doing or fill your context window.
`session-spinoff` writes a self-contained brief for that idea (using
`session-handoff`'s content contract, scoped to the new idea), finds the target
repo (`repo-finder`), creates a worktree from `origin/<default-branch>`, and
launches a fresh Claude Code, Codex, Muse, Antigravity (`agy -i`), or borg1
(`borg1 -i`) agent in a Rex tab with the brief as its first prompt. Your current
session is never modified.

## Launch choices

The skill groups four questions in one dialog when the host supports it.
You can answer individual questions in advance with flags. If the host
cannot show a dialog, the skill asks the remaining questions in plain text
and waits for your answers before preparing the launch.

1. **Rex session.** Pick an existing session or **New session**. The skill
   ranks the top three using tab directories, recent agent activity in the
   repository or its worktrees, and session labels. For a new session, you
   confirm or edit the proposed `<type>-<topic>` name afterward.
2. **Agent.** The skill recommends the current agent when it can identify it.
3. **Launch directory.** Confirm where the agent starts. The usual choice is
   the worktree root. A package directory or a parent folder may fit better.
4. **Permissions.** Choose how the new agent handles tool approvals and
   workspace trust. An explicit request such as “use standard permissions”
   answers this question just like a flag.

| Choice | Equivalent flag | Effect for this launch |
|---|---|---|
| **Standard (Recommended)** | `--no-yolo` | Keep normal approvals and sandbox settings. Add no workspace trust flags. |
| **Trust workspace** | `--trust` | Trust the launch directory and worktree where supported. Keep normal tool permissions. |
| **YOLO** | `--yolo` | Include workspace trust. Bypass approvals and sandbox on Claude Code, Codex and Muse. Antigravity auto-approves tool requests. borg1 bypasses approval prompts and honors explicit denials. |

**Startup monitoring is separate.** In all three modes, the original session
verifies the launch, reports the selected mode, and watches the new Rex pane
for 5–10 minutes. By default it can approve early trust and tool prompts,
even with **Standard**. Use `--no-yolo --monitor-only` to keep normal agent
permissions and leave startup prompts to you. Use `--no-monitor` to skip the
watch, or `--monitor-for 1h` or `--monitor-until-done` to extend it. The longer
watches run in the background where the host supports it, and work with
`--monitor-only`. Claude Code has no per-run
workspace trust flag, so you may still see its trust dialog.

The agent runs inside your login shell, so quitting it leaves the tab open
at a normal shell prompt. The skill finishes with a kickoff
summary and offers to run the `rex -C <client> do session.select …` command
that jumps the Rex app to the new tab. The jump needs Rex's Remote Control
setting; the skill never changes it.

Deterministic steps — the argument gate, the snapshot, building the commands,
and bounded Rex pane watching (`watch`) — run through the bundled stdlib
`scripts/spinoff-plan` helper.

**Triggers on:** "spin this off", "launch this in Rex", "start a new session
for this in <repo>", "open a new agent for that bug", or any ask to work a side
idea in its own session. NOT continuing the current work elsewhere
(`session-handoff`), not forking this conversation (`agent-fork`), not moving a
running conversation to another Rex session (`session-move`), and not sequencing
a multi-link chain of projects or stages (`session-chain`).

**Arguments:** `[idea] [--new | --session <label|id>] [--name <session-name>]
[--repo <name|path>] [--claude | --codex | --muse | --agy | --borg1] [--no-yolo | --yolo] [--trust]
[--no-monitor | --monitor-for <30m|1h> | --monitor-until-done] [--monitor-only] [--dry-run]`

| Argument | Skips |
|---|---|
| `idea` | Inferring the idea from the conversation |
| `--new` | The placement question; always creates a new Rex session |
| `--session <label\|id>` | The placement question; adds a tab to that session |
| `--name <session-name>` | The name confirmation; implies `--new` |
| `--repo <name\|path>` | Inferring the target repo |
| `--claude` / `--codex` / `--muse` / `--agy` / `--borg1` | The agent question |
| `--no-yolo` | The permissions question. Selects Standard. |
| `--trust` | The permissions question. Selects Trust workspace, including when paired with `--no-yolo`. |
| `--yolo` | The permissions question. Selects YOLO and implies `--trust`. |
| `--monitor-only` | Auto-clearing kickoff trust and permission prompts; monitors and surfaces blockers instead |
| `--no-monitor` | The startup watch. Still confirms that the agent started in the right folder. Cannot be combined with the other monitoring flags. |
| `--monitor-for <duration>` | The 5–10 minute limit. Watches for the time given, such as `30m` or `1h`, counted from launch. |
| `--monitor-until-done` | The time limit. Watches until the work is verified complete, the agent exits, or its tab closes. |
| `--dry-run` | Worktree creation and launch. Prints the brief, permission mode and commands. |

Per-agent mapping for `--yolo` and `--trust` (never mutates global agent config files):

| Agent | `--yolo` (implies `--trust`) | `--trust` only |
|---|---|---|
| `claude` | `--dangerously-skip-permissions` + `--settings '{"sandbox":{"enabled":false}}'` | *(no interactive CLI flag — kickoff watch handles it)* |
| `codex` | `--dangerously-bypass-approvals-and-sandbox` + `-c 'projects={"<dir>"={trust_level="trusted"}}'` | `-c 'projects={"<dir>"={trust_level="trusted"}}'` |
| `muse` | `--yolo` *(includes workspace trust for the run)* | `--trust-workspace` |
| `agy` | `--dangerously-skip-permissions` *(auto-approves tool permissions; separate from `enableTerminalSandbox` and denylist)* + `--settings '{"trustedWorkspaces":[...]}'` | `--settings '{"trustedWorkspaces":[...]}'` |
| `borg1` | `--dangerously-skip-permissions` *(auto-approves `PreToolUse` `ask` prompts and implies `--trust`; explicit `deny` hooks still apply)* | `--trust` |

The skill rejects `--yolo` with `--no-yolo`, `--new` or `--name` with
`--session`, and multiple agent flags. Put a bare `--` before an idea that
mentions a flag literally. For example, `-- document --yolo` still asks about
permissions.

**Requires:** Rex with the `rex` CLI, `git`, `uv`, and the
agent CLI you launch (`claude`, `codex`, `muse`, `agy`, or `borg1`).

If Brot is already available, a brief about shared Git artifacts can include
local ownership hints. Launch needs no setup, registration or acknowledgement.
The worker can rediscover the objects even when hooks missed the launch.
The prompt also explains how to report completion without running another
skill, including when the worker can only provide a written handoff.

## Install

| Mode | When | How |
|---|---|---|
| Plugin (recommended) | You just want to use it | `/plugin install session@smorinlabs-skills` |
| Dev symlink | You want to tweak/iterate | `git clone https://github.com/smorinlabs/smorinlabs-skills` then `ln -s "$(pwd)/smorinlabs-skills/plugins/session/skills/session-spinoff" ~/.claude/skills/session-spinoff` |
| Direct copy | No marketplace access | copy `plugins/session/skills/session-spinoff/` into `~/.claude/skills/` |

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

> Working in `smorin-skills`, you notice `repo-finder` reports a worktree as a
> plain checkout. "Spin this off into the repo-finder repo."
> → The skill writes a brief quoting the misreport and the path that triggered
> it and resolves `smorinlabs-skills`. In the launch dialog you pick
> **New session**, **Claude Code**, the worktree root and **Standard**.
> You confirm the proposed name `fix-repo-finder-worktrees`. The skill
> creates `../smorinlabs-skills-repo-finder-worktrees` on
> `fix/repo-finder-worktrees` from `origin/main`, starts `claude` there with
> the brief, prints the receipt and the jump command, and offers to switch the
> Rex app to the new tab.
