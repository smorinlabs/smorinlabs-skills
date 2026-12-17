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
| `2` | Validation, argument, schema error, lock busy, or safety guard refusal (stale attempt, unacked attempt, unmet dependency, unresolved carry-forward, unauthorized elevated flag, unsafe path/permission, active link, poison-pill cap, split/active/reused window) |
| `3` | Verification or observation failure (`kickoff_unacked_idle`, `kickoff_stalled_prompt`, `unknown_health`, `ambiguous_launch`, `check_failed`, `review_required`, `all_reviewers_failed`, `proof_failed`) |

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

## Minimal Valid `init` Specification & Effective Defaults

```json
{
  "chain_id": "auth-hardening",
  "repo": "/path/to/repo",
  "execution": {
    "agent": "agy",
    "trust": true,
    "single_flight": "chain",
    "versioning": "none",
    "max_attempts": 2
  },
  "reviewers": [
    { "cli": "claude", "scrub_env": ["ANTHROPIC_API_KEY"], "timeout_sec": 1800 },
    { "cli": "codex", "sandbox": "read-only", "timeout_sec": 1800 }
  ],
  "links": [
    { "id": "P01", "kind": "implement", "title": "Parser hardening", "branch": "feat/p01" },
    { "id": "P01-CI", "kind": "ci-audit", "title": "CI audit", "branch": "chore/p01-ci", "depends_on": ["P01"] },
    { "id": "CLOSEOUT", "kind": "closeout", "title": "Chain closeout", "depends_on": ["P01-CI"] }
  ]
}
```

Effective defaults when omitted: `agent: "agy"`, `trust: true` (`--no-trust`
disables; `--yolo` with `--no-trust` is rejected), `yolo: false`,
`monitor_only: false`, `auto_close_prev: false`, `single_flight: "chain"`,
`block_on_open_prs: false`, `versioning: "none"`, `tag_prefix: "v"`,
`max_attempts: 2`, `watchdog_stale_minutes: 20`, `ready_alert_minutes: 5`,
`require_independent_reviewer: true`. Spec files can **never** enable `yolo`,
`auto_close_prev`, owner pre-approvals, or non-default `disposable_ignored`
entries without explicit CLI authorization flags (`--yolo`, `--auto-close-prev`,
`--owner-pre-approvals-file`, `--allow-disposable`).

## Authority, Network & Destructive Boundaries

