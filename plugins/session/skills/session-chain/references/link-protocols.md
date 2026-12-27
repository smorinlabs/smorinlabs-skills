# Link Execution Protocols

Every chain worker executes inside its assigned worktree (except `closeout`,
which runs in `<chain-dir>`) and follows the shared 5-phase loop plus the
kind-specific rules below.

## Shared 5-Phase Worker Loop

1. **Acknowledge & Orient:**
   - Run `chain-ctl ack --dir <dir> --link <id> --attempt <attempt_id>` immediately.
   - Read `<chain-dir>/CHAIN.md`, `<attempt-dir>/brief.md`, and the scope files.
   - Run `chain-ctl prune --dir <dir>` to clean up prior completed worktrees whose agents have exited, and to reclaim `target/` from merged links whose agents are still open (never touches a link that is not `done`). When the chain has `cleanup_finished`, it also ends finished idle agents and closes their tabs. Do not end agents or close tabs yourself; a `skipped` entry with an `agent_exit` reason needs no action.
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
4. **Bounded Convergence Review & Merge (code-changing links):**
   - Commit clean, scoped changes — **including tracking updates** (`PROJECTS.md`, `projects/*.md`, changelog) — *before* your final `chain-ctl review` so `reviewed_head_sha == HEAD` remains exact.
   - Follow the **Phase 4 Bounded Convergence Loop** below using `chain-ctl review --dir <dir> --link <id> --attempt <attempt_id> --prompt-file <file>`.
   - Run `chain-ctl complete --dir <dir> --link <id> --attempt <attempt_id> --outcome merged --check-ready` **before** merging the PR so unreviewed bot-fix commits never merge.
   - Push explicitly (`git push -u origin <branch>`), open the PR, and drive review/CI to merge (delegating to `pr-merge-flow` / `ci-fix` when available — **skipping `pr-merge-flow` Step 8 deep review**).
5. **Complete & Advance:**
   - Run `chain-ctl prune --dir <dir>` once more. The previous link's agent is often still finishing when you start, so the first run skips it. A skipped link never blocks `complete`.
   - Run `chain-ctl complete` with the exact outcome and `--attempt <attempt_id>`.
   - **Only after `complete` exits `0`**, run `chain-ctl next --dir <dir>`.
   - **Zero post-spawn mutation:** Once `next` returns, stop immediately. Do not edit `CHAIN.md`, `chain.json`, or `carry-forward.md`, and do not delete your own worktree.

## Phase 4 — Bounded Convergence Loop (Authoritative Protocol)

This section is the single authoritative review-triage and convergence protocol for all chain links. When sibling skills `pr-merge-flow` (`references/triage.md`, `references/convergence.md`) and `ci-fix` (`references/validation-contract.md`) are installed, apply their full evidence and validation procedures; the rules below also stand alone when `session-chain` is used without sibling skills.

### Controller-Injected Envelope & Budget

- Every `chain-ctl review` call automatically wraps your `--prompt-file` inside the controller-owned Review Contract Envelope (`templates/review-prompt.md.tmpl`), attaching `changed-files.txt`, bounded `diff.patch`, and (on Round 2+) `prior-review.md` so both `claude` (`Read,Glob,Grep`) and `codex` inspect identical evidence.
- Round 1 audits `base_sha..HEAD` (or merged prior links for `adversarial-review` when `HEAD == base_sha`). Round 2+ automatically switches to **delta mode** (`prev_reviewed_sha..HEAD`), verifying closure of prior blockers and catching regressions only.
- Budgets are enforced **link-wide** across attempts (defaults: `4` rounds for `implement`/`hardening`/`custom`, `3` rounds for `ci-audit`/`validate`/`adversarial-review`; crash/block recovery does not silently refill consumed rounds). Inspect the effective envelope without mutating state via `chain-ctl review --dry-run`.

### Two-Stage Triage (Verify Before Coding)

