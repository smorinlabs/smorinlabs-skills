# Accuracy Guarantees (`G1`–`G6`) & Verdict Schema

Every sweep passes through three layers: **deterministic collection** (`collect`), **semantic-only cluster judgment** (see `subagent-brief.md`), and **mechanical invariant verification** (`verify` + `check-fresh`).

## Tier-0 deterministic pre-classification (zero LLM tokens)

Before spawning subagents, `collect` pre-classifies unambiguous windows:

| Rule | Condition | Pre-assigned bucket |
|---|---|---|
| `SELF_WINDOW` | Window contains the caller's `REX_BLOCK` | `ACTIVE_IN_PROGRESS` |
| `EXITED_ONESHOT` | Single block, `fg_pid` & `ch_pid` absent, empty `cwd`, `last_exit` recorded | `SAFE_TO_CLOSE` |
| `BLANK_SHELL` | Single idle shell block, zero commands executed (`blank_shell == true`), no anomalies, no `brot` objects, not a linked worktree | `SAFE_TO_CLOSE` |
| `LIVE_STREAMING` | Single non-shell agent block, readable transcript with `age_seconds < 60`, `program_state != "blocked"` | `ACTIVE_IN_PROGRESS` |

Any window with `tier0 != null` is omitted from `needs_semantic_audit` unless the coordinator chooses to include it for repo context.

## Hard accuracy guarantees (`G1`–`G6`)

### G1 — Fail-closed `SAFE_TO_CLOSE`

`verify` refuses `SAFE_TO_CLOSE` and auto-downgrades whenever objective collector evidence contradicts closure:

| Objective evidence observed | Automatic downgrade |
|---|---|
| `SELF_WINDOW`, transcript `age_seconds < 60`, or nested multiplexer (`herdr` / `tmux`) | `ACTIVE_IN_PROGRESS` |
| Live agent `program_state == "blocked"` modal | `BLOCKED_ON_MANUAL_STEPS` |
| `OPEN` PR on window's branch (and not `superseded_by` another window) | `ONLY_MERGING_LEFT` (then split by `G2`) |
| Solely-owned existing linked worktree on disk, owned dirty checkout, or live `brot.db` object still on disk | `ONLY_CLEANUP_LEFT` |
| Unmerged/unpushed commits ahead of `origin/<default>` (and not `superseded_by`) | `BLOCKED_ON_QUESTIONS` |

Listening localhost servers (`anomalies.kind == "listening_port"`), stuck child pollers (`stuck_poller`), and unacknowledged prompt-box drafts (`unsent_draft`) are attached as mandatory caveats.

### G2 — Mechanical `2a` vs. `2b` merge split

For every window in `ONLY_MERGING_LEFT`, `verify` ignores LLM guesswork and deterministically assigns:

- **`ONLY_MERGING_READY` (2a):** Branch has ≥1 `OPEN` non-draft PR, clean working tree, `mergeable == "MERGEABLE"`, `unresolved_thread_count == 0`, zero failing or pending checks, and zero migration collisions.
- **`ONLY_MERGING_PREP` (2b):** Any of: no open PR yet (needs commit/push/PR), dirty working tree, draft PR, `CONFLICTING` / `DIRTY` / unknown mergeability, unresolved review threads > 0, failing or pending checks, or SQLite/DB migration file collision with another open PR in the same repo.

### G3 — No heartbeat phantom-actives

TUI heartbeats refresh `program_status.updated_at` on weeks-old idle tabs. `verify` downgrades `ACTIVE_IN_PROGRESS` to `BLOCKED_ON_QUESTIONS` if a readable transcript is present with `age_seconds >= 120` and none of the following hold: `SELF_WINDOW`, nested multiplexer, or explicit `verified_active_worker: true` (set only when the auditor verified active background subagents or child worker CPU).

### G4 — 100% partition & ownership conservation

- Every live Rex window `#1..#N` must appear **once and only once** (`G4_MISSING`, `G4_DUPLICATE`, `G4_EXTRA`, `G4_INVALID_BUCKET`). `--strict` exits `1` on any `G4` violation.
- Shared worktrees (`collisions.shared_worktrees`) and shared dirty primary checkouts (`collisions.dirty_shared_checkouts`) must preserve surviving owners: closing a superseded tab sets `superseded_by` or `dirty_owned_by_other_window: true`, attaching an explicit "do not delete/clean" caveat automatically.

### G5 — Degraded-probe honesty

If a required probe fails (`unreadable` transcript, or `probes.github.status` is `degraded`/`error` for a worktree branch), `verify` forbids `SAFE_TO_CLOSE`, downgrades to `BLOCKED_ON_QUESTIONS`, and surfaces `⚠` warnings explicitly. Silent green is prohibited.

### G6 — Pre-action freshness lock & reversible backups

- `verify` records a fingerprint per window (`session_id`, `window_id`, per-block `program_state`, `program_updated_at`, `transcript_mtime`, `git_head`, `git_dirty_hash`, and per-PR `state`, `head_oid`).
- Before Phase 2 acts on any index, `check-fresh` re-reads live state and exits `1` if any target drifted.
- Before any forced worktree removal (`--force`) or `stash drop`, `backup-dirty` writes a timestamped `.patch` file to scratch.

## Verdict JSON schema

Subagents return a JSON array (or `{"verdicts": [...]}`) with one object per audited window:

```json
{
  "index": 14,
  "bucket": "ONLY_CLEANUP_LEFT",
  "summary": "All 7 template PRs merged and 5 issues closed.",
  "evidence": "PRs #8, #151, #603–#607 MERGED; worktree clean on disk.",
  "remaining": "Remove worktree and delete 5 merged local fix/* branches.",
  "superseded_by": null,
  "dirty_owned_by_other_window": false,
  "verified_active_worker": false,
  "unsent_draft_acknowledged": false,
  "caveats": [],
  "confidence": "high"
}
```

Valid `bucket` inputs: `SAFE_TO_CLOSE`, `ONLY_MERGING_LEFT`, `ONLY_CLEANUP_LEFT`, `BLOCKED_ON_QUESTIONS`, `BLOCKED_ON_MANUAL_STEPS`, `ACTIVE_IN_PROGRESS`. (`ONLY_MERGING_LEFT` is split into `ONLY_MERGING_READY` / `ONLY_MERGING_PREP` mechanically by `verify`.)
