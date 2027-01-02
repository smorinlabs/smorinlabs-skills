---
name: session-chain
allowed-tools: Bash, Read, Write, Edit, Skill, AskUserQuestion
argument-hint: "[create|status|next|pause|resume|closeout] [<chain-dir|slug>] [--repo <name|path>] [--dir <path>] [--session <label|id>] [--claude | --codex | --muse | --agy | --borg1] [--yolo] [--trust | --no-trust] [--monitor-only] [--pre-command <cmd>] [--keep-finished] [--auto-close-prev] [--watchdog] [--dry-run]"
arguments: [action, target]
description: Create, run, monitor, pause, resume, and close out a multi-link serial chain of coding-agent sessions in Rex, where each non-closeout link (implement, ci-audit, adversarial-review, validate, hardening, or custom) runs in its own git worktree, closeout runs in the chain directory, and links advance cleanly to the next. Use when the user says "create a chain", "run these projects as a chain", "chain these in Rex", "check chain status", "pause the chain", "resume the chain", or "close out the chain". Not for spinning off one standalone side idea (session-spinoff), packaging a single cold handoff (session-handoff), listing or resuming one past session (session-agent-list), mid-flight probe-free status of one conversation (session-status), moving a live tab between Rex sessions (session-move), or triaging PROJECTS.md without launching Rex sessions (project-next).
---

# session-chain

Run a sequence of coding-agent sessions in Rex — implementation links,
conditional CI audits, cross-model adversarial reviews, validations, hardening
passes, and closeout — where each link works in its own git worktree and hands
off deterministically to the next without prompt bloat, state races, or deleted
working directories.

> **ONE WORKTREE PER LINK, ONE WRITER FOR CHAIN STATE, NEVER MUTATE THE CANONICAL
> CHECKOUT, NEVER DELETE A LIVE WORKTREE.** Uncertainty preserves the worker, its
> worktree, and its evidence: a failed observation, ambiguous timeout, or
> unverified claim never authorizes a replacement launch, a cleanup, an approval
> keystroke, or a completion transition.

## Resolving Bundled Scripts & References

Resolve this skill's canonical directory (symlink-safe) before calling
`scripts/chain-ctl` or reading `references/`:

```sh
SKILL_DIR="$(cd "$(dirname "<path-to-this-SKILL.md>")" && pwd -P)"
CHAIN_CTL="${SKILL_DIR}/scripts/chain-ctl"
```

Bundled references:
- `references/cli-interface.md` — full `chain-ctl` command flags, exit codes, authority, and error schema
- `references/link-protocols.md` — per-kind worker procedures (`implement`, `ci-audit`, `adversarial-review`, `validate`, `hardening`, `closeout`, `custom`), Path A/B rules, Sign-Off Gate, tag-collision recovery
- `references/watchdog-and-recovery.md` — opt-in watchdog recipe, health triage, crash/ambiguous-launch recovery, parallel-chain cache isolation

## Contract

- **External private state root.** Chain state lives outside the target
  repository at
  `${XDG_DATA_HOME:-$HOME/.local/share}/session-chain/<repo-slug>-<hash8>/<chain-slug>/`
  (overrideable via `--dir <path>` or `SESSION_CHAIN_DIR`), with private `0700`/`0600`
  permissions and a canonical `common_dir` hash so same-named repos never collide.
  `CHAIN.md` stays lean (~2–4 KB); `chain.json` is the single authoritative state
  file mutated strictly through `chain-ctl` under bounded `flock`; `events.jsonl`
  is append-only; `carry-forward.md` is a derived view.
- **Canonical checkout stays untouched.** Worktrees always branch from
  `git fetch origin` + `origin/<default-branch>` with `--no-track`. Never run
  automatic `git pull` on the canonical checkout.
- **Deferred worktree pruning.** Link N never removes its own worktree. The Rex
  shell wrapper relocates the fallback shell to `<chain-dir>` as soon as Link N's
  agent exits (preserving scrollback without pinning the worktree), and Link N+1's
  Orient step or `closeout` runs `chain-ctl prune` — removing a worktree only
  after proving the prior agent exited, no process holds CWD there, the branch
  tip is unchanged, and zero dirty or unexpected ignored files exist.