1. **Stage 1 — Establish Evidence (Verify Before Believing):**
   - Restate each reviewer finding as a checkable claim at a specific revision (`file:line` and concrete failure mechanism).
   - Reproduce with the smallest useful test, command, or input. When local execution is impossible, trace the code path directly and record that limitation explicitly.
   - Classify each finding:
     - **Confirmed:** Evidence reproduces or proves the failure under the chain's settled Threat Model.
     - **Refuted:** Evidence contradicts the claim, or the claim conflicts with an explicit repo convention or Threat Model non-goal.
     - **Unresolved:** Reproduction was inconclusive (failure to reproduce alone is *unresolved*, never *refuted* — surface clearly rather than silently dismissing).
2. **Stage 2 — Scope & Value Classification (Confirmed Findings Only):**
   - **Fix** — Small, in-scope bug above the **Value Floor** (*"Would a maintainer, holding the repo's conventions, ask for this change unprompted?"* — always includes any required CI gate failure even if labeled Minor). Apply the minimal patch, rerun the reproducer, and confirm the intended tests actually executed (never accept a vacuous pass).
     - **Repair Strategy — Revert / Simplify First:** Whenever a finding targets **review-added code**, first evaluate whether **deleting or simplifying the speculative fix to a fail-closed invariant** closes the entire finding class more cheaply than extending it. Never introduce a speculative persistence store, retry queue, background thread, or auto-reconnect subsystem inside review fixes.
   - **Defer** — Valid, out-of-scope hardening, pre-existing defect, or work owned by another link.
     - Target a later link in this chain via `chain-ctl defer --to <future-todo-id|any>`, **or** move out-of-chain redesigns to a real tracked artifact (`PROJECTS.md` / GitHub issue per repo conventions), citing the artifact in `<attempt-dir>/report.md` (and resolving any open carry-forward item with `chain-ctl resolve --disposition external --ref <artifact-or-url>`).
     - Never pollute `carry-forward.md` with Minor style nits.
   - **Decline** — Below the Value Floor (arbitrary style/naming preferences, test-only coverage polish when production code has zero blockers, or arguable upside with high blast radius). Record a 1-line rationale in `<attempt-dir>/report.md`.
   - **Escalate (`chain-ctl block --code spec_departure`)** — Architectural redesign, breaking contract/wire change, or any unauthorized edit inside a fenced `Out of Scope` file/boundary. Never absorb silently and never waive.

### Three Hard Rules & Early-Stop Bound

- **Measure convergence in same-reviewer findings received** — never in fixes chosen. Switching fallback reviewers (e.g., `claude` → `codex`) does not count as a same-reviewer trend.
- **Arrival round never changes class:** A genuine ship-breaking Critical in Round 4 is still a fix (or escalation); a Minor style nit in Round 1 is still a decline.
- **Stop and `chain-ctl block`** as soon as **either**:
  - `completed_rounds >= max_review_rounds` (`--code review_round_cap_exceeded`), **or**
  - `convergence.early_stop_triggered == true` — two successive completed rounds tripped a divergence signal (`same_reviewer_not_decreasing`, `majority_on_review_added_code`, `cumulative_churn_high`, or `ci_audit_diff_high`) without `PASS` (`--code review_divergence_bound`).
- **Required Cap / Early-Stop Check-In Format (`<attempt-dir>/report.md`):**
  1. **Trajectory:** copy `convergence.trajectory` (round-by-round reviewer, counts, diff size, cumulative churn ratio).
  2. **Stopping question:** answer *"Is the design still being questioned, or only the churn?"*
  3. **Three concrete operator options:**
     - **Option A — Defer residue & ship:** list exact findings to defer/track externally and the receipt/head SHA for `review-budget --override-verdict` (paired with operator `chain-ctl unblock --operator` to finish shipping in the live tab, or `chain-ctl resume` if launching a fresh tab).
     - **Option B — Revert/simplify review-added machinery & run 1 capped round:** state exactly what review-added code will be removed before requesting `--grant-review-rounds 1` (via operator `chain-ctl unblock --operator --grant-review-rounds 1` in the live tab, or `chain-ctl resume --grant-review-rounds 1` in a fresh tab).
     - **Option C — Reset scope / redesign:** split or re-scope the link cleanly.
  4. Leave the worktree and any open PR intact, call `chain-ctl block --code <reason_code> --reason "<summary>"`, show the owner the `operator_recovery` note and commands it returns verbatim, and stop. **Never self-unblock:** `chain-ctl unblock` is strictly operator-only; wait for the operator to run `unblock` (continuing in this live tab) or `resume` (spawning a fresh attempt).