- **Single authoritative store:** `<chain-dir>/chain.json` (mode `0600`, user-owned private directory mode `0700`, `O_NOFOLLOW` regular-file verification, single hard-link check, symlinks and raw `..` traversal rejected). `events.jsonl` carries monotonic `state_revision` and self-reconciles crash gaps (`reconciled_gap`) without duplicating sequence numbers. `carry-forward.md` is a derived view regenerated atomically from `chain.json`.
- **Bounded locking:** Nonblocking `fcntl.flock(LOCK_EX | LOCK_NB)` with 10s timeout (`code: "lock_busy"`). Zero slow external I/O (`git`, `gh`, `rex`, watch loops) runs under the lock. Both `next` and `resume` share one unified locked reservation function enforcing the global serial invariant (at most one `starting`/`running` link).
- **Hardcoded reviewer isolation:** Only `claude` (`--permission-mode plan --tools Read,Glob,Grep --` with mandatory `ANTHROPIC_API_KEY` scrubbing) and `codex` (`exec --sandbox read-only`) are allowlisted as automated reviewers. Any non-`read-only` sandbox value or unisolated CLI is rejected at `init` and every state load.
- **Network commands:** `init` (`git ls-remote --symref`), `next`/`resume` (attempt-isolated `git fetch` into `refs/session-chain/...`, optional `gh api` when `block_on_open_prs: true`), `complete` (`gh api`, isolated `git fetch`, optional `git ls-remote --tags` for `--tag`), `version-next` (`git ls-remote --tags`), `preflight --probe-auth`, and `review`. Every command runs under `run_bounded()` (multiplexed stdin/stdout/stderr, monotonic finite deadline, process-group `SIGTERM` → grace → `SIGKILL`).
- **Destructive commands:**
  - `prune` removes **only** explicitly recorded worktrees (`git worktree remove <wt>`, never global `git worktree prune`) after verifying caller CWD exclusion, attempt exit marker, fail-closed CWD occupancy (`lsof -a` or Linux `/proc`), unchanged branch tip, NUL-delimited untruncated `git status -z`, no lock, and no populated submodules; local branch deletion uses atomic `git update-ref -d refs/heads/<branch> <expected_sha>`.
  - `complete --delete-remote-branch` runs strictly **after** `done` commits durably under lock, using `--force-with-lease=refs/heads/<branch>:<verified_head_sha>`.
  - `closeout --close-tabs` (and `prune` when `auto_close_prev: true`) closes a Rex window **only** after verifying caller identity (refusing Codex's unreliable inherited `REX_BLOCK`), host/session/window/block match, attempt exit marker, fallback shell in `<chain-dir>`, single pane (`len == 1`), and verified post-close disappearance.

## Command Summary

| Verb | Key Flags | Purpose |
|---|---|---|
| `init` | `--spec <path\|-> [--repo] [--dir] [--session] [--yolo] [--no-trust] [--monitor-only] [--auto-close-prev] [--allow-disposable PATH] [--owner-pre-approvals-file PATH] [--dry-run]` | Validate spec, stage layout under lock, publish `chain.json` last (zero writes + complete policy preview on `--dry-run`) |
| `preflight` | `[--dir] [--agent] [--reviewer ...] [--probe-auth]` | Read-only toolchain/Rex/gh/reviewer check; exits `1` when required checks fail |
| `next` | `[--dir] [--link] [--no-watch] [--watch-timeout SEC] [--dry-run]` | Unified 2-phase reserve → isolated fetch → `git worktree add --no-track` from exact `base_sha` → Rex launch with bounded barrier & exit marker → observational watch |
| `ack` | `[--dir] --link ID --attempt ATT [--conversation-id ID]` | Record worker brief acknowledgment (mandatory before `complete`) |
| `check` | `[--dir] --link ID --attempt ATT --name LABEL [--timeout SEC] -- <cmd...>` | Run bounded command and register receipt + SHA-256 digest in `chain.json` |
| `review` | `[--dir] --link ID --attempt ATT --prompt-file PATH [--head-sha SHA]` | Run hardcoded read-only cross-model reviewer ladder, write immutable `reviews/rev-*/` receipt |
| `complete` | `[--dir] --link ID --attempt ATT --outcome <merged\|path_a_clean\|verified_no_change> [--pr N] [--merge-commit SHA] [--tag T] [--delete-remote-branch]` | Verify ack, review/check/merge receipts, tag policy, and carry-forward gate under lock, then optionally delete remote branch |
| `prune` | `[--dir]` | Deferred cleanup of prior completed safe worktrees (never caller CWD, atomic `update-ref -d`) |
| `block` | `[--dir] --link ID (--attempt ATT \| --operator [--reconciled-no-worker]) --reason TEXT` | Mark `blocked`, abort unreleased barrier, preserve worktree, halt chain |
| `skip` | `[--dir] --link ID --reason TEXT [--cascade-skip] [--retarget-cf TARGET]` | Operator-only `todo → skipped` with dependency & carry-forward checks |
| `pause` | `[--dir] [--reason TEXT]` | Commit `paused.active=true` and write `.pause` atomically inside lock |
| `resume` | `[--dir] [--force-retry] [--no-watch] [--watch-timeout SEC]` | Unified reservation recovering `CRASHED`/`blocked` links (reusing preserved worktree) or advancing `READY` |
| `defer` | `[--dir] --from ID (--attempt ATT \| --operator) --to <todo-id\|any> --severity <critical\|important\|minor> --summary TEXT [--ref REF]` | Record open carry-forward item (running worker required unless `--operator`) |
| `resolve` | `[--dir] --item CF-N --by ID (--attempt ATT \| --operator) --disposition <fixed\|deferred\|dropped> [--retarget TARGET] [--note TEXT]` | Disposition carry-forward item (`deferred` requires eligible future `--retarget`) |
| `version-next` | `[--dir \| --repo] [--bump minor\|patch] [--prefix v]` | Read-only remote tag candidate calculator (`--bump` defaults to chain versioning policy) |
| `watchdog` | `[--dir] (--scheduler NAME --ref ID [--replace] \| --clear)` | Register or clear single per-chain watchdog metadata |
| `status` | `[--dir] [-o json\|text]` | Read-only dashboard with overall state, pane health, screen tail, and transcript staleness |
| `closeout` | `[--dir] [--close-tabs]` | Revalidate all receipts & 0 open carry-forward under final lock, prune safe worktrees, close verified single-pane tabs when `--close-tabs`, release claim |
| `claim-release` | `[--dir] [--force-orphan]` | Atomic compare-and-delete reconciliation of stale local repo claim after verifying owner stopped |
