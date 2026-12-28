# `chain-ctl` — CLI Interface & Conformance Spec

Authoritative interface contract for `scripts/chain-ctl` inside the
`session-chain` skill. Pinned to the CLI Design Standard **v1.4.14**,
tier **minimal** (internal skill helper, stdlib Python ≥ 3.12).

## Identity & Global Flags

| Property | Contract |
|---|---|
| Invocation | `python3 <skill-dir>/scripts/chain-ctl <verb> [flags]` (also executable via `uv run --script`) |
| Version | `-V` / `--version` prints `chain-ctl <semver>` read from `plugins/session/.claude-plugin/plugin.json` (else `0.0.0+unknown`) to stdout, exit `0` |
| Help | `-h` / `--help` on root and every verb prints usage/flags to stdout, exit `0` |
| Flag parsing | `allow_abbrev=False` on every parser (no prefix abbreviations like `--y`); parse errors emit structured JSON (`code: "arg_error"`) with exit `2` |
| Output | `-o json` / `--json` (default on all verbs), `-o text` (human table on `status`); accepted before or after `<verb>` without subparser overwrite |
| Directory precedence | `--dir <path>` > `SESSION_CHAIN_DIR` env > XDG default `${XDG_DATA_HOME:-$HOME/.local/share}/session-chain/<repo-slug>-<hash8>/<chain-slug>/` (all verbs including `init`; canonicalized at command boundary) |

## Exit Codes & Structured Error Schema

| Exit Code | Meaning |
|---:|---|
| `0` | Success (including clean `PAUSED` or `COMPLETE` responses with explicit `"state"`) |
| `1` | Runtime or environment error (failed required `preflight` checks, missing executable, corrupt JSON/claim, truncated git output, git/Rex command failure) |
| `2` | Validation, argument, schema error, lock busy, or safety guard refusal (stale attempt, unacked attempt, unmet dependency, unresolved carry-forward, unauthorized elevated flag, unsafe path/permission, active link, poison-pill cap, `review_in_progress`, `review_round_cap_exceeded`, `ref_required`, `low_disk_space`, `link_mismatch`, `stale_attempt`, `placeholder_reason`, `pane_not_alive`, `attempt_not_launched`, split/active/reused window) |
| `3` | Verification or observation failure (`kickoff_unacked_idle`, `kickoff_stalled_prompt`, `unknown_health`, `ambiguous_launch`, `check_failed`, `review_required`, `review_verdict_failed`, `review_persistent_provider_failure`, `review_infra_failure_cap`, `all_reviewers_failed`, `proof_failed`) |

Every non-zero exit writes a structured JSON error object to stdout and a
single terse redacted line to stderr:

```json
{
  "ok": false,
  "error": {
    "code": "stale_attempt",
    "message": "superseded attempt 'att-01-deadbeef' for link 'P01' (current: 'att-02-cafe1234')",
    "details": {}
  }
}
```

## Minimal Valid `init` Specification, Schema Compatibility & Effective Defaults

```json
{
  "chain_id": "auth-hardening",
  "repo": "/path/to/repo",
  "execution": {
    "agent": "agy",
    "trust": true,
    "single_flight": "chain",
    "versioning": "none",
    "max_attempts": 2,
    "max_review_rounds_implement": 4,
    "max_review_rounds_audit": 3,
    "max_transient_review_retries": 2,
    "review_churn_warn_ratio": 1.0,
    "ci_audit_diff_warn_lines": 1500,
    "min_free_disk_gib": 10
  },
  "reviewers": [
    { "cli": "claude", "scrub_env": ["ANTHROPIC_API_KEY"], "timeout_sec": 1800 },
    { "cli": "codex", "sandbox": "read-only", "timeout_sec": 1800 }
  ],
  "links": [
    { "id": "P01", "kind": "implement", "title": "Parser hardening", "branch": "feat/p01", "out_of_scope": ["src/unrelated/"] },
    { "id": "P01-CI", "kind": "ci-audit", "title": "CI audit", "branch": "chore/p01-ci", "depends_on": ["P01"], "max_path_b_lines": 1500 },
    { "id": "R01", "kind": "adversarial-review", "title": "Cross-link review", "branch": "chore/r01", "depends_on": ["P01-CI"], "audit_links": ["P01"] },
    { "id": "CLOSEOUT", "kind": "closeout", "title": "Chain closeout", "depends_on": ["R01"] }
  ]
}
```