### Pre-Merge Gate & `pr-merge-flow` Coordination

- **Commit tracking updates before final review:** Never push `PROJECTS.md` or `projects/*.md` edits *after* `chain-ctl review`; `complete` requires exact `reviewed_head_sha == HEAD`.
- **Pre-merge eligibility check:** Always run `chain-ctl complete --dir <dir> --link <id> --attempt <attempt_id> --outcome merged --check-ready` **before** merging the PR. It verifies `ack`, cleared review verdict, receipt/prompt/output SHA-256 integrity, exact `HEAD`, and zero unresolved carry-forward items before any irreversible merge.
- **Skip double deep review in `pr-merge-flow`:** When delegating PR merge to `pr-merge-flow`, **skip `pr-merge-flow` Step 8 deep review** (even if local config sets `deep-review: always`) because `chain-ctl review` already performed the independent cross-model audit. Keep bot-thread triage, CI gates, and `--match-head-commit`.
- **Bot-fix commits during PR merge:** If `pr-merge-flow` pushes a commit fixing a PR bot or CI failure, `HEAD` changes. Re-run `chain-ctl review` and `chain-ctl complete --check-ready` on the new `HEAD` **before** merging. If the link review budget is exhausted, leave the PR open and call `chain-ctl block --code review_round_cap_exceeded` (both `chain-ctl unblock --operator` in the live tab and `chain-ctl resume` in a fresh tab safely exclude the link's own open PR under `block_on_open_prs`).

## Pilot Review Rules

**These apply only when your `brief.md` has a "Pilot Review Rules" section** (`review_rules: "pilot"` on the link). Every other link ignores this section. The owner can switch a link back while you work: if `chain-ctl review` returns `"review_rules": "standard"`, stop using these rules. Where these rules differ from Phase 4 above, these win. What clears a commit does not change: a reviewer `PASS` on the exact commit, or an owner override.

### Core-purpose test (replaces "Fix" in Stage 2)

Before fixing a confirmed finding, answer three questions in `<attempt-dir>/report.md`:

1. Is it proven, by a reproduction or a traced code path?
2. Does it break something this link promised or introduced?
3. Is it worth a commit, compared with the code it adds and the review it needs?

| Answers | Action |
|---|---|
| Three times yes, small in-scope fix | Fix it. Remove or simplify review-added code first where that closes the finding. |
| Three times yes, but the fix needs a new mechanism (store, queue, retry layer, background worker) or an out-of-scope file | Stop **before coding**. Defer it, or `chain-ctl block --code spec_departure`. |
| Any no | Defer or decline it, with one line of reasoning. |

A failing required CI gate is always fixed. The test also governs broad instructions such as "fix all valid findings". The reviewer never sees your report, so a deferral does not turn its `FAIL` into a `PASS`: use the second judgment below, or ask the owner.

### Second judgment of an unchanged commit

If a finding is wrong or below the blocking bar, do not change code to satisfy it. Put the evidence (`file:line`, test output) in the prompt file and run `chain-ctl review` again on the same commit.

- The same reviewer judges the same change once more. No other reviewer is tried. A `PASS` clears the commit.
- It uses a round, and is allowed once per commit.
- A malformed reply or an outage is not a judgment and uses no round. Read the files in `malformed_replies`, then run the same review again. When `chain-ctl` refuses more retries, block with `review_infra_failure`.
- `merge_evidence_unavailable` means the merge can no longer be shown as the reviewer first saw it, for example because the remote is unreachable. No round is used. Fix the stated cause and retry.
- If the second judgment also returns `FAIL`, no reviewer can clear that commit. Change the code or ask the owner.
- It is not available for `ESCALATED` findings or `COVERAGE: PARTIAL`. Those need the owner or complete evidence.

### Merging the default branch

Merge it, resolve conflicts, commit, then run `chain-ctl review`. Once an earlier round has covered the whole link (`COVERAGE: COMPLETE`), the reviewer sees your commits and only the hand-made part of each merge, not the work that arrived from the default branch. The controller fetches the remote default branch to prove this. If it cannot, or if a Git merge driver, merge attribute, or replacement object could disguise a hand edit, the reviewer sees the whole range as usual.

If all rounds are used, one extra round per link is allowed when all of these hold:

- the last review was a `PASS`;
- every commit since then is a merge of the default branch;
- the resolution changes at most 200 lines and no binary file, and no binary file changed on both sides.

Otherwise `review` refuses with `review_round_cap_exceeded` and gives the reason in `merge_round_refused`. Do not put other edits in the merge commit: the reviewer sees them, and they count toward the 200 lines.

### Size signals and malformed replies

- `cumulative_churn_high` and `ci_audit_diff_high` are still reported but no longer trigger `early_stop_triggered`. Treat them as a reason to demand more of new code. The other signals and the round cap still stop you.
- A reply without a valid verdict header goes to the next reviewer (except in a second judgment, which has only one) and does not use a round. Read the files in `malformed_replies`, because they can still name a real defect.

### Ask the owner once

When a decision is needed, stop the disputed work at once and let checks that are already running finish. Then make one `chain-ctl block` call whose `--reason` summarises every open question. Put the questions in `report.md` as one numbered list, each with options and your recommendation.

## Per-Kind Protocols

| Kind | Default Conditional | Allowed Outcomes | Protocol Focus |
|---|---|---|---|
| `implement` | `false` | `merged` | Implement scoped feature/project, unit+integration tests, bounded cross-model review (default cap `4`), PR + merge. |
| `hardening` | `false` | `merged` | Targeted security, edge-case, or reliability fixes with regression tests, bounded cross-model review (default cap `4`), PR + merge. |
| `ci-audit` | `true` | `path_a_clean`, `merged` | Measure CI workflow/hook durations, check flakiness, lint/test gaps, and recent failures via `chain-ctl check`. Follow **Path A** if clean, **Path B** if concrete defects/speedups found (default review cap `3`; keep Path B surgical under `ci_audit_diff_warn_lines`, default `1500` lines — defer production subsystem rewrites outside the audit PR). |
| `adversarial-review` | `true` | `path_a_clean`, `merged` | Run read-only cross-model audit (`chain-ctl review`) over recent merged links' combined diff (`audit_links` or prior `merged` links) + bounded verification (`chain-ctl check`, default review cap `3`). Follow **Path A** ONLY when `chain-ctl review` establishes `VERDICT: PASS` (zero Critical/Important/Escalated) and checks pass; follow **Path B** to fix and merge findings. |
| `validate` | `false` (`allow_no_change: true`) | `verified_no_change`, `merged` | Run end-to-end validation, benchmarks, or smoke checks via `chain-ctl check`. Record `VERDICT: NO_CHANGE` if green with no repo edits needed, or fix & merge if regressions arise (default review cap `3`). |
| `custom` | configurable | `merged`, (`path_a_clean` / `verified_no_change` if enabled) | Execute custom scope documented in `CHAIN.md` and `brief.md` (default review cap `4`). |
| `closeout` | `false` | `closed_out` (exclusively via `chain-ctl closeout`) | Runs in `<chain-dir>`. Revalidates all prior check and review clearance digests, resolves/escalates remaining `any` carry-forward items (`fixed`, `external --ref`, or `dropped`), runs `chain-ctl closeout` (with `--close-tabs` only when operator-confirmed), and presents a concise chain summary. |

## Conditional Path A vs. Path B

- **Cleared cross-model review required on `merged` and `adversarial-review` `path_a_clean` (when reviewers configured):** `chain-ctl complete` requires `chain-ctl ack` and a verified `chain-ctl review` receipt bound to the exact attempt and expected commit (`HEAD` for `merged`, `base_sha` for `adversarial-review` `path_a_clean`) with `VERDICT: PASS`, `CRITICAL: 0`, `IMPORTANT: 0`, `ESCALATED: 0`, `COVERAGE: COMPLETE` (or an exact receipt-bound owner override via `chain-ctl review-budget --override-verdict`). Malformed, contradictory, partial, or `FAIL` outputs never establish clearance; a failed repeat review clears `reviewed_head_sha` and any prior override.
- **Path A (clean — zero repo changes):**
  1. Execute required checks through `chain-ctl check --dir <dir> --link <id> --attempt <attempt_id> --name <label> -- <cmd...>` so a controller-registered passing receipt + SHA-256 digest is recorded in `chain.json` bound to `attempt_id` and `base_sha`. (For `adversarial-review` links, also run `chain-ctl review` on `base_sha` and confirm `VERDICT: PASS`.)
  2. Write measured evidence to `<attempt-dir>/report.md` containing **exactly one standalone line** `VERDICT: PATH_A_CLEAN` (or `VERDICT: NO_CHANGE` for `verified_no_change`).
  3. Keep worktree clean (`HEAD == base_sha`, zero untracked/dirty files). Open **no PR**, make **no version bump**, create **no tag**.
  4. Run `chain-ctl complete --outcome path_a_clean` (or `verified_no_change`), then `chain-ctl next`.
- **Path B (defects or actionable improvements found):**
  1. Keep fixes strictly within scope (and for `ci-audit`, strictly surgical under `ci_audit_diff_warn_lines` — defer large production refactors via `chain-ctl defer` or an external tracking item).
  2. Add regression tests, commit tracking updates, run `chain-ctl review` to `PASS`, and run `chain-ctl complete --outcome merged --check-ready`.
  3. Push (`git push -u origin <branch>`), open PR, merge cleanly (skipping `pr-merge-flow` Step 8 deep review; re-running `review` + `--check-ready` if bot-fixes move `HEAD`).
  4. Run `chain-ctl complete --outcome merged --pr <N>`, then `chain-ctl next`.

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
| Single **reviewer** provider hits auth expiry, quota, or weekly cap | Automatic fallthrough inside `chain-ctl review` to the next allowlisted reviewer (surfaces `REVIEWER_DEGRADED` in `status` after 2 consecutive failures) |
| **All** configured reviewers fail with persistent auth/quota error | **Hard stop immediately** (`chain-ctl block --code review_infra_failure`) — `chain-ctl review` refuses retries until repaired and reset via `review-budget --operator --reset-infra-failures` (plus `chain-ctl unblock --operator` to resume the live tab, or `chain-ctl resume` for a fresh attempt) |
| **All** configured reviewers fail with transient timeout/exec errors | Bounded retries (`max_transient_review_retries`, default `2`), then **hard stop** (`chain-ctl block --code review_infra_failure`) |
| Link review budget exhausted (`completed_rounds >= max_review_rounds`) | **Hard stop** (`chain-ctl block --code review_round_cap_exceeded`) with trajectory, stopping question, and 3 concrete options in `report.md` |
| Two successive rounds trip divergence signals (`early_stop_triggered`) | **Hard stop** (`chain-ctl block --code review_divergence_bound`) with trajectory, stopping question, and 3 concrete options in `report.md` |
| **Worker** live-API test/service hits `401`/`403`, quota/spend limit, or persistent `429` | **Hard stop** (`chain-ctl block --code other`) immediately — zero retry hammering |
| Disk full (`ENOSPC`, "No space left on device") | Run `chain-ctl prune` once and retry. If it still fails, **hard stop** (`chain-ctl block --code environment`) |
| Another machine condition needs repair but no design decision (missing tool, unreachable service) | **Hard stop** (`chain-ctl block --code environment`). Use `spec_departure` when a decision is needed |
| Unrecoverable build/test failure after 3 bounded fix attempts | **Hard stop** (`chain-ctl block --code build_failure`), keep worktree intact |
| Sign-Off Gate or reviewer hits unapproved spec fork, architectural redesign, or fenced `out_of_scope` edit | **Hard stop** (`chain-ctl block --code spec_departure`), state options clearly in `report.md` |
| `pr-merge-flow` escalates an architectural thread or hits convergence limit | **Hard stop** (`chain-ctl block --code pr_escalation`), leave PR & worktree for owner |