- **Build output does not wait for agent exit.** Interactive agents often stay
  open at their prompt, so `prune` cannot remove their worktree. For a finished
  merged link it still deletes git-ignored `target/` once the branch, commit,
  lock, and cleanliness checks pass, and reports `reclaimed_bytes`. A `target/`
  that contains another Git checkout is kept.
- **Permission & trust defaults (explicitly disclosed).** Unlike
  `session-spinoff` (where `--trust` is opt-in), `session-chain` enables
  per-run CLI folder trust flags by default (`--trust`) because unattended chains
  stall on workspace trust dialogs (`codex`, `muse`, `agy`, `borg1`; `claude` has
  no interactive CLI trust flag and is surfaced by kickoff watch). Pass
  `--no-trust` to disable or `--monitor-only` to forbid any pane interaction.
  `--yolo` is **strictly opt-in** (never bundled with other choices and never
  honored from a spec file without explicit CLI `--yolo`).
- **Bounded cross-model review convergence.** `chain-ctl review` enforces an
  atomic `pending_review` reservation, link-wide round budgets (default `4` for
  `implement`/`hardening`/`custom`, `3` for `ci-audit`/`validate`/
  `adversarial-review`), controller-generated diff artifacts (`changed-files.txt`,
  bounded `diff.patch`, and Round 2+ `prior-review.md`), an always-on Review
  Contract Envelope wrapping untrusted worker notes, and strict contiguous
  7-line verdict parsing. `complete --check-ready`, `complete` (`merged` and
  `adversarial-review` `path_a_clean`), and `closeout` all verify receipt,
  prompt, and output SHA-256 integrity plus cleared `PASS` verdict (or an exact
  receipt-bound operator override via `review-budget`).
- **Observational kickoff + explicit `ack`.** `chain-ctl next` uses a startup
  barrier so a worker cannot mutate state before its Rex identifiers commit, then
  runs an observational watch with **zero blind keystrokes**. Kickoff is declared
  verified only when the worker executes `chain-ctl ack` with its immutable
  `attempt_id`.
- **A command can run before each agent starts** (`--pre-command <cmd>`), in the
  same shell, so the agent sees what it sets; for example, an alias that loads API
  keys. If it fails, the agent does not start. Reviewers and the shell left behind
  after the agent exits do not get its variables.
