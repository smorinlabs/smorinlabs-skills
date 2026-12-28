# Watchdog, Health Triage & Crash Recovery

> **Central Principle:** *Uncertainty preserves the worker, its worktree, and its evidence.*
> Never relaunch, prune, or close a pane when liveness is `UNKNOWN` or `AMBIGUOUS_LAUNCH`.

## Observed Health Vocabulary

`chain-ctl status --dir <chain-dir>` separates persistent link state (`todo`,
`starting`, `running`, `done`, `blocked`, `skipped`) from live observed pane
health:

| Health | Meaning | Operator Action |
|---|---|---|
| `ALIVE_ACTIVE` | Worker acknowledged (`ack`) and agent/child process is active | Wait; no intervention |
| `UNACKED_IDLE` | Pane process is alive, but worker never ran `chain-ctl ack` | Jump to Rex tab; inspect whether brief submitted or agent needs input |
| `STALLED_PROMPT` | Observational capture shows a trust, permission, or auth prompt | Jump to Rex tab; inspect the exact rendered options before answering (never blindly approve hooks/MCP/tools) |
| `STALLED_SILENT` | Unambiguous transcript stale > `watchdog_stale_minutes` | Jump to Rex tab; inspect for hung command or dropped turn |
| `EXITED_IDLE` | Agent exited cleanly, fallback shell is idle in `<chain-dir>`, zero CWD holders in worktree | Safe for `chain-ctl prune` (if `done`) or `chain-ctl resume` (if `running`) |
| `CRASHED` | Healthy Rex query positively confirms pane absent or exited to fallback shell with zero worktree writers while link `running` | Safe to run `chain-ctl resume --dir <dir>` (reuses preserved worktree) |
| `AMBIGUOUS_LAUNCH` | `starting` attempt whose Rex launch response timed out | Run `rex session list` / `rex window list` to verify whether a tab exists; if absent, run `chain-ctl block --operator` then `resume` |
| `UNKNOWN` | Rex query failed/timed out, malformed JSON, or host mismatch | **Wait / fix Rex.** Never relaunch (`--force-retry` refuses `UNKNOWN`) |

## Overall Chain States

| Overall State | Meaning |
|---|---|
| `AMBIGUOUS` | At least one link has an unresolved `AMBIGUOUS_LAUNCH` |
| `BLOCKED` | At least one link is `blocked` (serial hard-stop; `next` refuses to advance) |
| `PAUSED` | `chain.json.paused.active == true` or `<chain-dir>/.pause` sentinel exists |
| `STARTING` | A link launch reservation is actively in progress |
| `RUNNING` | An active link is running in Rex |
| `COMPLETE` | Every link is `done` or `skipped` |
| `READY` | Unfinished, unpaused, 0 active/starting/blocked links, eligible `todo` link waiting (exposes `ready_since` and `ready_seconds`) |

If a worker finishes `chain-ctl complete` and crashes before calling `chain-ctl next`,
the chain enters `READY`. Running `chain-ctl resume --dir <dir>` safely advances
a `READY` chain without duplicating any prior link.

## Opt-In Watchdog Recipe (`--watchdog`)

Watchdog monitoring is strictly opt-in. When enabled, schedule a bounded
recurring check (for example every 5 minutes via your agent's scheduler or
cron) that runs:

```sh
python3 <skill-dir>/scripts/chain-ctl status --dir <chain-dir> -o json
```

