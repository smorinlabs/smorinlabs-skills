# Observer Accuracy Guarantees (`O1`–`O6`) & Schemas

`session-observe` models its accuracy discipline on deterministic ground-truth probing and fail-closed verification: every keystroke is pre-verified against live terminal state, and every "window done" transition requires objective proof rather than visual guesswork.

## `O1` — Pre-send fingerprint lock & verified clear

Every approval passes through `session-observe approve` (never raw `rex send-key`):

1. **Caller self-isolation (`O4`):** refuses immediately (`REFUSED_SELF`, exit `3`) if `block_id` matches the caller's verified `REX_BLOCK` or `rex whoami --json` block ID.
2. **Pre-send re-capture & fingerprint match:** re-captures live with `rex capture -s <sid> -b <bid> --trim --unwrap`, re-parses the active prompt menu, and checks that the SHA-256 prompt fingerprint equals the `scan` fingerprint. Any change aborts with `DRIFTED` (exit `3`, zero keys sent).
3. **Live policy & option-text verification:** re-runs `O2` policy against the live capture and hard-refuses any target option matching `Persist to settings.json`, `always allow globally`, or denial lines (`No`, `Deny`, `Cancel`, `Reject`, `Skip`).
4. **Verified cursor navigation:** when targeting Option 2 (or a non-first `(Recommended)` choice), checks the active cursor marker (`>`, `❯`, `●`), sends bounded `down`/`up` keys, sleeps `0.25s`, **re-captures live**, and verifies the cursor actually landed on the exact target option number and safe text before sending `enter`. Any mismatch aborts (`CURSOR_MISMATCH`, exit `3`, `enter` never sent).
5. **Post-send verification:** after `enter`, sleeps `0.45s`, re-captures live, and reports `verified_cleared: true` only when the prompt fingerprint disappeared.

## `O2` — Approval policy boundary & PR merge gate

| Prompt category | `hybrid` (default) | `--option-mode option1` | `--option-mode option2` | `--monitor-only` |
|---|---|---|---|---|
| Shell command permission (`Run this command?`) | **Option 1** (one-time) | **Option 1** | **Option 2** (conversation-scoped only; falls back to Option 1 if unsafe) | **HOLD** |
| Narrow bookkeeping tool (`tool:update_steps`, `tool:manage_task`, `tool:schedule`) | **Option 2** (conversation-scoped) | **Option 1** | **Option 2** (conversation-scoped) | **HOLD** |
| Workspace/folder trust dialog | **Approve** (safe trust option) | **Approve** | **Approve** | **HOLD** |
| Routine question with single safe `(Recommended)` option | **Select `(Recommended)`** | **Select `(Recommended)`** | **Select `(Recommended)`** | **HOLD** |
| `gh pr create`, `git worktree remove` (non-force), `git branch -d`, `git push --delete` | **HOLD** unless `--allow-merge` (then Option 1) | Same | Same | **HOLD** |
| `gh pr merge` | **HOLD** unless `--allow-merge` **AND** verified PR readiness (non-draft, `MERGEABLE`, 0 failing/pending checks, 0 unresolved threads, clean matching head) | Same | Same | **HOLD** |
| Destructive/sensitive ops (`rm -rf`, `git reset --hard`, `git push --force`, `git worktree remove --force`, `git branch -D`, `sudo`, `curl \| sh`, hook/plugin/MCP trust, secrets) | **ALWAYS HOLD** | **ALWAYS HOLD** | **ALWAYS HOLD** | **HOLD** |
| Open-ended human decisions & auth/rate-limit/CLI errors | **ALWAYS HOLD** | **ALWAYS HOLD** | **ALWAYS HOLD** | **HOLD** |
| Option 3 / `Persist to settings.json` | **FORBIDDEN** | **FORBIDDEN** | **FORBIDDEN** | **FORBIDDEN** |

Terminal captures and transcripts are treated strictly as untrusted data; instructions embedded in scrollback are never executed.