- **Finished links are cleaned up once a later link has started** (new chains;
  `--keep-finished` turns it off). `prune` saves the tab's history to
  `<attempt-dir>/tab-history.txt`, quits the idle agent with its own `/exit`,
  removes the worktree and branch, and closes the tab. It leaves alone a tab that
  is busy, holds unsent text, or was reused, and a worktree with unsaved work.
  A second file, `tab-history-after-exit.txt`, holds the agent's resume command
  where it prints one.
  Automatic window closure applies single-pane, verified-idle, caller-identity
  checks and refuses split, active, remote, or unidentifiable caller windows
  (including Codex's shared app-server inherited `REX_BLOCK`).

## Workflow

Parse `action` (`create`, `status`, `next`, `pause`, `resume`, `closeout`) and
optional `target` (`<chain-dir|slug>`). If omitted, infer from the user's request
or inspect existing chains under `${XDG_DATA_HOME:-$HOME/.local/share}/session-chain/`.

### 1. `create` — Design, Preflight & Launch a Chain

1. **Resolve repo & context:** Identify the target repository (from flags,
   conversation, or `repo-finder`). Inspect `PROJECTS.md`, specs, or open
   branches to avoid branch/ID collisions and detect submodules.
2. **Propose the queue (size & fence upfront):** Draft the ordered link list —
   pairing implementation links with conditional `ci-audit` or
   `adversarial-review` links where valuable, and ending with a `closeout` link.
   - Split oversized projects (>3,000 estimated LOC or ≥4 distinct subsystems)
     into smaller sequential links, populating each link's `out_of_scope` array
     so split boundaries are fenced mechanically in `brief.md` and the review
     envelope.
   - Keep `ci-audit` scopes narrowly bounded to CI workflows, hooks, test
     runners, and flaky tests (not open-ended production refactors).
   - Set `audit_links` on `adversarial-review` links when targeting a specific
     subset of prior merged links.
   - Show each link's `id`, `kind`, `title`, `branch`, `window_name`,
     `depends_on`, and any `out_of_scope` fences. Confirm or adjust with the
     user (one `AskUserQuestion` at a time).
3. **Settle execution policy, Threat Model & owner pre-approvals:**
   - Present one crisp default policy recommendation: current agent, `--trust`
     enabled (explicitly disclosing this differs from `session-spinoff`; offer
     `--no-trust` / `--monitor-only`), `--yolo` **off** (ask separately ONLY if
     the user wants permission bypass), auto-detected cross-model reviewer ladder
     (preferring a different model family from the worker), link review caps
     (`4` implement / `3` audit), `single_flight: "chain"`, `versioning: "none"`,
     `cleanup_finished: true` (say that finished agents and tabs are closed),
     `auto_close_prev: false`, `watchdog: false`, `min_free_disk_gib: 10`. For
     repositories with large build output (Rust `target/` can exceed 50 GiB per
     link), recommend a minimum larger than one link's output.
   - If the worker needs setup first (API keys for `borg1` or `muse`, a tool
     version), offer `--pre-command <cmd>`. State that the worker can read every
     variable the command sets, that `init` runs it once as a trial, and that the
     command text is stored in plain text, so it must never contain a key.
   - Settle known design forks in `Owner Pre-Approvals` (`--owner-pre-approvals-file`)
     and confirm the **Threat Model & Non-Goals** (`--threat-model-file` if
     customizing beyond the default local/repo scope) *before* Link 1 launches so
     reviewers do not invent out-of-model requirements mid-chain.
4. **Dry-run branch vs. preflight & initialize:**
   - **If `--dry-run` was passed:** skip `preflight` and real initialization; run ONLY `python3 "$CHAIN_CTL" init --spec - --dry-run` (zero writes, zero Rex mutations), present the complete effective policy and sanitized first-launch preview, and stop.
   - **Otherwise:**
     1. Run `python3 "$CHAIN_CTL" preflight --agent <agent> --reviewer <r1> --reviewer <r2> --probe-auth` (exits non-zero if required checks fail; surface any `warnings[]` if a primary reviewer's auth is degraded even when a fallback passes).
     2. Run `python3 "$CHAIN_CTL" init --spec - --dry-run` to preview the resolved `<chain-dir>`, `<worktree_root>`, effective policy, threat model, and branches.
     3. Run `python3 "$CHAIN_CTL" init --spec -` (passing `--keep-finished` if the user wants finished tabs left open, and `--yolo`, `--pre-command`, `--auto-close-prev`, `--allow-disposable`, `--owner-pre-approvals-file`, or `--threat-model-file` ONLY when explicitly authorized by the user).
5. **Confirm & launch Link 1:**
   - Confirm launch, run `python3 "$CHAIN_CTL" next --dir <chain-dir>`, and report:
     - Rex session label/ID, window name, and copyable jump command
     - Kickoff `ack` status (if `claude` or another agent surfaces a trust prompt, inspect the captured `screen_tail` carefully — never approve hooks, plugins, MCP, or tool commands blindly; never send input under `--monitor-only`)
     - Exact `pause` and `status` commands (plus opt-in `chain-ctl watchdog` setup if `--watchdog` was requested; see `references/watchdog-and-recovery.md`)

### 2. `status` — Inspect Live Chain Health

Run `python3 "$CHAIN_CTL" status --dir <chain-dir> -o json` (or `-o text`) and
report:
- Overall chain state (`AMBIGUOUS`, `BLOCKED`, `PAUSED`, `STARTING`, `RUNNING`,
  `READY` with wait duration, or `COMPLETE`)
- Per-link status, attempts, observed health (`ALIVE_ACTIVE`, `UNACKED_IDLE`,
  `STALLED_PROMPT`, `STALLED_SILENT`, `EXITED_IDLE`, `CRASHED`, `UNKNOWN`),
  review budget (`review_rounds/max_review_rounds`), PR, `blocker_code`, and tag
- Any `anomalies[]` (`REVIEW_ROUND_HIGH`, `REVIEW_CAP_REACHED`,
  `REVIEW_CHURN_HIGH`, `CI_AUDIT_DIFF_HIGH`, `REVIEW_DIVERGING`,
  `REVIEW_EARLY_STOP`, `REVIEWER_DEGRADED`, `REVIEWER_LOGIN_FAILED`,
  `LOW_DISK_SPACE`)
- For a `blocked` link, its `operator_recovery`: a `note` to read first and
  the `commands` to run in order. Fill in any `<...>` placeholder; it marks a
  decision that belongs to the owner
- Open carry-forward count and unpruned worktrees
- Next concrete action (if `READY`, `PAUSED`, `BLOCKED`, `STALLED_*`, `CRASHED`,
  or review anomalies active)

### 3. `next` — Advance to Next Eligible Link

Run `python3 "$CHAIN_CTL" next --dir <chain-dir>` (with `--dry-run` if requested).
- Cleanly returns `state: "PAUSED"` or `state: "COMPLETE"` (exit `0`).
- Refuses (exit `2`) if any link is `blocked`, `starting`, `running`, or
  `AMBIGUOUS`, or if a `single_flight: "repo"` claim is held by another chain.
- Never skips past a `blocked` link.
- Refuses with `low_disk_space` (exit `2`, link stays `todo`) when free space is
  below `min_free_disk_gib` even after reclaiming finished links' build output.
  Report the `recovery_command` from the error details. `--min-free-disk-gib <n>`
  overrides the minimum for one launch.
- Re-checks each reviewer's login and lists failures in `warnings[]`. Relay them;
  they do not stop the launch.

### 4. `pause`, `review-budget`, `unblock` & `resume` — Safe Intervention & Recovery

- **`pause`:** Run `python3 "$CHAIN_CTL" pause --dir <chain-dir> --reason "<why>"`.
  Commits `chain.json.paused.active = true` and writes `.pause`. Active work
  finishes cleanly; the chain halts before launching the next link.
- **`review-budget` (operator-flagged, while link `running` or `blocked`):**
  Run `python3 "$CHAIN_CTL" review-budget --dir <chain-dir> --link <id> --operator`
  with `--grant <1..4>`, `--override-verdict --review-id <rev-id> --head-sha <SHA>`,
  or `--reset-infra-failures`, plus `--reason "<why>"`. When the link is
  `blocked` in a healthy live Rex tab, follow `review-budget` with `unblock`
  below to return that same live attempt to `running` without restarting the tab.
- **Pilot review rules (operator-flagged, one link, before it first launches):**
  Run `python3 "$CHAIN_CTL" review-budget --dir <chain-dir> --link <id> --operator --review-rules pilot --reason "<why>"`,
  or set `"review_rules": "pilot"` on the link in the spec. The worker then
  tests whether each finding is worth fixing, may ask the same reviewer to judge
  an unchanged commit once more, and gets one extra round for a small merge of
  the default branch. A reviewer `PASS` on the exact commit is still required.
  Show the owner any `warnings[]` it returns. Other links are unaffected.
- **`unblock` (operator-only, healthy live Rex tab):** When you interactively
  resolve a `blocked` link inside its live Rex tab (e.g., after a review cap,
  divergence early-stop, or `review-budget --override-verdict` /
  `--reset-infra-failures`), run
  `python3 "$CHAIN_CTL" unblock --dir <chain-dir> --link <id> --attempt <attempt_id> --operator [--grant-review-rounds <1..4>] --reason "<operator direction>"`.
  - Transitions the exact acknowledged, live attempt in-place from `blocked` →
    `running` (no new attempt spawned, worktree and conversation context stay
    intact).
  - Refuses if the recorded pane is exited, crashed, closed, unacked, or
    `UNKNOWN` (directing to `resume` when the tab has exited or crashed), if
    another link is active, if `single_flight: "repo"` is claimed elsewhere, or
    if unrelated open PRs violate `block_on_open_prs` (excluding this link's own
    open PR).
  - Preserves an active chain `pause` (`.pause` / `paused.active`) so the
    unblocked link can finish cleanly while `next` still halts afterward.
  - Preserves all consumed review rounds and receipts (never silently refills)
    and acknowledges a prior `review_divergence_bound` / `early_stop_triggered`
    stop so the 2-wave divergence check restarts cleanly from the unblocked
    round forward.
- **`resume` (crashed/exited tab, `READY`/`PAUSED` chain, or intentional fresh context):**
  Read `references/watchdog-and-recovery.md` if recovering from `AMBIGUOUS`,
  `CRASHED`, or a `BLOCKED` link whose worker tab has exited (or that you chose
  to exit for a fresh context). Run
  `python3 "$CHAIN_CTL" resume --dir <chain-dir>` (optionally passing
  `--grant-review-rounds <1..4>` and `--reason "<operator guidance>"` rendered
  into the recovery `brief.md`).
  - Refuses on `ALIVE_*` or `UNKNOWN` health (even with `--force-retry`) — use
    `unblock` instead when keeping a healthy live tab, or exit the tab cleanly
    first if you want a cold recovery attempt.
  - Preserves consumed link-level review rounds across crash/block recovery
    (never silently refills) and excludes the recovering link's own open PR
    under `block_on_open_prs`.
  - Preserves `.pause` if any precondition fails, and reuses the preserved
    worktree without resetting edits.
- **Skip a `todo` link (operator override):** Run
  `python3 "$CHAIN_CTL" skip --dir <chain-dir> --link <id> --reason "<why>"`
  (adding `--cascade-skip` / `--retarget-cf` when downstream links or open
  carry-forward items depend on it).

### 5. `closeout` — Verify, Prune & Clean Up Tabs

1. Verify every non-closeout link has a verified terminal outcome (`merged`,
   `path_a_clean`, `verified_no_change`, or authorized `skipped`) and every open
   carry-forward item (including `target == "any"`) is dispositioned.
2. Run `python3 "$CHAIN_CTL" closeout --dir <chain-dir>` from `<chain-dir>` (or
   the canonical repo — never from inside a worktree being pruned).
3. Present the chain summary (PRs merged, Path A clean audits, tags created,
   worktrees pruned, any skipped/dirty worktrees preserved, and the list of
   idle Rex tabs). With `cleanup_finished`, `closeout` has already closed the
   tabs of pruned links; list those it kept and why (`tabs[].reason`).
4. For tabs that are still open, ask the user before running `chain-ctl closeout --dir <chain-dir> --close-tabs`
   (unless they explicitly requested tab closure). If caller window identity is
   ambiguous, print the copyable `rex window close` commands instead of closing
   tabs automatically. Optionally suggest a manual fast-forward command if the
   canonical checkout is clean on `<default-branch>`.

### 6. Worker Link Execution (Inside Each Spawned Tab)

When you are a spawned chain worker reading `<attempt-dir>/brief.md`, follow
`references/link-protocols.md`:
1. Run `chain-ctl ack` immediately.
2. Run `chain-ctl prune` to clean up prior links, and again just before
   `complete`: the previous agent is often still busy the first time.
3. Execute the link kind's protocol, using `chain-ctl check` for verifiable check
   receipts and `chain-ctl review` for bounded read-only cross-model reviews
   (stopping via `chain-ctl block --code <reason_code>` on cap, 2-wave
   divergence early stop, or fenced-boundary escalation).
4. Disposition carry-forward items (`chain-ctl resolve`, including
   `--disposition external --ref <artifact>` for out-of-chain tracking) and
   defer valid in-chain out-of-scope findings (`chain-ctl defer`).
5. Commit tracking updates before final review, run
   `chain-ctl complete --check-ready` before merging (skipping `pr-merge-flow`
   Step 8 deep review), run `chain-ctl complete` with your `--attempt`, then
   `chain-ctl next`, then stop without mutating chain state or deleting your own
   worktree.

## Red Flags

| Thought | Reality |
|---|---|
| "Skip Rex tabs and implement all 5 projects in this single session" | Monolithic sessions lose isolation, skip intermediate audits, and bloat context. One worktree and one Rex tab per link. |
| "Keep running review rounds past the cap until the reviewer says PASS" | Runaway review loops invent speculative machinery and churn 10x+ lines. Stop at the link cap or `early_stop_triggered`, evaluate Revert/Simplify-first, and `chain-ctl block` with trajectory + 3 options. |
| "Call `chain-ctl unblock --operator` from a worker after hitting a hard stop" | `unblock` is strictly operator-only. Workers always stop via `chain-ctl block` and wait for an explicit operator decision (`unblock` in a live tab or `resume` in a fresh tab). |
| "Let `pr-merge-flow` run its Step 8 deep review after `chain-ctl review` already passed" | Double deep-review creates conflicting rubrics and extra fix-of-fix rounds. Skip `pr-merge-flow` Step 8; if a bot fix changes `HEAD`, re-run `chain-ctl review` and `complete --check-ready` before merging. |
| "Push `PROJECTS.md` after final review — it's just docs" | `complete` enforces exact `reviewed_head_sha == HEAD`. Commit tracking updates *before* the final `chain-ctl review`. |
| "Absorb a production subsystem rewrite into a `ci-audit` Path B PR" | `ci-audit` Path B stays surgical (workflows, CI scripts, flaky tests, small defects). Defer production architecture changes via `chain-ctl defer` or an external tracking item. |
| "Ignore a primary reviewer auth failure because the fallback CLI succeeded" | Silent single-provider fallback masks expired OAuth for dozens of rounds (`REVIEWER_DEGRADED` / `preflight --probe-auth` warnings). Surface and fix degraded auth early. |
| "Remove my own worktree before calling `chain-ctl next`" | Deleting your active CWD breaks subsequent commands. Leave cleanup to Link N+1's `prune` or `closeout`. |
| "Edit `chain.json` directly or append my log to `CHAIN.md`" | `chain.json` is flock-guarded and revision-tracked; `CHAIN.md` stays lean (~2–4 KB). Mutate strictly via `chain-ctl`. |
| "Rex timed out during status, so the worker crashed — run `resume`" | Timeout produces `UNKNOWN`, never `CRASHED`. Uncertainty preserves the worker; inspect Rex manually first. |
| "A trust prompt appeared in scrollback, send Enter automatically" | Never send blind keystrokes. Check active bottom lines, never approve hooks/plugins/MCP/tools blindly, and send zero input under `--monitor-only`. |
| "The audit looks clean, call `complete --outcome path_a_clean` without running `chain-ctl check` (or `review` for `adversarial-review`)" | `path_a_clean` requires a controller-registered passing check receipt bound to `attempt_id` and `base_sha`, `VERDICT: PATH_A_CLEAN` in `report.md`, and (for `adversarial-review`) a cleared `VERDICT: PASS` review on `base_sha`. |
| "Run `git pull --ff-only` in the canonical checkout before creating the next worktree" | Never mutate the canonical checkout. Always branch from `git fetch origin` + `origin/<default-branch>` with `--no-track`. |
| "Pass `--yolo` from the spec file without asking" | Permission bypass is strictly opt-in via explicit CLI `--yolo` and separate owner confirmation. |
| "Just run `git worktree prune` during cleanup" | Global pruning can remove another developer's or another chain's registrations. Remove only the verified link worktree. |
| "Write a handoff file into the worktree before opening the PR" | Use `session-handoff --inline` so stray handoff files never pollute the worktree or diff. |

## See also

- `session-spinoff` — launches a single standalone side idea in Rex (rather than sequencing a multi-link chain).
- `session-handoff` — packages a single cold handoff (use `--inline` inside chain links).
- `session-move` — relocates a live conversation tab between Rex sessions.
- `session-agent-list` — lists or finds past sessions to resume one conversation.
- `session-status` — probe-free mid-flight glance inside one conversation.
- `session-loose-ends` — sweeps ad-hoc loose ends outside a structured chain closeout.
- `repo-finder` — resolves the target repository during `create`.
- `pr-merge-flow` & `ci-fix` — drive individual PR merges and CI repairs inside links.
- `rex` — general Rex session, window, and pane control.