Alert **only** on state transitions or deduplicated anomalies:
- `state == "READY"` and `ready_alert == true` (`ready_seconds >= ready_alert_minutes * 60`)
- `state in ("AMBIGUOUS", "COMPLETE")`
- `state == "BLOCKED"`: alert when `block_alerts_due` is higher than at the last alert for the same `blocked_at` (each new block has its own), or once when it is `null` (the block predates this field). With several blocked links it follows the newest block. It rises when the block starts and after 1, 3, 7, 15, and 31 hours, then stops. Include `blocker_reason` and the `operator_recovery` note and commands.
- Any active link with `health in ("STALLED_PROMPT", "STALLED_SILENT", "UNACKED_IDLE", "CRASHED")`
- Any active link with `health == "UNKNOWN"` on **2 consecutive** polls
- Any new entry in top-level `anomalies[]` (deduplicate alerts on the 4-tuple `(link_id, attempt_id, code, round)` so each round/condition alerts once):
  - `REVIEW_ROUND_HIGH` (`review_rounds >= max(2, max_review_rounds - 1)` without `PASS`)
  - `REVIEW_CAP_REACHED` (link hit its review round budget without `PASS`)
  - `REVIEW_CHURN_HIGH` (`cumulative_churn_ratio >= review_churn_warn_ratio`)
  - `CI_AUDIT_DIFF_HIGH` (`ci-audit` Path B branch reached `ci_audit_diff_warn_lines`)
  - `REVIEW_DIVERGING` (same-reviewer blockers non-decreasing or majority of blockers targeting review-added code)
  - `REVIEW_EARLY_STOP` (2 successive rounds tripped divergence signals without `PASS`; on a `review_rules: "pilot"` link the size signals do not count toward it)
  - `REVIEWER_DEGRADED` (a configured primary/fallback reviewer failed ≥ 2 consecutive review calls, e.g., expired OAuth silently falling back to another CLI; excludes skipped same-agent-family reviewers)
  - `REVIEWER_LOGIN_FAILED` (a reviewer failed its login check when the active link launched)
  - `LOW_DISK_SPACE` (the chain is `READY`, but free space is below `min_free_disk_gib`, so the next launch will be refused)

Keep the watchdog running through `BLOCKED`, polling hourly instead of every 5 minutes. Stop it once `state == "COMPLETE"`, after the last block alert (`block_alerts_due == 6`), or after the single alert for a `null` count.
Register at most one active watchdog per chain via `chain-ctl watchdog --dir <dir> --scheduler <name> --ref <job-id>` (and `--clear` on completion) to avoid duplicate monitors.
**Re-arming:** A watchdog that is still running needs nothing after `unblock` or `resume`; return it to the 5-minute interval. If it stopped after the last block alert, run `chain-ctl watchdog --dir <dir> --clear` and register a new one.

## Crash, Cap & Reboot Recovery Playbook