- **Schema version:** Newly initialized chains write `schema_version: 2`. `chain-ctl` natively reads and operates on existing `schema_version: 1` chains (normalizing missing v2 policy fields to defaults and grandfathering legacy v1 review receipts lacking `envelope_version`).
- **Effective defaults & bounds:** `agent: "agy"`, `trust: true` (`--no-trust` disables; `--yolo` with `--no-trust` is rejected), `yolo: false`, `monitor_only: false`, `cleanup_finished: true` (new chains; a chain created before this setting has it off; `--keep-finished` or `cleanup_finished: false` in the spec disables it), `auto_close_prev: false`, `single_flight: "chain"`, `block_on_open_prs: false`, `versioning: "none"`, `tag_prefix: "v"`, `max_attempts: 2`, `watchdog_stale_minutes: 20`, `ready_alert_minutes: 5`, `require_independent_reviewer: true`, `max_review_rounds_implement: 4` (`1..12`), `max_review_rounds_audit: 3` (`1..12`), `max_transient_review_retries: 2` (`0..3`), `review_churn_warn_ratio: 1.0` (finite `0.1..10.0`), `ci_audit_diff_warn_lines: 1500` (`100..20000`), `min_free_disk_gib: 10` (`0..1000000`; `0` disables the check). Reviewers are capped at `len(reviewers) <= 4` with `10 <= timeout_sec <= 1800`. Optional per-link keys: `out_of_scope` (up to 32 single-line entries, no `..`), `max_review_rounds` (`1..12`), `max_path_b_lines` (`100..20000`), and `audit_links` (valid prior link IDs on `adversarial-review` links).
- **Command before the agent (`execution.pre_command`, `init --pre-command CMD`):** Unset by default; it is chosen at `init` and applies to every link and every restart.
  - **When it runs:** after the launch is committed, in the worktree (the chain directory for `closeout`), through `eval` in the interactive login shell, so aliases work. The agent then starts in the same subshell and in the original folder. The shell left open afterwards does not have the command's variables. A later `resume` runs the command again.
  - **Trial run:** `init` runs it once from the repository root, without the caller's own variables, and fails with `pre_command_failed` before creating anything if it exits non-zero or takes more than 60 seconds. `--dry-run` does not run it.
  - **Failure at launch:** the agent is not started, the tab prints the exit code, and `next`, `resume`, and `status` report `pre_command failed (exit N)`. Fix the cause and run `chain-ctl resume`. There is no time limit at launch, so a command that waits forever shows up as a kickoff that is never acknowledged.
  - **Input and output:** it has no input, and its output is discarded because it may contain keys. The agent replaces the subshell when it starts, so an exit handler (`trap ... EXIT`) set by the command does not run after a successful start. Only the exit status of the whole line counts, so join steps with `&&`. For a command that may fail harmlessly, append `|| true`.
  - **Keys:** the command text appears in `chain.json`, `CHAIN.md`, and process listings. `init` refuses text that looks like a key, but `NAME=$(command)` is fine. No value is written anywhere.
  - **Reviewers:** the worker's environment carries the names of the variables the command added or changed, in `SESSION_CHAIN_PRE_COMMAND_VARS`. `review` and the reviewer login checks remove those variables, except basic ones such as `PATH` and `HOME`. This does not limit the worker: it can read every variable, and so can anything else it runs.
  - **Warning:** `init` returns `PRE_COMMAND_KEYS` when the command sets variables that look like keys and the agent is not `borg1` or `muse`, because an agent such as `claude` may then bill an API key instead of its login.
