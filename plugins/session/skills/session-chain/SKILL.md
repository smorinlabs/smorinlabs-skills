---
name: session-chain
allowed-tools: Bash, Read, Write, Edit, Skill, AskUserQuestion
argument-hint: "[create|status|next|pause|resume|closeout] [<chain-dir|slug>] [--repo <name|path>] [--dir <path>] [--session <label|id>] [--claude | --codex | --muse | --agy | --borg1] [--yolo] [--trust | --no-trust] [--monitor-only] [--auto-close-prev] [--watchdog] [--dry-run]"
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
- **Permission & trust defaults (explicitly disclosed).** Unlike
  `session-spinoff` (where `--trust` is opt-in), `session-chain` enables
  per-run CLI folder trust flags by default (`--trust`) because unattended chains
  stall on workspace trust dialogs (`codex`, `muse`, `agy`, `borg1`; `claude` has
  no interactive CLI trust flag and is surfaced by kickoff watch). Pass
  `--no-trust` to disable or `--monitor-only` to forbid any pane interaction.
  `--yolo` is **strictly opt-in** (never bundled with other choices and never
  honored from a spec file without explicit CLI `--yolo`).
- **Observational kickoff + explicit `ack`.** `chain-ctl next` uses a startup
  barrier so a worker cannot mutate state before its Rex identifiers commit, then
  runs an observational watch with **zero blind keystrokes**. Kickoff is declared
  verified only when the worker executes `chain-ctl ack` with its immutable
  `attempt_id`.
- **Finished Rex tabs stay open until `closeout`** (or opt-in `--auto-close-prev`).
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
2. **Propose the queue:** Draft the ordered link list — pairing implementation
   links with conditional `ci-audit` or `adversarial-review` links where valuable,
   and ending with a `closeout` link. Show each link's `id`, `kind`, `title`,
   `branch`, `window_name`, and `depends_on`. Confirm or adjust with the user
   (one `AskUserQuestion` at a time).
3. **Settle execution policy & owner pre-approvals:**
   - Present one crisp default policy recommendation: current agent, `--trust`
     enabled (explicitly disclosing this differs from `session-spinoff`; offer
     `--no-trust` / `--monitor-only`), `--yolo` **off** (ask separately ONLY if
     the user wants permission bypass), auto-detected cross-model reviewer ladder
     (preferring a different model family from the worker), `single_flight: "chain"`,
     `versioning: "none"`, `auto_close_prev: false`, `watchdog: false`.
   - Surface any known open design questions *before* Link 1 launches and record
     owner rulings in `CHAIN.md` (`Owner Pre-Approvals`) so workers do not stall
     at the Sign-Off Gate.
4. **Dry-run branch vs. preflight & initialize:**
   - **If `--dry-run` was passed:** skip `preflight` and real initialization; run ONLY `python3 "$CHAIN_CTL" init --spec - --dry-run` (zero writes, zero Rex mutations), present the complete effective policy and sanitized first-launch preview, and stop.
   - **Otherwise:**
     1. Run `python3 "$CHAIN_CTL" preflight --agent <agent> --reviewer <r1> --reviewer <r2>` (exits non-zero if required checks fail).
     2. Run `python3 "$CHAIN_CTL" init --spec - --dry-run` to preview the resolved `<chain-dir>`, `<worktree_root>`, effective policy, and branches.
     3. Run `python3 "$CHAIN_CTL" init --spec -` (passing `--yolo`, `--auto-close-prev`, `--allow-disposable`, or `--owner-pre-approvals-file` ONLY when explicitly authorized by the user).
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
  `STALLED_PROMPT`, `STALLED_SILENT`, `EXITED_IDLE`, `CRASHED`, `UNKNOWN`), PR,
  and tag
- Open carry-forward count and unpruned worktrees
- Next concrete action (if `READY`, `PAUSED`, `BLOCKED`, `STALLED_*`, or `CRASHED`)

### 3. `next` — Advance to Next Eligible Link

Run `python3 "$CHAIN_CTL" next --dir <chain-dir>` (with `--dry-run` if requested).
- Cleanly returns `state: "PAUSED"` or `state: "COMPLETE"` (exit `0`).
- Refuses (exit `2`) if any link is `blocked`, `starting`, `running`, or
  `AMBIGUOUS`, or if a `single_flight: "repo"` claim is held by another chain.
- Never skips past a `blocked` link.

### 4. `pause` & `resume` — Safe Intervention & Crash Recovery

- **`pause`:** Run `python3 "$CHAIN_CTL" pause --dir <chain-dir> --reason "<why>"`.
  Commits `chain.json.paused.active = true` and writes `.pause`. Active work
  finishes cleanly; the chain halts before launching the next link.
- **`resume`:** Read `references/watchdog-and-recovery.md` if recovering from
  `AMBIGUOUS` or `CRASHED`. Run `python3 "$CHAIN_CTL" resume --dir <chain-dir>`.
  - Refuses on `ALIVE_*` or `UNKNOWN` health (even with `--force-retry`).
  - Preserves `.pause` if any precondition fails.
  - Reuses the preserved worktree on crash recovery without resetting or
    discarding edits, or advances an unpaused `READY` chain.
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
   idle Rex tabs).
4. Ask the user before running `chain-ctl closeout --dir <chain-dir> --close-tabs`
   (unless they explicitly requested tab closure). If caller window identity is
   ambiguous, print the copyable `rex window close` commands instead of closing
   tabs automatically. Optionally suggest a manual fast-forward command if the
   canonical checkout is clean on `<default-branch>`.

### 6. Worker Link Execution (Inside Each Spawned Tab)

When you are a spawned chain worker reading `<attempt-dir>/brief.md`, follow
`references/link-protocols.md`:
1. Run `chain-ctl ack` immediately.
2. Run `chain-ctl prune` to clean up prior exited links' worktrees.
3. Execute the link kind's protocol, using `chain-ctl check` for verifiable check
   receipts and `chain-ctl review` for read-only cross-model reviews.
4. Disposition carry-forward items (`chain-ctl resolve`) and defer out-of-scope
   findings (`chain-ctl defer`).
5. Run `chain-ctl complete` with your `--attempt`, then `chain-ctl next`, then
   stop without mutating chain state or deleting your own worktree.

## Red Flags

| Thought | Reality |
|---|---|
| "Skip Rex tabs and implement all 5 projects in this single session" | Monolithic sessions lose isolation, skip intermediate audits, and bloat context. One worktree and one Rex tab per link. |
| "Remove my own worktree before calling `chain-ctl next`" | Deleting your active CWD breaks subsequent commands. Leave cleanup to Link N+1's `prune` or `closeout`. |
| "Edit `chain.json` directly or append my log to `CHAIN.md`" | `chain.json` is flock-guarded and revision-tracked; `CHAIN.md` stays lean (~2–4 KB). Mutate strictly via `chain-ctl`. |
| "Rex timed out during status, so the worker crashed — run `resume`" | Timeout produces `UNKNOWN`, never `CRASHED`. Uncertainty preserves the worker; inspect Rex manually first. |
| "A trust prompt appeared in scrollback, send Enter automatically" | Never send blind keystrokes. Check active bottom lines, never approve hooks/plugins/MCP/tools blindly, and send zero input under `--monitor-only`. |
| "The audit looks clean, call `complete --outcome path_a_clean` without running `chain-ctl check`" | `path_a_clean` requires a controller-generated passing check receipt bound to `attempt_id` and `base_sha`, plus `VERDICT: PATH_A_CLEAN` in `report.md`. |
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