1. **Inspect first:** Run `chain-ctl status --dir <chain-dir> -o text` (or `-o json`) to inspect state, `REV` rounds (`completed/cap`), `blocker_code`, observed pane health, and `anomalies[]`.
2. **If `PAUSED` or `READY`:** Run `chain-ctl resume --dir <chain-dir>` to clear pause (fail-closed) and advance.
3. **Choosing `unblock` vs. `resume` for a `BLOCKED` or `CRASHED` link:**
   - Review budgets are tracked **link-wide** across attempts — both `unblock` and plain `resume` preserve consumed review rounds (never silently refill) and cleanly exclude the link's own open PR when `block_on_open_prs: true` (while still refusing unrelated open PRs).
   - **While link is still `running` (paused asking operator without calling `block`):** Use `chain-ctl review-budget --dir <dir> --link <id> --operator` with `--grant <1..4>`, `--override-verdict --review-id <rev-id> --head-sha <SHA>`, or `--reset-infra-failures`, plus `--reason "<why>"`.
   - **After link called `block` AND its Rex tab is still alive (interactive check-in — preferred when keeping live context):**
     - Run `chain-ctl unblock --dir <dir> --link <id> --attempt <attempt_id> --operator [--grant-review-rounds <1..4>] --reason "<operator direction>"`.
     - Transitions the exact acknowledged live attempt in place (`blocked → running`) without closing the tab or launching `att-02`. Keeps all worktree edits, receipts, and conversation context intact.
     - If shipping via an owner verdict override instead of another review round, run `chain-ctl review-budget --dir <dir> --link <id> --operator --override-verdict --review-id <rev-id> --head-sha <SHA> --reason "<why>"` before (or after) `unblock` so the live tab can immediately run `complete --check-ready`, push/merge, and `complete`.
     - If clearing a `review_divergence_bound` / `early_stop_triggered` block, `unblock` acknowledges the prior early-stop round (clearing the stale `REVIEW_EARLY_STOP` anomaly and restarting the 2-wave divergence check from that round forward while keeping all consumed round counts and churn telemetry intact).
     - `unblock` preserves an active chain pause (`.pause` / `paused.active`) so the active link finishes cleanly and `chain-ctl next` still stops at `PAUSED`.
     - `unblock` fails closed if the recorded pane has exited/crashed/closed (`pane_not_alive`, exit `2` — use `resume` instead), if the attempt was never acked (`unacked_attempt`, exit `2`), or if Rex health is `UNKNOWN` (`unknown_health`, exit `3`).
   - **After link crashed, exited, or you intentionally exit the tab for fresh context:**
     - Run `chain-ctl resume --dir <dir>` (adding `--grant-review-rounds <1..4>` if you authorize more review rounds, and `--reason "<operator recovery direction>"` to inject explicit guidance into the new attempt's `brief.md`). If shipping with an owner verdict override instead of another review round, run `chain-ctl review-budget --dir <dir> --link <id> --operator --override-verdict --review-id <rev-id> --head-sha <SHA> --reason "<why>"` before or after resuming.
     - `resume` refuses while the prior attempt pane is still alive (`unsafe_resume`); exit the old tab cleanly first if you intentionally want a fresh `att-02`, or use `chain-ctl unblock --operator` to stay in the live tab.
     - `resume` verifies worktree ownership/branch, preserves all existing commits and uncommitted edits in place (never resets or recreates the branch), allocates a fresh `attempt_id`, and relaunches with recovery instructions in `brief.md`.
     - If `attempt >= max_attempts`, inspect why it failed repeatedly before passing `--force-retry` (`--force-retry` overrides `max_attempts` only — it never refills review budget or overrides `UNKNOWN` health).
   - **For the exact command:** use `operator_recovery` from `chain-ctl status`. Read its `note`, then run its `commands` in order. They hold the link, attempt ID, and required flags, and match whether the tab is alive. A `<...>` placeholder marks a decision; `chain-ctl` refuses the command until you replace it. When Rex cannot be read, no command is offered.
   - **If `blocker_code` is `environment` or a launch failed with `low_disk_space`:** no design decision is needed. Repair the condition, then run the printed command. `prune` reports `reclaimed_bytes`, and each `skipped[]` entry says why a worktree or its build output was kept. Only this chain's merged links are considered, and a worktree recreated after completion is refused. `leftover_dirs` lists any `target/` that was moved aside but not fully deleted or put back. Nothing deletes these automatically: inspect each one, then remove it by hand. To launch once below the minimum, pass `--min-free-disk-gib <n>` to `next` or `resume`.
   - **If the detail says `pre_command failed (exit N)`:** the agent never started. Run the command in a new terminal, from the folder where the link runs (its worktree, or the chain folder for `closeout`), to see its error. Fix it, then run `chain-ctl resume --dir <dir>`. The failed start counts toward `max_attempts`.
4. **If `REVIEWER_DEGRADED` or `review_infra_failure`:**
   - Re-authenticate or fix quota for the degraded reviewer CLI, verify with `chain-ctl preflight --dir <dir> --probe-auth`, and clear the infra gate via `chain-ctl review-budget --dir <dir> --link <id> --operator --reset-infra-failures --reason "re-authenticated <cli>"`. If the link is `blocked` in a live tab, also run `chain-ctl unblock --dir <dir> --link <id> --attempt <attempt_id> --operator --reason "reviewer auth restored"` so the live tab can run `chain-ctl review` again (or exit the tab and run `chain-ctl resume` for a fresh attempt).
5. **If `AMBIGUOUS`:**
   - Check `rex session list --json` and `rex window list -s <session_id> --json`.
   - Confirm no duplicate worker tab is running (close any abandoned unreleased wrapper tab if present), then run `chain-ctl block --dir <dir> --link <id> --operator --reconciled-no-worker --reason "reconciled ambiguous launch"` followed by `chain-ctl resume --dir <dir>`.
6. **Stale local repository claim (`single_flight == "repo"`):**
   - Repository claims live under `${XDG_DATA_HOME:-$HOME/.local/share}/session-chain/_claims/` and apply to the local machine only.
   - If another chain crashed while holding the claim, run `chain-ctl claim-release --dir <dir>` (which verifies the owning attempt is terminal or `CRASHED` before releasing).

## Parallel-Chain Cache Isolation

When running concurrent chains on the same repository (`single_flight: "chain"`),
populate the `Cache & Concurrency Env` block in `CHAIN.md` and `disposable_ignored`
in `chain.json`:

- **Rust:** Set `CARGO_TARGET_DIR="${WORKTREE}/target"` (or per-chain target dir) so parallel builds do not contend on a single `.cargo-lock`.
- **Python / Node:** Keep virtualenvs and caches (`.venv`, `.pytest_cache`, `node_modules`) inside the worktree and listed in `disposable_ignored` so deferred pruning cleans them while still refusing to delete unexpected ignored files like `.env` or local SQLite databases.
- **Rate-limited external APIs:** Use a shared lock file path documented in `CHAIN.md` so parallel test runs serialize live API calls without tripping `429` limits.