- **Review rules (`links[].review_rules`):** `"standard"` (default, also when the field is missing) or `"pilot"`. `pilot` needs at least one reviewer allowed to review the link and a link other than `closeout`. The pilot rules apply to that link only: a second judgment by the same reviewer on an unchanged commit, merge-aware evidence, one extra round for a small merge of the default branch, size signals that warn but do not stop, and malformed replies passed to the next reviewer. See "Pilot Review Rules" in `link-protocols.md`. `init` returns `warnings[]` when owner pre-approvals contradict them.
- **Spec-trust & `--operator` boundary:** Spec files can **never** enable `yolo`, `execution.pre_command`, `auto_close_prev`, owner pre-approvals, custom threat models, or non-default `disposable_ignored` entries without explicit CLI authorization flags (`--yolo`, `--pre-command` with the same command, `--auto-close-prev`, `--owner-pre-approvals-file`, `--threat-model-file`, `--allow-disposable`). For live commands invoked under the same OS user account (`--operator` on `block`, `unblock`, `review-budget`, `defer`, `resolve`), `--operator` is a deliberate friction / accidental-runaway guardrail for collaborative workers — not cryptographic authentication against a hostile process running as the same UID.

## Authority, Network & Destructive Boundaries

- **Single authoritative store:** `<chain-dir>/chain.json` (mode `0600`, user-owned private directory mode `0700`, `O_NOFOLLOW` regular-file verification, single hard-link check, symlinks and raw `..` traversal rejected). `events.jsonl` carries monotonic `state_revision` and self-reconciles crash gaps (`reconciled_gap`) without duplicating sequence numbers. `carry-forward.md` is a derived view regenerated atomically from `chain.json`.
- **Bounded locking & atomic review reservation:** Nonblocking `fcntl.flock(LOCK_EX | LOCK_NB)` with 10s timeout (`code: "lock_busy"`). Zero slow external I/O (`git`, `gh`, `rex`, reviewers, watch loops) runs under the lock. Both `next` and `resume` share one unified locked reservation function enforcing the global serial invariant; `review` holds a locked `pending_review` reservation (reconciling dead PIDs cleanly) so concurrent reviews cannot bypass link-level budgets or race receipt writes.
- **Hardcoded reviewer isolation & Contract Envelope:** Only `claude` (`--permission-mode plan --tools Read,Glob,Grep --` with mandatory `ANTHROPIC_API_KEY` scrubbing) and `codex` (`exec --sandbox read-only`), both without the variables set by `pre_command`, are allowlisted as automated reviewers. Any non-`read-only` sandbox value or unisolated CLI is rejected at `init` and every state load. `review` always injects the controller-owned Contract Envelope (`templates/review-prompt.md.tmpl`) with controller-generated `changed-files.txt`, a rename-aware `diff.patch` (split into `diff.part-NN.patch` files past 512 KiB, up to 8 parts), and (on Round 2+) `prior-review.md`, snapshots `threat_model` immutably at `init`, enforces strict contiguous 7-line top-header verdict parsing, and verifies SHA-256 digests of `receipt.json`, `prompt.md`, and winning review output at `complete --check-ready`, `complete`, and `closeout`.
- **Network commands:** `init` (`git ls-remote --symref`), `next`/`resume` (attempt-isolated `git fetch` into `refs/session-chain/...`, optional `gh api` when `block_on_open_prs: true`, excluding the recovering link's own open PR on `resume`), `unblock` (optional `gh api` when `block_on_open_prs: true`, excluding the link's own open PR), `complete` (`gh api`, isolated `git fetch`, optional `git ls-remote --tags` for `--tag`), `version-next` (`git ls-remote --tags`), `preflight --probe-auth`, the reviewer login check in `next`/`resume`, and `review`. Every command runs under `run_bounded()` (multiplexed stdin/stdout/stderr, monotonic finite deadline, process-group `SIGTERM` → grace → `SIGKILL`).
- **Destructive commands:**
  - `prune` removes **only** explicitly recorded worktrees (`git worktree remove <wt>`, never global `git worktree prune`) after verifying caller CWD exclusion, attempt exit marker, fail-closed CWD occupancy (`lsof -a` or Linux `/proc`), unchanged branch tip, NUL-delimited untruncated `git status -z`, no lock, and no populated submodules; local branch deletion uses atomic `git update-ref -d refs/heads/<branch> <expected_sha>`.
  - `prune` (and `next`/`resume` when free space is low) also deletes git-ignored `target/` inside the worktree of a link completed as `merged` whose agent is still open. The directory is moved aside, confirmed to be the same directory in the same worktree, and only then deleted; `leftover_dirs` lists anything left behind. It requires readable pane health (or a caller inside that worktree), a worktree not recreated since completion, the registered branch at the exact completed commit, no lock, no populated submodules, no dirty, untracked, or unexpected ignored files, `target` listed in `disposable_ignored`, no tracked files under it, no nested Git checkout or mounted volume inside it, and a real directory rather than a symlink.
  - `complete --delete-remote-branch` runs strictly **after** `done` commits durably under lock, using `--force-with-lease=refs/heads/<branch>:<verified_head_sha>`.
  - `prune` and `closeout` end a finished link's agent when `cleanup_finished: true`. Every condition must hold: a later link has acknowledged its brief, or `closeout` has verified that every link finished; the worktree would be removable (clean, at the completed commit, caller outside it, no other Git checkout or mounted volume inside its ignored folders); the caller's own window is known and is a different one (so a Codex caller sends nothing); `monitor_only` is off; one pane, with the chain's agent in the foreground, still running in the link's worktree, and no exit marker; the screen is unchanged for a second, with an input box, no menu, no permission prompt, no queued message, and no sign of work in progress. The tab history is saved first (redacted, `0600`; a truncated or failed save stops here). `/exit` is then typed without Enter and submitted only if a new input line showing exactly `/exit` appeared; otherwise the same number of backspaces restores what was there, but only while `/exit` is still visibly the last thing typed. A tab is closed only after `tab-history-after-exit.txt` is saved and, unless the owner passed `--close-tabs`, only while its shell shows an empty prompt. Known limits: an input box in vim normal mode treats those keys as commands, so a draft there can be altered; a key pressed in the half second between the last check and the backspaces can be removed; and if a full disk prevented the exit marker, the same agent restarted by hand in that worktree is treated as the worker.
  - `closeout` (with `--close-tabs`, or for pruned links when `cleanup_finished: true`) and `prune` (when `cleanup_finished` or `auto_close_prev` is true) close a Rex window **only** after saving its history (except under `auto_close_prev` alone) and verifying caller identity (refusing Codex's unreliable inherited `REX_BLOCK`), host/session/window/block match, attempt exit marker, fallback shell in `<chain-dir>`, single pane (`len == 1`), and verified post-close disappearance.

## Command Summary

| Verb | Key Flags | Purpose |
|---|---|---|
| `init` | `--spec <path\|-> [--repo] [--dir] [--session] [--yolo] [--no-trust] [--monitor-only] [--pre-command CMD] [--keep-finished] [--auto-close-prev] [--allow-disposable PATH] [--owner-pre-approvals-file PATH] [--threat-model-file PATH] [--dry-run]` | Validate spec, snapshot threat model, stage layout under lock, publish `chain.json` (`schema_version: 2`) last (zero writes + complete policy preview on `--dry-run`) |
| `preflight` | `[--dir] [--agent] [--reviewer ...] [--probe-auth]` | Read-only toolchain/Rex/gh/reviewer check; exits `1` when required checks fail and emits `warnings[]` when a configured reviewer fails while a fallback passes |
| `next` | `[--dir] [--link] [--min-free-disk-gib N] [--no-watch] [--watch-timeout SEC] [--dry-run]` | Unified 2-phase reserve → isolated fetch → `git worktree add --no-track` from exact `base_sha` → Rex launch with bounded barrier & exit marker → observational watch. Checks free space and reviewer logins first (`warnings[]`) |
| `ack` | `[--dir] --link ID --attempt ATT [--conversation-id ID]` | Record worker brief acknowledgment (mandatory before `complete`) |
| `check` | `[--dir] --link ID --attempt ATT --name LABEL [--timeout SEC] -- <cmd...>` | Run bounded command and register receipt + SHA-256 digest in `chain.json` |
| `review` | `[--dir] --link ID --attempt ATT --prompt-file PATH [--head-sha SHA] [--dry-run]` | Atomic locked reservation, link-level budget & infra gates, controller diff artifacts & Contract Envelope, read-only reviewer ladder, strict top-header verdict parsing, and convergence telemetry (`--dry-run` previews without changing the chain; on a pilot link it may fetch the default branch) |
| `review-budget` | `[--dir] --link ID [--attempt] --operator [--grant 1..4] [--override-verdict --review-id ID --head-sha SHA] [--reset-infra-failures] [--review-rules standard\|pilot] --reason TEXT` | Operator-flagged link review budget extension, exact receipt-bound verdict override, infra-failure gate reset, or choice of review rules for the link (`pilot` only before its first launch; returns `warnings[]` when owner pre-approvals contradict it) (does not change `blocked` status; pair with `unblock` for a live tab or `resume` for an exited tab) |
| `complete` | `[--dir] --link ID --attempt ATT --outcome <merged\|path_a_clean\|verified_no_change> [--pr N] [--merge-commit SHA] [--tag T] [--delete-remote-branch] [--check-ready]` | Verify ack, cleared review verdict & SHA-256 digests (`merged` and `adversarial-review` `path_a_clean`), check/merge receipts, tag policy, and carry-forward gate (`--check-ready` runs read-only before PR merge) |
| `prune` | `[--dir]` | Deferred cleanup of prior completed safe worktrees (never caller CWD, atomic `update-ref -d`); with `cleanup_finished`, ends finished idle agents and closes their tabs (`ended_agents`, `tabs`, and `skipped[].agent_exit.reason`); reclaims `target/` where the worktree must stay and returns `reclaimed_bytes` |
| `block` | `[--dir] --link ID (--attempt ATT \| --operator [--reconciled-no-worker]) [--code CODE] --reason TEXT` | Mark `blocked` with machine-readable `blocker_code`, abort unreleased barrier, preserve worktree, halt chain, and return `operator_recovery` (`note`, `commands[]`) |
| `unblock` | `[--dir] --link ID --attempt ATT --operator [--grant-review-rounds 1..4] --reason TEXT` | Operator-only in-place `blocked → running` transition for an acknowledged live Rex tab (verifies live pane, worktree/remote identity, single-flight, `block_on_open_prs` excluding own PR, and `single_flight=repo` claim; preserves active `.pause` and consumed review rounds; acknowledges `review_divergence_bound` / `early_stop_triggered` window; fails closed to `resume` if pane exited/crashed or exit `3` on `UNKNOWN`) |
| `skip` | `[--dir] --link ID --reason TEXT [--cascade-skip] [--retarget-cf TARGET]` | Operator-only `todo → skipped` with dependency & carry-forward checks |
| `pause` | `[--dir] [--reason TEXT]` | Commit `paused.active=true` and write `.pause` atomically inside lock |
| `resume` | `[--dir] [--link] [--attempt] [--min-free-disk-gib N] [--force-retry] [--grant-review-rounds 1..4] [--reason TEXT] [--no-watch] [--watch-timeout SEC]` | Unified reservation recovering `CRASHED`/exited-`blocked` links by spawning a fresh attempt (reusing preserved worktree, preserving consumed review rounds unless granted, excluding own open PR under `block_on_open_prs`, rendering `--reason` into `brief.md`; refuses live tabs — use `unblock` to continue in place) or advancing `READY` |
| `defer` | `[--dir] --from ID (--attempt ATT \| --operator) --to <todo-id\|any> --severity <critical\|important\|minor> --summary TEXT [--ref REF]` | Record open carry-forward item (running worker required unless `--operator`) |
| `resolve` | `[--dir] --item CF-N --by ID (--attempt ATT \| --operator) --disposition <fixed\|deferred\|external\|dropped> [--retarget TARGET] [--ref ARTIFACT] [--note TEXT]` | Disposition carry-forward item (`deferred` requires eligible future `--retarget`; `external` is terminal and requires `--ref`) |
| `version-next` | `[--dir \| --repo] [--bump minor\|patch] [--prefix v]` | Read-only remote tag candidate calculator (`--bump` defaults to chain versioning policy) |
| `watchdog` | `[--dir] (--scheduler NAME --ref ID [--replace] \| --clear)` | Register or clear single per-chain watchdog metadata |
| `status` | `[--dir] [-o json\|text]` | Read-only dashboard with overall state, pane health, `REV` rounds (`completed/cap`), convergence telemetry, `anomalies[]`, `operator_recovery`, `block_alerts_due`, screen tail, and transcript staleness |
| `closeout` | `[--dir] [--close-tabs]` | Revalidate all check & review clearance digests + 0 open carry-forward under final lock, prune safe worktrees, close verified single-pane tabs when `--close-tabs` (or, with `cleanup_finished`, those of links it has pruned), release claim |
| `claim-release` | `[--dir] [--force-orphan]` | Atomic compare-and-delete reconciliation of stale local repo claim after verifying owner stopped |
