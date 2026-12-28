# session-chain

Create, run, monitor, pause, resume, and close out a multi-link serial chain of
coding-agent sessions in Rex. Each non-closeout link — `implement`, `ci-audit`,
`adversarial-review`, `validate`, `hardening`, or `custom` — runs in its own git
worktree branched from `origin/<default-branch>` with `--no-track` (while
`closeout` runs in `<chain-dir>`), checks in with an immutable attempt ID,
verifies completion evidence, and advances cleanly to the next link without
prompt bloat, state races, or deleted working directories.

Chain state lives outside the target repository at
`${XDG_DATA_HOME:-$HOME/.local/share}/session-chain/<repo-slug>-<hash8>/<chain-slug>/`
(overrideable via `--dir <path>` or `SESSION_CHAIN_DIR`), keeping the canonical
checkout untouched and giving each repository a collision-proof private (`0700`
/ `0600`) state directory. `CHAIN.md` stays lean (~2–4 KB); `chain.json` is the
single authoritative state file mutated strictly through the bundled stdlib
`scripts/chain-ctl` helper under bounded `flock`; `events.jsonl` is append-only
and self-reconciling; and `carry-forward.md` is a derived view regenerated from
`chain.json`.

**Design highlights:**
- **2-phase launch with startup barrier:** `chain-ctl next` reserves the link
  in `starting` state with an immutable `attempt_id`, creates the worktree, and
  launches a waiting shell wrapper in Rex. Only after Rex identifiers are
  persisted and the link commits to `running` does the controller release the
  worker, preventing races between fast workers and launch commits.
- **Observational kickoff + explicit `ack`:** `chain-ctl` never sends blind
  keystrokes. Kickoff verification succeeds only when the worker executes
  `chain-ctl ack` with its matching `attempt_id`.
- **Deferred worktree pruning:** A link never deletes its own working
  directory. When the agent exits, the Rex wrapper moves the fallback shell to
  `<chain-dir>` (keeping tab scrollback open without pinning the worktree), and
  Link N+1's Orient step or `closeout` removes prior worktrees only after
  verifying the agent exited, zero processes occupy the worktree, the branch
  tip is unchanged, and no dirty or unexpected ignored files exist.
- **Outcome-specific verification & pre-merge check:** Merged links verify PR
  identity, REST `merged: true`, matching head SHA, remote default-branch
  reachability, and cleared cross-model review integrity; `complete --check-ready`
  validates all merge preconditions read-only *before* `gh pr merge` so
  unreviewed bot-fix commits never merge. Clean conditional links
  (`path_a_clean`, `verified_no_change`) require a controller-executed
  `chain-ctl check` receipt bound to `attempt_id` and `base_sha`, a structured
  verdict in `report.md`, and (for `adversarial-review` `path_a_clean`) a
  cleared `VERDICT: PASS` review on `base_sha`.
- **Bounded cross-model review convergence:** `chain-ctl review` enforces
  atomic `pending_review` reservations, link-wide round budgets (default `4`
  for `implement`/`hardening`/`custom`, `3` for `ci-audit`/`validate`/
  `adversarial-review`), controller-generated diff artifacts
  (`changed-files.txt`, rename-aware `diff.patch` parts, Round 2+ `prior-review.md`), an
  always-on Review Contract Envelope wrapping untrusted worker notes, strict
  contiguous 7-line verdict parsing, cumulative churn & 2-wave divergence early
  stops, and SHA-256 receipt/prompt/output verification through `closeout`.
  Operators can extend budgets or bind exact receipt overrides via
  `chain-ctl review-budget`, transition an interactively resolved live blocked
  tab back to `running` in place via `chain-ctl unblock --operator`, or spawn a
  fresh recovery attempt for an exited/crashed tab via
  `resume --grant-review-rounds --reason`, and `status` / `--watchdog` surface
  `anomalies[]` (`REVIEW_ROUND_HIGH`,
  `REVIEW_CAP_REACHED`, `REVIEW_CHURN_HIGH`, `CI_AUDIT_DIFF_HIGH`,
  `REVIEW_DIVERGING`, `REVIEW_EARLY_STOP`, `REVIEWER_DEGRADED`,
  `REVIEWER_LOGIN_FAILED`, `LOW_DISK_SPACE`).
- **Pilot review rules:** `review_rules: "pilot"` on one link makes review less
  rigid there: a test for whether a finding is worth fixing, one second judgment
  by the same reviewer on an unchanged commit, merge-aware review evidence with
  one extra round for a small merge of the default branch, size signals that
  warn without stopping, and malformed replies passed to the next reviewer. A
  `PASS` on the exact commit is still required. Links are `standard` by default.
- **Disk space and recovery:** `prune` deletes `target/` from merged links
  even while their agents stay open. `next` and `resume` refuse to launch below
  `min_free_disk_gib` (default `10`). A blocked link prints the commands that
  clear it, with a placeholder where the owner must decide, and `--watchdog` repeats the alert at growing intervals.
- **A command before each agent:** `--pre-command <cmd>` runs a command in the
  worker's shell before its agent starts, for example an alias that loads API
  keys. If it fails, the agent does not start. Its output is hidden, and its
  variables are kept from the reviewers and from the shell left open afterwards.
- **Automatic cleanup of finished links:** Once a later link has started, the
  chain saves the finished link's tab history, quits its idle agent, removes the
  worktree and branch, and closes the tab. It skips tabs that are busy, hold
  unsent text, or were reused, and worktrees with unsaved work. On by default for
  new chains; `--keep-finished` turns it off. Workers running in Codex cannot
  identify their own tab, so they skip this step.
