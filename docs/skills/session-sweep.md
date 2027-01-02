# session-sweep

Audit every open Rex session, window, and hosted coding-agent pane across the
machine in one deterministic read-only pass, validate findings against hard
accuracy invariants, and execute user-selected closes, cleanups, or merges by
stable window number (`#1`–`#N`).

A bundled stdlib Python helper (`scripts/session-sweep`) gathers all objective
ground truth once — Rex RPCs (`process`, `program_status`, `title`), bounded
scrollback and prompt-box unsent-draft detection, process/socket anomalies
(stuck pollers, listening preview servers, nested `herdr`/`tmux`), agent
transcript bindings via sibling `session-inventory` (filtering Antigravity
`crash_*.log` files), deduplicated git/worktree/mtime/`ls-remote` state
(including directories mined from scrollback and transcripts), batched GitHub
GraphQL PR/check/review-thread state, global read-only `brot.db` records, and
a cross-window collision graph. Lightweight semantic-only subagents judge only
meaning (supersession, mootness, optional offer vs. blocking question vs.
manual step, and dirty-file ownership) per repo cluster without ever re-running
`git`, `gh`, or `brot`, and a deterministic verifier enforces six fail-closed
accuracy guarantees (`G1`–`G6`) before anything is presented or acted on.

**Triggers on:** “sweep my sessions”, “review all sessions and windows”,
“which sessions can be closed?”, “audit all my Rex tabs”, and “clean up
finished sessions”. Not for continuously observing and approving running Rex
panes ([session-observe](session-observe.md)), single-session loose-end cleanup
([session-loose-ends](session-loose-ends.md)), read-only transcript cards
across past sessions ([session-agent-list](session-agent-list.md)), a saved
HTML dashboard ([session-map](session-map.md)), or orienting inside one
conversation ([session-recap](session-recap.md)).

**Arguments:** `[--session <label|id> ...] [--no-gh] [--no-brot]`

| Flag | Result |
|---|---|
| `--session <label\|id>` | Scope the sweep to specific Rex sessions (repeatable). |
| `--no-gh` | Skip GitHub GraphQL PR lookups (marks the GitHub probe skipped). |
| `--no-brot` | Skip global read-only `brot.db` object inspection. |

## The six buckets and six accuracy guarantees

Phase 1 is strictly read-only and classifies every open Rex window into a
globally numbered report (`#1`–`#N`):

1. **Safe to close now** — verified complete and clean (zero loose ends).
2. **Only merging left** — split mechanically into **2a Ready now** (clean,
   green `MERGEABLE` PR, 0 unresolved threads, no migration collisions) vs.
   **2b Rebase / review-fix first** (conflicts, open threads, unpushed branch,
   or migration sequencing).
3. **Only cleanup left** — work merged/closed/superseded, local worktrees,
   branches, stashes, or `brot.db` entries remain.
4. **Basically done / paused — blocked on questions** — awaiting a user choice.
5. **Blocked on manual steps** — leave open (OAuth, UI acceptance, live
   permission modals).
6. **Active / still in progress** — leave open (includes active churn alerts
   for long-running high-commit review loops).

Six deterministic guarantees prevent silent errors:

- **G1 Fail-closed `SAFE_TO_CLOSE`:** automatically downgrades any window with
  an open PR, solely-owned existing worktree, owned dirty files, live `brot.db`
  object, unpushed non-superseded commits, blocked modal, or live transcript.
- **G2 Mechanical `2a`/`2b` merge split:** code decides merge readiness, never
  LLM optimism.
- **G3 No heartbeat phantom-actives:** TUI heartbeat timestamps alone cannot
  keep a stale idle tab in Bucket 6.
- **G4 100% partition & ownership conservation:** every live window appears
  exactly once; shared worktrees and dirty primary checkouts preserve their
  surviving owner.
- **G5 Degraded-probe honesty:** unreadable transcripts or degraded GitHub
  probes forbid `SAFE_TO_CLOSE` and render `⚠` explicitly.
- **G6 Pre-action freshness lock & backups:** `check-fresh` re-verifies live
  fingerprints right before any Phase 2 mutation (halting on drifted windows),
  and `backup-dirty` writes a timestamped `.patch` before any `--force`
  worktree removal or stash drop.

## Requirements

Python 3.11 or newer on macOS or Linux runs the bundled helper using only the
standard library. Live terminal inspection uses the `rex` CLI (`--autostart=false`),
native session discovery reuses sibling `session-agent-list/scripts/session-inventory`,
GitHub PR state uses `gh`, and optional `brot` reconciliation reads
`${XDG_DATA_HOME:-~/.local/share}/brot/brot.db` in read-only mode.

## Install

| Mode | When | How |
|---|---|---|
| Plugin (recommended) | Use the complete session bundle | `/plugin install session@smorinlabs-skills` |
| Dev symlink | Iterate on an existing clone | Link both `session-sweep` and `session-agent-list` as shown below. |
| Direct copy | No marketplace access | Copy both skill directories from `plugins/session/skills/` into the tool's skills directory. |

For a new Claude Code marketplace registration:

```text
/plugin marketplace add smorinlabs/smorinlabs-skills
/plugin install session@smorinlabs-skills
```

Codex marketplace installation from a terminal:

```sh
codex plugin marketplace add smorinlabs/smorinlabs-skills
codex plugin add session@smorinlabs-skills
```

Antigravity (`agy`) plugin installation:

```sh
agy plugin install https://github.com/smorinlabs/smorinlabs-skills/tree/main/plugins/session
```

For development, start in the parent directory of your `smorinlabs-skills`
clone (clone first with `git clone https://github.com/smorinlabs/smorinlabs-skills`
if needed):

```sh
mkdir -p "$HOME/.claude/skills"
ln -s "$(pwd)/smorinlabs-skills/plugins/session/skills/session-sweep" "$HOME/.claude/skills/session-sweep"
ln -s "$(pwd)/smorinlabs-skills/plugins/session/skills/session-agent-list" "$HOME/.claude/skills/session-agent-list"
```

For Codex, Muse, OpenCode, Antigravity, or borg1, use `~/.agents/skills`
instead of `~/.claude/skills` for both placements (borg1 also loads
`~/.borg1/skills`). Direct-copy installations likewise need both skill
directories or an available `session-inventory` executable on `PATH`.

## Example session

> “Sweep all my Rex sessions and windows — analysis only first.”
> → Runs `session-sweep collect` once, fans out lightweight repo-clustered
> semantic auditors, runs `session-sweep verify --strict`, and prints the
> numbered 6-bucket tables plus Cross-Window Caveats and whole-session
> retirements. Zero changes made.
>
> “Close Bucket 1.”
> → Runs `session-sweep check-fresh` on all Bucket 1 indices, skips any
> drifted window with its diff, closes the verified windows by exact ID, and
> kills sessions that reach 0 windows.
>
> “Clean up Bucket 3 and merge Bucket 2.”
> → Re-checks freshness, saves `.patch` backups before any forced cleanup,
> removes merged worktrees/branches, and delegates Bucket 2 PRs to
> `pr-merge-flow` (parallel for independent repos, sequential where SQLite
> migrations collide).
