# Link Execution Protocols

Every chain worker executes inside its assigned worktree (except `closeout`,
which runs in `<chain-dir>`) and follows the shared 5-phase loop plus the
kind-specific rules below.

## Shared 5-Phase Worker Loop

1. **Acknowledge & Orient:**
   - Run `chain-ctl ack --dir <dir> --link <id> --attempt <attempt_id>` immediately.
   - Read `<chain-dir>/CHAIN.md`, `<attempt-dir>/brief.md`, and the scope files.
   - Run `chain-ctl prune --dir <dir>` to clean up prior completed worktrees whose agents have exited (never touches your own worktree).
   - If this is a recovery attempt (`attempt > 1`), run `git status` and `git log -n 5` first and preserve valid prior work.
2. **Sign-Off Gate (before heavy coding):**
   - Check `<chain-dir>/CHAIN.md` owner pre-approvals.
   - Proceed autonomously when scope, interfaces, and acceptance criteria are clear.
   - **Hard-stop (`chain-ctl block`)** if the task requires an unapproved spec departure, breaking wire/API change, or unresolved owner fork.
3. **Execute & Verify:**
   - Run builds, tests, and probes with bounded timeouts (`timeout -k 10 <sec>` / `gtimeout -k 10 <sec>`, or via `chain-ctl check --timeout <sec>`).
   - Verify no stray background processes spawned by this link remain before completing.
   - Record any out-of-scope defects found for a later link via `chain-ctl defer --to <future-todo-id|any>`.
   - Disposition every open carry-forward item targeting this link via `chain-ctl resolve`.
   - If packaging context for a PR or follow-up, use `session-handoff --inline` — never write uncommitted handoff files into the worktree.
4. **Review & Merge (code-changing links):**
   - Commit clean, scoped changes on the link branch.
   - Run cross-model review via `chain-ctl review --dir <dir> --link <id> --attempt <attempt_id> --prompt-file <file>`.
   - Fix valid Critical/Important findings and re-verify (if `HEAD` changes after review, re-run `chain-ctl review` so `reviewed_head_sha == HEAD`).
   - Push explicitly (`git push -u origin <branch>`), open PR, drive review/CI to merge (delegating to `pr-merge-flow` / `ci-fix` when available).
5. **Complete & Advance:**
   - Run `chain-ctl complete` with the exact outcome and `--attempt <attempt_id>`.
   - **Only after `complete` exits `0`**, run `chain-ctl next --dir <dir>`.
   - **Zero post-spawn mutation:** Once `next` returns, stop immediately. Do not edit `CHAIN.md`, `chain.json`, or `carry-forward.md`, and do not delete your own worktree.

## Per-Kind Protocols

| Kind | Default Conditional | Allowed Outcomes | Protocol Focus |
|---|---|---|---|
| `implement` | `false` | `merged` | Implement scoped feature/project, unit+integration tests, cross-model review, PR + merge. |
| `hardening` | `false` | `merged` | Targeted security, edge-case, or reliability fixes with regression tests, cross-model review, PR + merge. |
| `ci-audit` | `true` | `path_a_clean`, `merged` | Measure CI workflow/hook durations, check flakiness, lint/test gaps, and recent failures via `chain-ctl check`. Follow **Path A** if clean, **Path B** if concrete defects/speedups found. |
| `adversarial-review` | `true` | `path_a_clean`, `merged` | Run read-only cross-model audit (`chain-ctl review`) over recent merged links' combined diff/surface + bounded verification (`chain-ctl check`). Follow **Path A** if zero Critical/Important findings, **Path B** to fix and merge findings. |
| `validate` | `false` (`allow_no_change: true`) | `verified_no_change`, `merged` | Run end-to-end validation, benchmarks, or smoke checks via `chain-ctl check`. Record `VERDICT: NO_CHANGE` if green with no repo edits needed, or fix & merge if regressions arise. |
| `custom` | configurable | `merged`, (`path_a_clean` / `verified_no_change` if enabled) | Execute custom scope documented in `CHAIN.md` and `brief.md`. |
| `closeout` | `false` | `closed_out` (exclusively via `chain-ctl closeout`) | Runs in `<chain-dir>`. Verifies all prior receipts, resolves/escalates remaining `any` carry-forward items, runs `chain-ctl closeout` (with `--close-tabs` only when operator-confirmed), and presents a concise chain summary. |

## Conditional Path A vs. Path B

- **Cross-model review required on `merged` (when reviewers configured):** `chain-ctl complete --outcome merged` requires both `chain-ctl ack` and a passing `chain-ctl review` receipt bound to the exact attempt and worktree `HEAD` SHA whenever `reviewers[]` is non-empty. A failed repeat review clears `reviewed_head_sha` so stale reviews cannot slip through.
- **Path A (clean — zero repo changes):**
  1. Execute required checks through `chain-ctl check --dir <dir> --link <id> --attempt <attempt_id> --name <label> -- <cmd...>` so a controller-registered passing receipt + SHA-256 digest is recorded in `chain.json` bound to `attempt_id` and `base_sha`. (For `adversarial-review` links, also run `chain-ctl review` on `base_sha`.)
  2. Write measured evidence to `<attempt-dir>/report.md` containing **exactly one standalone line** `VERDICT: PATH_A_CLEAN` (or `VERDICT: NO_CHANGE` for `verified_no_change`).
  3. Keep worktree clean (`HEAD == base_sha`, zero untracked/dirty files). Open **no PR**, make **no version bump**, create **no tag**.
  4. Run `chain-ctl complete --outcome path_a_clean` (or `verified_no_change`), then `chain-ctl next`.
- **Path B (defects or actionable improvements found):**
  1. Fix the findings in the worktree, add regression tests, run `chain-ctl review` and verification checks.
  2. Push (`git push -u origin <branch>`), open PR, merge cleanly.
  3. Run `chain-ctl complete --outcome merged --pr <N>`, then `chain-ctl next`.

## Tag Collision Recovery (`versioning != "none"`)

`chain-ctl version-next` queries authoritative remote tags (`git ls-remote --tags`)
and computes an advisory **candidate tag**. Always publish with a create-only
push (never `--force`):

```sh
git tag -a "<candidate>" -m "Release <candidate>"
git push origin "refs/tags/<candidate>"
```

If another parallel chain publishes `<candidate>` first and `git push` rejects:
1. Delete the local unpushed tag (`git tag -d <candidate>`).
2. Re-run `chain-ctl version-next --dir <dir>` to obtain the next unused tag.
3. Update release metadata files (e.g., `Cargo.toml`, `package.json`, changelog), re-run verification checks, push the updated release commit, and retry the create-only tag push.

## Hard-Stop vs. Fallback Rules

| Condition | Action |
|---|---|
| Single **reviewer** provider hits auth expiry, quota, or weekly cap | Automatic fallthrough inside `chain-ctl review` to the next allowlisted reviewer |
| **All** configured reviewers in `reviewers[]` fail | **Hard stop** (`chain-ctl block`) — never ship unreviewed code silently |
| **Worker** live-API test/service hits `401`/`403`, quota/spend limit, or persistent `429` | **Hard stop** (`chain-ctl block`) immediately — zero retry hammering |
| Unrecoverable build/test failure after 3 bounded fix attempts | **Hard stop** (`chain-ctl block`), keep worktree intact |
| Sign-Off Gate hits unapproved spec fork or breaking change | **Hard stop** (`chain-ctl block`), state options clearly in `report.md` |
| `pr-merge-flow` escalates an architectural thread or hits convergence limit | **Hard stop** (`chain-ctl block`), leave PR & worktree for owner |
