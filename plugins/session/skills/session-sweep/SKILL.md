---
name: session-sweep
description: 'Audit all open Rex sessions, windows, and hosted coding-agent panes across the machine into a verified, globally numbered 6-bucket action report (safe to close, ready to merge vs rebase/review-fix, only cleanup left, blocked on questions, blocked on manual steps, active), then execute user-selected closes, cleanups, or merges by number. Use when the user says "sweep my sessions", "review all sessions and windows", "which sessions can be closed?", "audit all my Rex tabs", or "clean up finished sessions". Not for continuously observing and approving running Rex panes (session-observe), single-session loose-end cleanup (session-loose-ends), read-only transcript cards across past sessions (session-agent-list), a saved HTML project/session dashboard (session-map), or orienting inside one conversation (session-recap).'
argument-hint: "[--session <label|id> ...] [--no-gh] [--no-brot]"
allowed-tools: Bash, Read, Write, Agent, Skill, AskUserQuestion
---

# session-sweep

Audit every open Rex session, window, and hosted agent pane in one deterministic pass, verify findings against hard fail-closed invariants, and execute user-selected closes, cleanups, or merges by stable window number.

> **COLLECT ONCE, VERIFY MECHANICALLY, NEVER ACT ON STALE OR UNVERIFIED STATE.**
> Phase 1 is strictly read-only: no window closes, no worktree or branch deletions,
> no PR merges, and no input sent to any pane. Subagents judge semantics only from
> pre-collected Evidence Packets — they never duplicate git, GitHub, or `brot`
> checks — and Phase 2 refuses to touch any window whose live fingerprint drifted
> since verification.
>
> No exceptions: not "the tab says done", not "the PR looked merged earlier", not
> "just this one quick `git worktree remove` without checking freshness".
>
> Violating the letter of this rule is violating the spirit of it.

## Workflow

Resolve the bundled helper once (see *Resolving shared references* below) and set a per-run scratch directory `$SWEEP_DIR` outside any repository.

### Phase 1 — Read-only fleet audit (default)

1. **Collect objective ground truth once.** Run the bundled [session-sweep](scripts/session-sweep) collector:
   ```sh
   "$SWEEP_CLI" collect --out-dir "$SWEEP_DIR"
   ```
   Pass any user-supplied `--session`, `--no-gh`, or `--no-brot` flags through. This captures Rex sessions/windows/blocks, block RPCs (`process`, `program_status`, `title`), bounded scrollback + prompt-box draft detection, `ps`/`lsof` anomalies (stuck pollers, listening servers, nested `herdr`/`tmux`), agent transcript bindings via sibling `session-inventory` (filtering Antigravity `crash_*.log` files), deduplicated git/worktree/mtime/ls-remote facts (including paths mined from scrollback and transcripts), batched GitHub GraphQL PR/check/thread state, global read-only `brot.db` objects, cross-window collisions, and Tier-0 pre-classifications — writing `sweep-facts.json` and repo-clustered `cluster_*.json` packets.
2. **Fan out lightweight semantic-only subagents.** Skip any cluster where `needs_semantic_audit` is empty (already settled by Tier 0). For each remaining `cluster_*.json`, launch one read-only subagent using the contract in [subagent-brief.md](references/subagent-brief.md) (use a lighter/fast model when available; escalate only on complex multi-branch ambiguity).
   - Every window sharing a git repository lands in the same cluster so cross-window supersession and dirty-file ownership are judged in one context.
   - Subagents are **forbidden from re-running `git status`, `gh pr view`, `git merge-base`, or `brot`**. They read only their `cluster_*.json` packet (and deep-read a transcript file only when its excerpt is genuinely ambiguous) and return strict verdict JSON.
3. **Run the deterministic accuracy gate (`G1`–`G5`).** Merge subagent verdicts into `$SWEEP_DIR/verdicts.json` and run:
   ```sh
   "$SWEEP_CLI" verify --facts "$SWEEP_DIR/sweep-facts.json" --verdicts "$SWEEP_DIR/verdicts.json" --out "$SWEEP_DIR/verified.json" --strict
   ```
   Review every invariant rule in [accuracy-guarantees.md](references/accuracy-guarantees.md). If `verify` reports any `G4` schema/partition violation, fix the missing/duplicate verdict before reporting. Auto-downgrades (`G1` fail-closed `SAFE_TO_CLOSE`, `G2` `2a`/`2b` merge split, `G3` heartbeat phantom-actives, `G5` degraded-probe honesty) stay visible in the output.
4. **Render the numbered report.** Run:
   ```sh
   "$SWEEP_CLI" render-tables --verified "$SWEEP_DIR/verified.json" -o md
   ```
   Present the executive summary, whole-session retirement list, Cross-Window Caveats & Accuracy Overrides, and the 6 numbered tables (`#1`–`#N`, splitting Bucket 2 into **2a Ready now** vs. **2b Rebase / review-fix first**). Keep numbers `#1`–`#N` fixed for the rest of the conversation. End by stating zero mutations were performed and inviting the user to pick items or buckets by number.

