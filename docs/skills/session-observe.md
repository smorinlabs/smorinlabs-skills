# session-observe

Continuously observe already-running coding-agent panes in Rex (`agy`, `claude`,
`codex`, `muse`, and `borg1`), unblock routine permission prompts and obvious
in-scope defaults with pre-send verification, print exact approval receipts and
objective completion evidence in chat, and stop automatically once all watched
work is verified complete and cleaned up.

By default, `session-observe` watches every sibling window in the caller's
current Rex session (excluding the observer's own block and enrolling newly
added tabs), or accepts a specific subset (`--window`, `--session`), all open
Rex sessions (`--all`), or cross-session discovery of currently blocked windows
(`--discover-pending`). All state lives in a private (`0700`/`0600`) scratch
file outside any git repository, and subprocesses anchor safely outside watched
worktrees so worktree cleanup never strands the observer.

**Design highlights (`O1`–`O6` accuracy guarantees):**
- **Pre-send fingerprint lock & verified cursor (`O1`):** `approve` re-captures
  the live pane right before sending input, aborts on fingerprint drift
  (`DRIFTED`, exit `3`), hard-refuses `Persist to settings.json` or denial
  lines, confirms the cursor landed on the exact target option after any
  navigation key before sending `enter`, and re-captures afterward to verify
  the prompt cleared.
- **Hybrid approval policy + verified PR/merge gate (`O2`):** Approves shell
  commands with **Option 1** (one-time) so broad prefixes (`python3`, `cd`,
  `gh`) can never silently bypass safety guardrails, while selecting **Option 2**
  (conversation-scoped, never settings persistence) for narrow non-shell
  bookkeeping tools (`tool:update_steps`, `tool:manage_task`, `tool:schedule`).
  Automatically selects single safe `(Recommended)` routine defaults and holds
  open-ended questions, destructive commands (`rm -rf`, `git reset --hard`,
  `git push --force`, `git worktree remove --force`, `git branch -D`), and auth
  errors. PR creation, merge, and cleanup prompts are held by default unless
  instructed (`--allow-merge`), and `gh pr merge` still requires verified live
  GitHub PR readiness (non-draft, `MERGEABLE`, zero failing/pending checks,
  zero unresolved threads, clean matching head).
- **Fail-closed "Work Completed" stop gate (`O3`):** Never stops merely because
  a pane sits at `>`. Verifies live Rex process/status, real transcript quiet
  duration (via sibling `session-inventory`, immune to stale TUI heartbeats),
  git worktree/branch/dirty/ahead state, batched GitHub GraphQL PR state
  (`OPEN` vs `MERGED`), and read-only `brot.db` records before marking a window
  `WORK_COMPLETE`.
- **Self-isolation & CWD hazard protection (`O4`):** Tracks panes by immutable
  `session_id|block_id`, excludes caller blocks via `REX_BLOCK` and
  `rex whoami --json`, and warns if the observer's own CWD sits inside a
  watched linked worktree.
- **Degraded-probe honesty (`O5`):** Failed or degraded `rex`, transcript, or
  GitHub probes return `DEGRADED` and forbid marking a window done.
- **Mandatory chat receipts & evidence reports (`O6`):** Every approval prints
  the exact Rex session, Rex window, requested command/prompt, selected option,
  and verified-cleared status; every finished window prints why it is done and
  the exact objective evidence backing that verdict.

**Triggers on:** "observe this session", "watch these Rex tabs", "monitor these
windows and approve permissions", "keep these agents unblocked", or "session
observer". NOT one-shot fleet audits and batch close/cleanup (`session-sweep`),
not spinning off a new worktree tab with kickoff watch (`session-spinoff`), not
serial multi-link pipelines (`session-chain`), and not routing human questions
to Dex (`dex-orchestrate`).

**Arguments:** `[--session <label|id> ...] [--window <label|id> ...] [--all]
[--discover-pending] [--option-mode hybrid|option1|option2] [--allow-merge]
[--monitor-only] [--stop-mode work_completed|stop_on_idle|until_closed]
[--interval <secs>] [--idle-timeout <mins>]`

| Flag | Effect |
|---|---|
| `--session <label\|id>` | Target specific Rex session(s) instead of current `$REX_SESSION` (repeatable) |
| `--window <label\|id>` | Target a specific subset of Rex window(s) (repeatable; disables auto-enrolling other tabs) |
| `--all` | Watch all open Rex sessions on the server (excluding caller block) |
| `--discover-pending` | Also scan other Rex sessions for currently blocked windows and add them to the watch set |
| `--option-mode hybrid\|option1\|option2` | Approval scope: `hybrid` (default — Option 1 for shell commands, Option 2 conversation-scoped for narrow bookkeeping tools), `option1` (one-time everywhere), or `option2` (conversation-scoped everywhere; Option 3 settings persistence always forbidden) |
| `--allow-merge` | Authorize in-scope PR creation, verified `gh pr merge`, and non-force post-merge cleanup approvals |
| `--monitor-only` | Strictly read-only: never send keystrokes; surface every blocker to the user |
| `--stop-mode work_completed\|stop_on_idle\|until_closed` | Completion gate: `work_completed` (default — PR merged & cleaned up), `stop_on_idle` (clean idle + quiet transcript), or `until_closed` (stay watching until tabs close) |
| `--interval <secs>` | Base polling interval in seconds (default `30`) |
| `--idle-timeout <mins>` | Optional inactivity ceiling in minutes (`0` = disabled) |

**Requires:** Rex with the `rex` CLI, `git`, Python ≥ 3.11, and optionally `gh`
(for GitHub PR verification). Reuses sibling `session-agent-list`
(`session-inventory`) automatically when installed, and degrades cleanly if
copied standalone.

## Install

| Mode | When | How |
|---|---|---|
| Plugin (recommended) | You just want to use it | `/plugin install session@smorinlabs-skills` |
| Dev symlink | You want to tweak/iterate | `git clone https://github.com/smorinlabs/smorinlabs-skills` then `ln -s "$(pwd)/smorinlabs-skills/plugins/session/skills/session-observe" ~/.claude/skills/session-observe` |
| Direct copy | No marketplace access | copy `plugins/session/skills/session-observe/` into `~/.claude/skills/` |

**Codex:** install from a terminal:

```sh
codex plugin marketplace add smorinlabs/smorinlabs-skills
codex plugin add session@smorinlabs-skills
```

**Antigravity (`agy`):** install the `session` plugin directly:

```sh
agy plugin install https://github.com/smorinlabs/smorinlabs-skills/tree/main/plugins/session
```

For development, link the cloned skill into `~/.agents/skills` (shared by
Codex, Muse, OpenCode, Antigravity, and borg1; borg1 also loads
`~/.borg1/skills`).

## Example session

> "Observe this session and approve PR merges if they're ready."
> → `session-observe resolve` enrolls all sibling windows in the current Rex
> session (excluding the observer's own block) and checks for CWD-in-worktree
> hazards. Every 30 seconds, `scan` classifies each pane: it approves routine
> shell commands with Option 1, approves `tool:update_steps` with Option 2
> (conversation-scoped), checks live GitHub PR readiness before approving
> `gh pr merge 42`, and prints a receipt naming the session, window, command,
> and selected option for every approval. Open-ended design questions are held
> and surfaced once without spamming. As each window merges its PR and removes
> its linked worktree, `O3` verifies the merged PR, clean git state, removed
> worktree, and `brot.db`, prints the completion rationale and objective
> evidence in chat, and automatically stops monitoring once all watched windows
> are verified complete.