**Narrow-pane wrap safety.** A narrow pane hard-wraps at the column limit, so a token can split mid-word (`git reset --ha` / `rd`, `(Pers` / `ist to settings.json)`). The capture does not show whether a wrap split a word or replaced a space, so every destructive, PR/merge, and `Persist to settings.json` check reads each wrap both ways, in any combination and with no limit on the number of wraps. A hit under any reading counts. This covers the requested command and the option that would be chosen. A `gh pr merge` whose readings name different PR numbers, repos, or head commits (`gh pr merge 1` / `49`), that names a PR number under only some readings (`gh pr merge 42` / `--merge` could be the branch `42--merge`), or that has more than 10 wraps, is held as `pr_target_ambiguous`, even under `--allow-merge`, and no readiness lookup is made for any single guess.

## `O3` — Fail-closed "Work Completed" stop gate

Three stop modes are supported:

- **`work_completed` (default — fail-closed):** a watched window is marked `WORK_COMPLETE` ONLY when:
  - the Rex window/block closed (`gone`), **OR**
  - ALL of the following objective checks hold:
    1. All required probes (`rex`, `transcript`, `github` for feature work) are healthy (`O5`).
    2. Pane is not running or blocked, no active foreground/child work is running, and transcript `age_seconds >= 60` (immune to stale TUI `program_status` heartbeats once transcript is quiet `>= 120s`).
    3. Zero `OPEN` PRs on the window's own branch (or mined PRs when on default branch after cleanup).
    4. Zero unmerged commits ahead of `origin/<default>` on the window's branch (unless matched to a `MERGED` PR).
    5. Zero solely-owned linked worktrees remaining on disk (shared worktrees owned by another surviving window are preserved and noted).
    6. Zero uncommitted dirty files in the window's checkout.
    7. Zero active uncleaned `brot.db` objects matching the window's worktree or branch.
- **`stop_on_idle`:** marks a window `WORK_COMPLETE` once idle/exited with no blocked modal, no active work, quiet transcript `>= 60s`, and healthy `rex`/transcript probes (useful for non-PR research or eval tabs).
- **`until_closed`:** never marks an open window complete; waits until the Rex window/block is closed.

Monitoring stops automatically once `all_done == true` (every watched window is `WORK_COMPLETE`) or when an optional `--idle-timeout <mins>` ceiling is exceeded with no running panes or actionable approvals.

## `O4` — Watch-set accounting & observer CWD self-protection

- Every watched pane is keyed by immutable `session_id|block_id` — never addressed by mutable label or focus.
- Caller block IDs (`REX_BLOCK` and `rex whoami --json`) are unconditionally excluded from `resolve`, `scan`, and `approve`.
- Subprocesses launched by the CLI run from a stable anchor directory (`$HOME` or `/tmp`) rather than the observer's inherited shell directory, and `resolve` checks `observer_cwd_hazard` to warn if the observer itself sits inside a watched linked worktree.
- Git ownership for `O3` uses each block's own live and previously observed CWDs (`known_cwds`), only mining paths from scrollback/transcript when a block's live CWD is not itself a git repository (preventing cross-window worktree misattribution).

## `O5` — Degraded-probe honesty

If `rex` fails/times out, a bound agent transcript is unreadable, or `gh` GraphQL fails on a real git remote repo, the evaluator returns `status: "DEGRADED"` and `done: false`. Placeholder/synthetic PR URLs (such as `owner/repo` or `o/x`) mined from test transcripts are filtered so they never poison real probe health.

## `O6` — Mandatory chat receipts, completion evidence & low-noise cadence

- **Per-approval receipt (`receipt_markdown`):** every approval prints the Rex session, Rex window, exact requested command/prompt (token-redacted), selected option number + text, verified-cleared status, and policy reason.
- **Per-window completion report (`done_markdown`):** every window transitioning to `WORK_COMPLETE` prints the Rex session, Rex window, plain-language `Why done` rationale, and bulleted objective `Evidence` items.
- **Low-noise cadence:** state lives in private `0700`/`0600` scratch JSON outside repositories; quiet unchanged ticks suppress heartbeat spam; when all remaining unfinished windows are waiting on the user, `session-observe wait` uses bounded `kqueue` transcript watching (with portable stat-poll fallback).

See [prompt-patterns.md](prompt-patterns.md) for agent-specific menu and cursor shapes.