### Phase 2 — Numbered batch execution (only when user requests)

Load [execution-actions.md](references/execution-actions.md) before mutating anything.

1. **Pre-action freshness gate (`G6`).** Always run `check-fresh` on the exact requested indices before executing:
   ```sh
   "$SWEEP_CLI" check-fresh --verified "$SWEEP_DIR/verified.json" --indices "<selected>"
   ```
   Refuse to mutate any window listed in `drifted`; report what changed and act only on `safe_to_act` (or re-audit the drifted window first).
2. **Route each bucket to its specialist tool/skill:**
   - **Bucket 1 (Safe to close):** Close verified windows by exact full `session_id` + `window_id` via `rex window close -s <sid> <wid>` (never the current analysis window). Kill sessions only when verified at `0` remaining windows. Preserve any shared worktrees or dirty files attributed to surviving tabs.
   - **Bucket 3 (Only cleanup left):** Save a reversible `.patch` backup via `"$SWEEP_CLI" backup-dirty` before any `--force` worktree removal or `stash drop`. Close target windows first so no process holds a CWD lock, verify stuck child pollers exit, remove worktrees/branches cleanly (`-d` for merged; `-D` only after verified closed/superseded PR proof), and offer `brot doctor --fix` for stale `brot.db` rows.
   - **Bucket 2 (Only merging left):** Delegate each PR to `pr-merge-flow` (`mode: merge`). Run independent non-migration PRs in parallel in their isolated worktrees; serialize PRs sharing a migration sequence or base repo; never touch another active session's primary checkout; always present the mandatory inline post-merge cleanup survey.
   - **Bucket 4 (Blocked on questions):** Walk through inline one question at a time via `question-walkthrough`, or route pending pane questions into `dex-orchestrate` if requested.
   - **Buckets 5 & 6 (Manual steps / Active):** Leave open unless the user explicitly overrides with confirmation.

## Resolving shared references

The bundled [session-sweep](scripts/session-sweep) CLI reuses the sibling collector at [session-inventory](../session-agent-list/scripts/session-inventory). Plain file reads follow symlinked skill placements before resolving `..`.

- **Lexical path computation:** anchor on the real path of this file first:
  ```sh
  SKILL_DIR="$(dirname "$(realpath "<path-to-this-SKILL.md>")")"
  SWEEP_CLI="${SKILL_DIR}/scripts/session-sweep"
  ```
- **Sibling-absent fallback:** if `session-sweep` is installed as a standalone copy without sibling `session-agent-list`, the helper automatically checks `session-inventory` on `PATH` and under `~/.agents/skills`, `~/.claude/skills`, and `~/.borg1/skills`, degrading gracefully (`probes.session_inventory.status = "absent"`) when unavailable.

## Red Flags

| Thought | Reality |
|---|---|
| "Subagents should run `gh pr view` and `git status` to be thorough" | That wastes tokens and drifts. The collector fetches batched GraphQL + git facts once; subagents judge semantics only. |
| "Codex says updated 5 minutes ago, so it's active" | TUI heartbeats refresh `program_status.updated_at` on month-old idle tabs. Real transcript `mtime` and live child processes decide (`G3`). |
| "The PR merged, so the tab is Safe to Close" | If the tab's linked worktree, branch, or `brot.db` entry still exists on disk, it is Bucket 3 (`ONLY_CLEANUP_LEFT`), never Bucket 1 (`G1`). |
| "Dirty files in this CWD belong to this window" | Multiple windows often share one primary checkout. Check `dirty_shared_checkouts` and file mtimes against transcript windows before attributing or cleaning. |
| "I ran the audit this morning, let's close Bucket 1 now" | Sessions change in minutes. Run `check-fresh` right before acting (`G6`) and halt on any drifted window. |
| "The PR is open, so Bucket 2 is a 1-click merge" | Conflicts, unresolved review threads, missing commits, and SQLite migration collisions belong in **2b**, not **2a** (`G2`). |

## See also

- [accuracy-guarantees.md](references/accuracy-guarantees.md) — exact rules `G1`–`G6`, Tier-0 pre-classification, and verdict JSON schema.
- [subagent-brief.md](references/subagent-brief.md) — prompt contract for lightweight repo-clustered semantic auditors.
- [execution-actions.md](references/execution-actions.md) — Phase 2 safe execution procedures and delegation boundaries.
- [session-agent-list](../session-agent-list/SKILL.md) — read-only transcript cards across past and live sessions (supplies `session-inventory`).
- [session-map](../session-map/SKILL.md) — saved local inventory and standalone HTML project/session dashboard.
- [session-loose-ends](../session-loose-ends/SKILL.md) — single-session loose-end sweep and item-by-item cleanup.
- [session-recap](../session-recap/SKILL.md) — read-only orientation inside one conversation.
- [session-observe](../session-observe/SKILL.md) — continuous observation and permission-approval loop for already-running Rex panes.