- **Safe tab closeout & crash recovery:** Automatic tab closure enforces
  single-pane, verified-idle, and caller-identity checks (refusing split panes
  or Codex's unreliable inherited `REX_BLOCK`). Failed Rex queries always
  produce `UNKNOWN` health — never false `CRASHED` — and recovery reuses the
  preserved worktree without discarding commits or uncommitted edits, preserves
  consumed review rounds across attempts, and excludes the recovering link's
  own open PR under `block_on_open_prs`.

**Triggers on:** "create a chain", "run these projects as a chain", "chain
these in Rex", "check chain status", "pause the chain", "resume the chain", or
"close out the chain". NOT spinning off one standalone side idea
(`session-spinoff`), not packaging a single cold handoff (`session-handoff`),
not listing or resuming one past session (`session-agent-list`), not a
probe-free mid-flight glance inside one conversation (`session-status`), not
moving a live tab between Rex sessions (`session-move`), and not triaging
`PROJECTS.md` without launching Rex sessions (`project-next`).

**Arguments:** `[create|status|next|pause|resume|closeout] [<chain-dir|slug>]
[--repo <name|path>] [--dir <path>] [--session <label|id>] [--claude | --codex |
--muse | --agy | --borg1] [--yolo] [--trust | --no-trust] [--monitor-only]
[--pre-command <cmd>] [--keep-finished] [--auto-close-prev] [--watchdog] [--dry-run]`

| Flag | Effect |
|---|---|
| `--dir <path>` | Override the external XDG chain state directory (precedence over `SESSION_CHAIN_DIR`) |
| `--repo <name\|path>` | Target repository path or name |
| `--session <label\|id>` | Target Rex session label or ID |
| `--claude` / `--codex` / `--muse` / `--agy` / `--borg1` | Worker agent CLI for launched links (defaults to current agent) |
| `--trust` / `--no-trust` | Per-run CLI folder trust flags (enabled by default for unattended chains on `codex`, `muse`, `agy`, `borg1`; pass `--no-trust` to disable) |
| `--yolo` | Opt-in permission bypass (requires explicit owner confirmation and CLI `--yolo`; never silently enabled from a spec file) |
| `--monitor-only` | Forbid all pane input; surface every prompt to the operator |
| `--pre-command <cmd>` | Run a command in each worker's shell before its agent starts. `init` tries it once first. Never put a key in the command itself |
| `--keep-finished` | Leave finished links' agents and tabs open (cleanup is on by default for new chains) |
| `--auto-close-prev` | With `--keep-finished`, allow `prune` to close verified-idle single-pane Rex tabs from completed prior links |
| `--watchdog` | Configure an opt-in recurring `chain-ctl status` check alerting on `READY`, stalls, `CRASHED`, `BLOCKED`, or `COMPLETE` |
| `--dry-run` | Validate the spec and preview complete effective policy + first-launch command with zero writes or Rex mutations |

**Requires:** Rex with the `rex` CLI, `git`, Python ≥ 3.12 (or `uv`), `gh` (for
GitHub PR verification), and the selected agent CLI (`claude`, `codex`, `muse`,
`agy`, or `borg1`). Reuses sibling `session-spinoff` and `session-agent-list`
helpers automatically when the full `session` plugin is installed, and falls
back cleanly with parity safeguards if copied standalone.

## Install

| Mode | When | How |
|---|---|---|
| Plugin (recommended) | You just want to use it | `/plugin install session@smorinlabs-skills` |
| Dev symlink | You want to tweak/iterate | `git clone https://github.com/smorinlabs/smorinlabs-skills` then `ln -s "$(pwd)/smorinlabs-skills/plugins/session/skills/session-chain" ~/.claude/skills/session-chain` |
| Direct copy | No marketplace access | copy `plugins/session/skills/session-chain/` into `~/.claude/skills/` |

**Codex:** install from a terminal:

```sh
codex plugin marketplace add smorinlabs/smorinlabs-skills
codex plugin add session@smorinlabs-skills
```

**Antigravity (`agy`):** install the `session` plugin directly:

```sh
agy plugin install https://github.com/smorinlabs/smorinlabs-skills/tree/main/plugins/session
```

For development, link the cloned skill into `~/.agents/skills` (shared by
Codex, Muse, OpenCode, Antigravity, and borg1; borg1 also loads
`~/.borg1/skills`).

## Example session

> "Create a chain for P01, a CI audit, P02, an adversarial review, and closeout
> in `acme/demo-app`."
> → The skill resolves the repo, proposes the 5-link queue (`P01` implement →
> `P01-CI` conditional ci-audit → `P02` implement → `R01` conditional
> adversarial-review → `CLOSEOUT`), confirms policy and owner pre-approvals,
> runs `chain-ctl preflight` and `chain-ctl init --dry-run`, writes the lean
> external `CHAIN.md`, and calls `chain-ctl next` to launch `P01` in its own
> worktree and Rex tab. When `P01` finishes and merges, it calls
> `chain-ctl complete` and `chain-ctl next`; `P01-CI` opens in a clean worktree,
> ends `P01`'s idle agent, removes its worktree, closes its tab, runs `chain-ctl check`, completes on Path A
> without opening a PR, and advances to `P02`. At the end, `closeout` verifies
> every receipt and carry-forward item, prunes the final worktree, and
> closes its tab. It asks before closing any other tab that is still open.
