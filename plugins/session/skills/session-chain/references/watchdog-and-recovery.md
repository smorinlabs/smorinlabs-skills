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

Alert **only** on state transitions or anomalies:
- `state == "READY"` and `ready_alert == true` (`ready_seconds >= ready_alert_minutes * 60`)
- `state in ("BLOCKED", "AMBIGUOUS", "COMPLETE")`
- Any active link with `health in ("STALLED_PROMPT", "STALLED_SILENT", "UNACKED_IDLE", "CRASHED")`
- Any active link with `health == "UNKNOWN"` on **2 consecutive** polls

Stop the recurring watchdog automatically once `state in ("COMPLETE", "BLOCKED")`.
Register at most one active watchdog per chain via `chain-ctl watchdog --dir <dir> --scheduler <name> --ref <job-id>` (and `--clear` on completion) to avoid duplicate monitors.

## Crash & Reboot Recovery Playbook

1. **Inspect first:** Run `chain-ctl status --dir <chain-dir> -o text`.
2. **If `PAUSED` or `READY`:** Run `chain-ctl resume --dir <chain-dir>` to clear pause (fail-closed) and advance.
3. **If `RUNNING` with `CRASHED` health (or `BLOCKED` after fixing the cause):**
   - Run `chain-ctl resume --dir <chain-dir>`.
   - `resume` verifies worktree ownership/branch, preserves all existing commits and uncommitted edits in place (never resets or recreates the branch), allocates a fresh `attempt_id`, and relaunches with recovery instructions in `brief.md`.
   - If `attempt >= max_attempts`, inspect why it failed repeatedly before passing `--force-retry`.
4. **If `AMBIGUOUS`:**
   - Check `rex session list --json` and `rex window list -s <session_id> --json`.
   - Confirm no duplicate worker tab is running (close any abandoned unreleased wrapper tab if present), then run `chain-ctl block --dir <dir> --link <id> --operator --reconciled-no-worker --reason "reconciled ambiguous launch"` followed by `chain-ctl resume --dir <dir>`.
5. **Stale local repository claim (`single_flight == "repo"`):**
   - Repository claims live under `${XDG_DATA_HOME:-$HOME/.local/share}/session-chain/_claims/` and apply to the local machine only.
   - If another chain crashed while holding the claim, run `chain-ctl claim-release --dir <dir>` (which verifies the owning attempt is terminal or `CRASHED` before releasing).

## Parallel-Chain Cache Isolation

When running concurrent chains on the same repository (`single_flight: "chain"`),
populate the `Cache & Concurrency Env` block in `CHAIN.md` and `disposable_ignored`
in `chain.json`:

- **Rust:** Set `CARGO_TARGET_DIR="${WORKTREE}/target"` (or per-chain target dir) so parallel builds do not contend on a single `.cargo-lock`.
- **Python / Node:** Keep virtualenvs and caches (`.venv`, `.pytest_cache`, `node_modules`) inside the worktree and listed in `disposable_ignored` so deferred pruning cleans them while still refusing to delete unexpected ignored files like `.env` or local SQLite databases.
- **Rate-limited external APIs:** Use a shared lock file path documented in `CHAIN.md` so parallel test runs serialize live API calls without tripping `429` limits.
