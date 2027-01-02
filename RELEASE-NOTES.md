# Release Notes

## v0.45.0 — 2027-01-02

### Added

- `muse-github` 0.8.0: Muse reviews pull requests with diffs up to 200,000 bytes, instead of refusing those over 60,000. It reads a larger diff from files, and an automatic review says whether it read the whole diff. If it missed part, the review is still published and names up to 20 affected files, but the check fails. Binary files, and files marked `-diff` in `.gitattributes`, have no content in the diff: the review names up to 20 of them and the check still passes, so review those yourself. Two live reviews of 171,226 and 195,460 bytes read the whole diff in under two minutes each. Repositories that already use these workflows keep the old limit until you run the installer there again (#177).

## v0.44.0 — 2027-01-01

### Added

- `session` 0.34.0: `session-park` can save interim notes, such as decisions and research, without cluttering the repository. Notes that are fine to publish go in secret gists, one per topic, and you approve the exact files before every upload. Private notes go in approved private storage, with an optional private repository for parked work. Secret gists are unlisted, not private. Credentials are never saved (#175).
- If you decline to save something, `session-park` warns that its information will be lost and asks you to accept that. It then keeps the contents out of everything it saves. Your original file is not deleted (#175).
- A park ID such as `octo-org/octo-app/P92` finds saved notes when a link is missing. `--verify` checks that each gist is unchanged and still secret without downloading it (#175).

### Fixed

- `muse-github` 0.7.1: Muse's fix publisher and review check refuse unexpected changes staged in Git's index, which could otherwise be included in a commit unseen. No way to reach this in the shipped workflows is known. Repositories that already use these workflows keep their current copy until you run the installer there again (#135).

## v0.43.1 — 2027-01-01

### Fixed

- `session` 0.33.1: `session-observe` recognizes risky commands that a narrow pane splits across lines, such as a wrapped `git worktree remove --force`. A wrapped `gh pr merge` whose target could be read more than one way is now held for a person. This includes a command that wraps right after its PR number (#150).
- `session-spinoff` reports `unreadable` when it cannot read the new session's screen, instead of reporting it as idle (#171).
- `repo-finder` 0.4.2: `repo-index-update` no longer fails when another update is adding or removing its temporary worktree. It also tries a failed worktree removal again, and warns if the worktree stays behind (#172).

## v0.43.0 — 2026-12-31

### Added

- `session` 0.33.0 adds `session-takeover`, which continues an earlier agent session's work in the current one. Inside Rex it looks in the current Rex session first, then other Rex sessions, then saved ones; outside Rex it searches only saved sessions unless you ask for more. It always confirms which session you mean, even when only one fits. Nothing is needed from the old session, so it works when that one ran out of quota. It can then tell the old session it was taken over and offer to close its tab, without sending or discarding text typed there. Messaging and closing were tested live with Claude Code and Codex only (#168).
- `session-spinoff` can skip monitoring with `--no-monitor`, watch for a set time with `--monitor-for`, or watch until the work is done with `--monitor-until-done` (#168).

### Fixed

- `repo-finder` 0.4.1 no longer reports an incomplete search when several agents refresh the repo index at the same time. An unusable lock file is reported instead of stopping the lookup (#169).

## v0.42.0 — 2026-12-31

### Added

- `repo-finder` 0.4.0 can find a repo by what it does, not only by name. Point the optional `[index]` setting at a GitHub repo that holds your index, and the agent searches its summaries and topics. It asks before downloading the index, then keeps the copy current. Without that setting, repos are still found by name as before (#162).
- `repo-finder` also adds `repo-index-update`, an optional skill that adds, corrects, checks and reviews index entries. Reviewed wording is locked, and updates are pushed without force (#165).

### Fixed

- `repo-finder` recognizes local checkouts whose origin uses `www.github.com`, and warns that a personal account's private repos are not listed (#165).

## v0.41.0 — 2026-12-30

### Added

- `session` 0.32.0 adds `session-park` to preserve unfinished code, research and decision materials. One recovery record explains why the work matters, what failed and which decision or manual step comes next. The skill verifies saved copies before optional cleanup and keeps its reporting tab open through the final check (#163).

### Changed

- `session-loose-ends` directs requests for a recoverable project snapshot to `session-park` (#163).

## v0.40.0 — 2026-12-30

### Added

- `explain` 0.4.0 adds `video-explain` for planning and producing narrated
  explainers. Follow a worked example from the viewer's question to visible
  evidence. Reuse local Kokoro voices and check the exported narration,
  captions and key frames (#160).
- `feature-harness` 0.1.0 adds four skills to catalog, add, refine and audit
  product features and user stories in `FEATURES.md` (#142).
- `session` adds `session-sweep` to inventory agent sessions and verify
  their cleanup status (#147).

### Changed

- `project-harness` 0.4.0 connects project planning and audits to feature
  references when a repository uses `FEATURES.md` (#142).
- `muse-github` 0.7.0 defaults to `muse-ember-1.1` and preserves the ability
  to replay older audit runs when changing models (#148).
- `repo-hygiene` 0.19.0 routes cleanup of tracked pull request branches and
  worktrees through Brot, including previews of ignored files (#152).
- `session` 0.31.0 improves menu recognition, limits repeated reviews and
  adds recovery for stalled chains. It also adds optional per-link review
  rules, cleanup of completed links, launch permissions, Brot handoffs and
  setup commands before worker startup (#149, #151 through #159).

## v0.39.0 — 2026-12-19

### Added

- `session` 0.22.0 -> 0.23.0: new skill `session-chain` for creating, running,
  monitoring, pausing, resuming, and closing out multi-link serial chains of
  coding-agent sessions in Rex, backed by `scripts/chain-ctl` with private
  external state, startup-barrier launches, verifiable check/review/merge
  receipts, deferred worktree pruning, and verified single-pane tab closeout
  (#143).
- `session` 0.23.0 -> 0.24.0: new skill `session-observe` for continuously
  observing running coding-agent panes in Rex (current session sibling windows
  by default, subset, `--all`, or `--discover-pending`), approving routine
  permissions and obvious defaults via `scripts/session-observe` with `O1`–`O6`
  accuracy guarantees and hybrid policy (Option 1 for shell commands, Option 2
  conversation-scoped for narrow bookkeeping tools; opt-in live-verified
  PR/merge approvals), printing exact approval receipts and objective completion
  evidence in chat, and stopping once all watched work is verified merged and
  cleaned up (#145).

### Changed

- Repository CI: added `just ci-local` for local macOS/Linux CI parity checks
  (#144) and updated `astral-sh/setup-uv` to `v10.4.1` (#141).

## v0.38.1 — 2026-11-29

### Changed

- `reader-steps` 0.3.2 -> 0.4.0: kept the blockquote (`>`) rail on prose,
  headers, dividers, and `✓` lines while breaking every copy-pasteable shell
  command, literal `https://` URL, and long/multi-line value out of the rail
  with blank lines above and below so terminal TUIs never inject `│` gutters
  or lazy-continue payloads back into the rail. Added explicit copy-paste
  hygiene rules (one unquoted fenced `sh` block per paste-and-run unit,
  ≤~76-char lines wrapped with `\` or trailing `|`/`&&`, no `$`/`%` prompts or
  `#` comments, shell-safe path quoting, splitting before `<PLACEHOLDER>`
  dependencies, binding repeated placeholders once as single-quoted values,
  copyable `cd` when cwd matters and omitting fake directories otherwise,
  active verify commands in their own fenced blocks, bare `https://` URLs
  separated by blank lines, and one backticked UI field per bullet) and updated
  worked renders across every scale level (#139).

## v0.38.0 — 2026-11-29

### Added

- `session` 0.20.0 -> 0.21.0: added optional `--yolo` and `--trust` flags to
  `session-spinoff` (`spinoff-plan` and skill docs) for full permission+sandbox
  bypass (`claude`, `codex`, `muse`) or tool-permission auto-approval (`agy`),
  with per-run CLI folder trust using TOML 1.0 inline-table escaping on Codex
  and without mutating global user config files (#136).
- `session` 0.21.0 -> 0.22.0: added `borg1` support across the `session` plugin
  — `session-agent-list` (`session-inventory` 0.4.0), `session-recap`
  (`transcript_digest.py`), `session-spinoff` (`--borg1`, `--yolo`, `--trust`),
  `session-move`, `session-map`, `session-handoff`, docs, and tests (#137).

### Fixed

- `README.md`: corrected the header skill count to reflect all 38 skills across
  16 plugins.

## v0.37.0 — 2026-11-25

### Added

- Marketplace & `harness-kit` v0.6.0: generated Antigravity (`agy`) plugin
  manifests across all plugins and catalog index (#131).
- `factor-harness` 0.2.0 -> 0.3.0: added Antigravity (`agy`) session-start
  hooks alongside Claude Code hooks (#131).
- `project-harness` 0.2.0 -> 0.3.0: added Antigravity (`agy`) session-start
  hooks alongside Claude Code hooks (#131).
- `session` 0.19.1 -> 0.20.0: added Antigravity (`agy`) support across session
  skills (#131) and added 5–10 minute Rex kickoff monitoring and blocker
  clearing (with `--monitor-only` opt-out and `spinoff-plan watch`) to
  `session-spinoff` across `claude`, `codex`, `muse`, and `agy` (#133).

### Fixed

- `session`: hardened `session-inventory` `agy` print-flag parsing, truncated
  numeric `created_at` handling at the 64 KiB boundary, and resume quoting
  (#132).
- `repo-hygiene` 0.18.0 -> 0.18.1: hardened `ci-fix` optimize concurrency,
  path-filter, and release-PR guidance (#130).

## v0.36.0 — 2026-11-22

### Added

- `session` 0.18.2 -> 0.19.0: new skill `session-map`. It keeps a saved map of
  projects and sessions, updates it incrementally, and renders a standalone
  HTML dashboard (#127).

### Changed

- `muse-github` 0.5.3 -> 0.6.0: existing audit triage now runs through the
  Claude Code Action (#124). The setup docs record the migration's
  acceptance (#126).
- `session` 0.19.0 -> 0.19.1: the `session-loose-ends` description now leaves
  cleanup of objects registered in brot to the `brot` skill (#128).

## v0.35.0 — 2026-11-15

### Changed

- `muse-github` 0.4.0 -> 0.5.0: `muse-github-setup` installs Muse reviews
  through the official SHA-pinned Anthropic Claude Code Action, replacing the
  removed OpenCode GitHub Action. The main model and every alias route to Meta
  Muse. The generated workflows add automatic inline findings, `@muse` PR
  follow-ups, inline discussion replies, progress tracking, and a reusable
  review summary. Reviews get the runtime's read-only tools; repository edits
  stay in the separately enabled manual fix workflow. The installer migrates
  recognized legacy files, keeps existing model and fix choices and unrelated
  OpenCode configuration, and refuses modified legacy files (#119).
- `muse-github`: the setup docs record the completed migration of both
  identified consumer repositories, with live review and follow-up evidence,
  remaining limits, and rollback guidance (#123).

### Fixed

- `muse-github` 0.5.0 -> 0.5.1: fixes from the live pilot's review. The
  follow-up helper no longer refuses older PRs whose comparison base is behind
  the default branch; an advanced PR head is reported even when the Action
  fails; exact tracked data fixtures such as `x.env.json` are readable; runtime
  permission profiles reject environment, provider, and command-helper fields;
  each follow-up comment gets its own run; the installer updates exact 0.5.0
  output in place (#120).
- `muse-github` 0.5.1 -> 0.5.2: reviews and follow-ups get 24 turns instead of
  12, with the final turns reserved for the summary, because the first live
  review ran out of turns before publishing it. The finalizer logs read-only
  tool invocation and result counts, without arguments or results (#121).
- `muse-github` 0.5.2 -> 0.5.3: an inline-discussion follow-up updates its
  existing reply instead of also opening a new thread. A successful run that
  never called the comment updater publishes its final result to one new,
  read-back-verified comment, instead of leaving only the initial progress
  note. The docs record that native WebSearch can fail against Meta's
  `max_uses` handling (#122).
- `session` 0.18.1 -> 0.18.2: `session-move` review fixes. The nearest agent
  among the helper's process ancestors names the caller, so an agent started
  under Codex no longer picks its parent's tab by an inherited
  `CODEX_THREAD_ID`; a Codex caller without `CODEX_THREAD_ID` is refused. Only
  a `resume <id>` subcommand identifies a Codex conversation. A transcript
  that was replaced is read from its start, and a failed read counts as busy,
  so the old tab never closes mid-turn (#118).

## v0.34.0 — 2026-11-14

### Added

- `session` 0.17.1 -> 0.18.0: new skill `session-move`. It moves a Rex window
  from one Rex session to another on the same computer. Rex cannot move a
  window between sessions, so the skill recreates it: the same agent (Claude
  Code, Codex, or Muse), the same conversation resumed by ID, the same
  working directory, and the same window name. A waiting handoff in the new
  window resumes the conversation only after the old window has closed and
  its agent has exited, so two copies never write one transcript. The bundled
  `scripts/session-move` helper plans, arms, releases, and aborts the move,
  and refuses windows it cannot move safely (#113).
- `session` 0.14.0 -> 0.15.0: `session-recap` and `session-loose-ends` end
  with a session close-out: done versus open for this session's main work and
  small items, and a verdict to close, close out small items, or continue
  (#104).
- `session` 0.15.0 -> 0.16.0: `session-status` ends with the same close
  verdict in a compact form, built from the plan and the conversation only
  (#106).

### Changed

- `session` 0.16.0 -> 0.17.0: close-out small items read as self-contained
  blocks: what the artifact is and whether anything tracks it, and a
  recommended answer (#107).
- `muse-github` 0.2.0 -> 0.3.0: Muse review workflows mint a short-lived
  members-read App token instead of using a personal access token, with setup
  guidance from the `lost-sessions` install (#108).
- `muse-github` 0.3.0 -> 0.4.0: `install.py` requires `--codeowner` or
  `--no-codeowner` and owns a marked CODEOWNERS block. This breaks direct
  callers that passed neither flag (#109).

### Fixed

- `session` 0.17.0 -> 0.17.1: `session-spinoff` tabs fall back to a shell
  prompt when the agent exits, instead of closing (#111).
- `session` 0.18.0 -> 0.18.1: `session-move` self-moves under Codex find the
  caller's tab by `CODEX_THREAD_ID`, because Codex commands inherit another
  tab's `REX_SESSION` and `REX_BLOCK`. A self-move whose Rex pane runs another
  agent or conversation is refused. Codex and Muse moves wait for the agent's
  own turn-end record, because Muse's transcript stays quiet for up to 24 s
  while it reviews its answer (#116).
- `session`: the launch wrapper runs under a Bourne-family shell (`/bin/zsh`
  when `$SHELL` is fish, tcsh, or nushell), and `spinoff-plan` recognises
  Muse's `muse-bin-<version>` process (#113).
- `muse-github`: `install.py` prints the rendered model, and the setup docs
  close the gaps from the `bitrot-sanitation-skill` install (#114).
- `muse-github`: fix preparation matches dotenv file names, not data fixtures
  such as `*.env.json`. A real secret saved under such a name is no longer
  caught by its name (#115).

## v0.33.0 — 2026-11-13

### Added

- `session` 0.13.1 -> 0.14.0: new skill `session-spinoff`. It takes an idea
  that comes up mid-session (a bug, feature, or fix, often in another repo)
  and launches it in a fresh Claude Code, Codex, or Muse agent in a Rex tab,
  on a new worktree from `origin/<default-branch>`, with a self-contained brief
  as the agent's first prompt. Placement is asked every time: Rex sessions are
  tiered by facts (a tab started in the target repo, or an agent whose recent
  transcript shows work there) and ordered within a tier by label relevance.
  The skill confirms the launch directory, verifies after launch that the
  agent runs there, and prints the command that jumps to the new tab. The
  bundled `scripts/spinoff-plan` helper gates the flags, takes a read-only Rex
  snapshot, and builds the commands (`--dry-run`) (#103).

### Changed

- `session-handoff`: its description now excludes launching a side idea in a
  new Rex tab, which `session-spinoff` covers (#103).

## v0.32.3 — 2026-11-12

### Added

- Native Codex marketplace at `.agents/plugins/marketplace.json`, generated
  by harness-kit v0.4.0 (pinned from v0.3.1). It lists all 16 plugins with
  install policy `AVAILABLE` / `ON_INSTALL` and category `Developer Tools`,
  under the title "smorinlabs skills". Before this, Codex read
  `.claude-plugin/marketplace.json` as a compatibility fallback (#101).

### Fixed

- Codex install docs: `README.md` and `docs/skills/*` now give
  `codex plugin marketplace add smorinlabs/smorinlabs-skills` and
  `codex plugin add <plugin>@smorinlabs-skills` (tested with codex-cli
  0.167.2) instead of registering a local clone in `~/.codex/config.toml`.
  The local clone stays as the development path (#101).

## v0.32.2 — 2026-11-11

### Fixed

- `session` 0.13.0 -> 0.13.1: `session-inventory` reads OpenCode's
  `session_v2` table, which newer OpenCode releases write instead of
  `session`. Before this, every OpenCode session created since the change was
  missing from `session-agent-list`. A row that exists only in the old
  `session` table is listed with `resume_blocked: legacy_only`, no resume or
  export command, and counted in `sources.opencode.legacy_only`. An OpenCode
  v2 fork (`fork_session_id`) keeps `fork` lineage and stays listed (#99).

## v0.32.1 — 2026-10-21

### Changed

- `muse-github` 0.1.1 -> 0.2.0: `muse-github-setup` keeps
  `muse-spark-1.3-contributor` as the default and installs another listed
  model only on the owner's explicit request. The installer's `--model`
  option accepts `muse-spark-1.3-contributor`, `muse-spark-1.3` (standard
  tier, no training on submitted content) or `muse-wonder-1.0`, and writes
  the chosen model to every template location. Unlisted models, and changing
  the model on an already-installed repository, are refused (#96).

## v0.32.0 — 2026-09-28

### Changed — breaking: the marketplace is now `smorinlabs-skills`

- The repository moved from `smorinlabs/smorinlabs-harness` to
  `smorinlabs/smorinlabs-skills`, and the marketplace name changed to match.
  Every plugin id changes from `<plugin>@smorinlabs-harness` to
  `<plugin>@smorinlabs-skills`. Old GitHub URLs redirect.
- **Claude Code:** re-add the marketplace under its new name:

  ```
  /plugin marketplace remove smorinlabs-harness
  /plugin marketplace add smorinlabs/smorinlabs-skills
  ```

  Then reinstall each plugin as `<plugin>@smorinlabs-skills`.
- **Codex:** rename the `[marketplaces.smorinlabs-harness]` table to
  `[marketplaces.smorinlabs-skills]`, and rename each
  `[plugins."<plugin>@smorinlabs-harness"]` table to
  `[plugins."<plugin>@smorinlabs-skills"]`.
- The sibling private marketplace `smorin-harness` is now `smorin-skills`;
  links to it were updated.
- CI now fails if either old repository name appears in a live file
  (`scripts/check-no-old-name.sh`); dated history keeps the old names.
- `repo-hygiene` 0.17.0 -> 0.18.0: `dependabot-sweep` saves one complete
  report and repeats it inline, with a recommendation for every remaining
  item; records follow-ups durably; separates technical blockers, execution
  stops, and owner holds; ties dependency receipts to the evaluated PR; and
  bounds admission by worker capacity, batch size, and deadlines (#94).

## v0.31.1 — 2026-09-28

### Changed

- `clear-decision-communication` 0.5.0 -> 0.7.1: decision briefs now ground the
  reader from the situation, through the moving parts, down to evidence. They
  say whether a question is substantive or about process, and a process
  question names the substantive question underneath it. A new F22 process
  view shows what waits on what. At T2 and above every option states its cost
  and reversal, and a runner-up line says when the strongest alternative wins
  (#89).
- `clear-decision-communication`: complexity, not change type, now decides
  whether a question carries a visual. The visual precedes the question, and a
  simple ask carries none. Per-option path diagrams go in question previews
  when the tool supports them (#90).
- `clear-decision-communication`: an action that has not happened is stated as
  a next step, never as in progress or done. T1 briefs have a five-part
  recipe, and the T1 target moves to about 100 words to match the skill's own
  example (#91).
- `question-walkthrough` 0.2.2 -> 0.3.0: a complex question's pre-read carries
  a framed ASCII visual under the same trigger (#90).
- Five new behavioral evaluation cases (26-30), with blind validation: before
  2/7, after 5/7 (`docs/validation/clear-decision-communication-0.7.1.md`).

## v0.31.0 — 2026-09-27

### Added

- `repo-hygiene` 0.17.0 adds a durable Dependabot sweep core and CLI with
  saved run state, repository worker leases, bounded dispatch, and crash recovery.
- Worker briefs and evaluations share saved per-repository permissions.
- The `sweep_merge.py` merge wrapper refuses a PR whose latest commit differs
  from the classified and approved commit.
- `session` 0.13.0: `session-agent-list` now covers Muse and OpenCode beside
  Claude Code and Codex, through a new bundled read-only `session-inventory`
  CLI (stdlib Python, CLI Design Standard minimal tier; 37 fixture tests).
  Cards show each tool's own session name next to the UUID (format spec
  element 22), mark sessions running right now as `live` — with no resume
  command, since resuming would put two writers on one transcript — and the
  listing filters with `--tool` and `--live`. Codex and OpenCode subagent
  and guardian threads are hidden and counted.

### Changed

- `clear-decision-communication` 0.5.0: every rule has one home. `SKILL.md`
  is the workflow spine (6,075 -> 4,346 words) and points to the one reference
  that holds each detail, with an explicit read instruction at each step; new
  `references/evidence.md` holds evidence status, claim support, and
  measurement reporting. Mirrored tables and the five overlapping pre-send
  checklists are gone, and the verbatim source framework moved to
  `docs/superpowers/specs/`. Blind parity evals: baseline 23/25, refactor
  24/25.

### Fixed

- Matched baseline controls take precedence over runner and network failure
  signatures when diagnosing failed checks.
- Merge-queue policy refusals require fresh policy evaluation instead of
  being recorded as accepted queue entries.
- Failed or pending CI discovered after owner approval can be collected as
  technical holds, releasing the repository lease for later work.
- Successful-check counts exclude skipped jobs.
- Delivery reports distinguish merged PRs from dependency updates delivered
  through merged replacement PRs.
- Store transactions preserve complete scope across crashes, serialize ID
  allocation, and reject returns from superseded workers. Recovery of another
  session's attempt requires explicit confirmation that its writers stopped.
- Required checks with a specified producer cannot fall back to unattributed
  commit statuses. Delegates preserve the earliest inherited deadline.
- Approval lists include linked replacements. Evaluated heads are saved, and
  approvals for a different head are revoked before another worker is issued.

## v0.30.0 — 2026-09-26

### Added

- `session` 0.12.0: `session-status` draws an ASCII kanban board of what's
  left when work runs in parallel, five or more items remain, or stated
  dependencies decide the order. Columns follow the plan's own status words,
  defaulting to NOW / NEXT / LATER / BLOCKED; parallel work renders as
  swimlanes, and done work stays one rolled-up line.

### Changed

- `clear-decision-communication` 0.4.0 gives every decision option one name:
  options render as bullets led by their stable ID
  (`- Q1.A (Recommended) <action>.`), replies become `A` or `Q1.A`, and the
  T1 example is one rendered block with a table mapping each line to the
  reader question it answers.

## v0.29.0 — 2026-09-22

### Fixed

- Shared skill references now resolve under symlinked placements, bare
  per-skill copies, and lexical path computation across 9 plugins (34 skills):
  cites are spelled relative to the citing file, 11 skills gain a "Resolving
  shared references" section, and copied artifacts carry destination tests.
  Minor: `project-harness` 0.2.0, `factor-harness` 0.2.0, `use-html-theme`
  0.12.0. Patch: `fusion-runner` 0.3.1, `document-merge` 0.1.3,
  `repo-hygiene` 0.16.1, `clear-decision-communication` 0.3.2,
  `clear-technical-communication` 0.2.4, `muse-github` 0.1.1.

### Changed

- `guided-research` 0.2.0 names a new research index after the repo's own
  instructions file: `research/AGENTS.md` when the repo has no root `CLAUDE.md`
  (Claude Code v2.1.277+ and Codex both load it), otherwise `research/CLAUDE.md`.
  An existing index keeps its name, and the skill never creates both files.

## v0.28.0 — 2026-09-20

### Added

- `muse-github` 0.1.0 adds the `muse-github-setup` skill: organization-member
  Muse Spark PR feedback and optional manual fix PRs via the OpenCode Action.
- `repo-hygiene` 0.16.0 adds the `dependabot-sweep` skill: clears open
  Dependabot PRs across configured GitHub orgs with one discovery search per
  org, a sweep gate, and one subagent per repo-with-PRs delegating red CI to
  `ci-fix` and involved merges to `pr-merge-flow`. Merges run through a
  bounded SHA-pinned helper with defer/quarantine semantics (24 fixture
  tests); validated by two live pilot sweeps (26 merged, 8 deferred).

## v0.27.0 — 2026-09-15

### Added

- `repo-hygiene` 0.15.0 adds Windows diagnostics for pushed revisions and local
  execution of unpushed worktree files. Windows discovery requires a matching
  workflow job, delegates Fusion operations, reports preparation gaps, and
  compares full remaining feedback cost. Receipts bind source, account, selected
  tests and artifacts. Filtered diagnostics remain separate from required CI.
- `fusion-runner` 0.3.0 adds fresh checksum-verified one-job runner programs,
  guarded retirement, explicit baseline reset routing, and local commands under
  a verified standard Windows account. A separate maintenance identity can
  supply the fixed read-only service/process inventory that Windows denies to
  a standard SSH network token.

### Fixed

- Image creation now prepares standard-account SSH and verifies both accounts
  before clean capture. Startup verifies existing access. A reset acceptance
  check cannot conceal missing image settings by repairing them afterward.
- Native Arm64 validation covered failing and repaired local source, unchanged
  test selection before and after reset, timeout and empty-selection rejection,
  stale-source collection, and signed-out ordinary reboot access. Fresh Windows
  installation and persistent-runner reboot testing remain outside this delivery.

## v0.26.0 — 2026-09-15

### Added

- **`fusion-runner` 0.2.12, a new plugin.** Two skills for a Windows GitHub
  Actions runner in VMware Fusion on a Mac. `fusion-runner-setup` walks the
  Broadcom download and Windows installation, verifies the Windows login,
  records each setup checkpoint, keeps a reusable Windows baseline distinct
  from the working VM, and ships hosted-compatibility smoke tests that
  compare the VM with GitHub-hosted Windows. `fusion-runner-run` starts,
  checks, and gracefully stops the configured VM, verifying GitHub readiness
  separately from VM power and preserving the working VM's files.
- **`repo-hygiene` 0.14.1 — a filtered CI diagnostic can no longer wear the
  required check's name.** `ci-fix`'s filter-input rendering gives the job a
  guarded conditional name, `<job> (diagnostic)`, that applies exactly when
  filtering is active; a push or pull-request run keeps the unfiltered name,
  so any required status check keeps matching it. Verified on real runs. The
  rendering also carries a concurrency group that supersedes a pull request's
  stale run on the next push, with every other run in a group of its own,
  because GitHub keeps at most one pending run per group and replaces it on
  arrival (reproduced, then verified fixed with three rapid dispatches).

### Changed

- `repo-hygiene` 0.13.0 shares repair validation between `ci-fix` and
  `pr-merge-flow`: verify bot claims, verify fixes and intended test selection,
  prefer failing/affected checks, and apply the approximately 30-second shortcut
  to a measured complete local bundle. Full steps require an affected-behavior
  reason; unrelated sweeps, broad audits and repeated commit approvals are removed
  from the default repair path.
- CI inventory preserves guards, environments, tag filters and effective step
  context. Version-2 timing records require `--context` for command/scope/environment
  compatibility; old samples are retained but not reused as current measurements.
  Linux runner discovery/ranking remains available.
- Required CI is reconciled against expected checks and evaluated revisions.
  Filtered diagnostics remain supplemental; skip markers and empty trigger
  commits no longer stand in for full coverage. PR repair pushes restart review
  collection, reopened threads receive a new disposition when needed, and merges
  are bound to the reviewed head. Optimization advice preserves supported coverage.
- `repo-hygiene` 0.14.0: `pr-merge-flow` merges by default once the required
  gates pass, treats the merge flow as draft approval, verifies queued merges,
  cancels a merge invalidated at its deadline, and requires inline, scoped
  cleanup recommendations after a merge.
- `clear-decision-communication` 0.3.1: decision drafts are evaluated against
  a separately executed review of their sources, retained evaluation captures
  are verified against their original hashes, evidence boundaries are
  preserved in comparisons, options are made concrete with their evidence
  scoped, and concrete context and scope are restored to decision requests.
- `clear-technical-communication` 0.2.3: concrete context and scope restored
  in decision requests, shared with the change above.

## v0.25.0 — 2026-09-10

### Added

- **`repo-hygiene` 0.12.0 — `ci-fix` reproduces Linux jobs in whatever is
  already on the machine.** A new `scripts/detect_runners.py` surveys podman,
  docker, lima, act and the devcontainer CLI and writes
  `~/.config/ci-fix/runners.toml`. The survey is read-only — it starts no VM,
  pulls no image, installs nothing — and ranks by what the machine already
  has: installed beats absent, since starting a stopped runner is one command
  while installing is a download; an image or VM already on disk beats one
  that must be fetched, so a stopped lima holding a VM outranks a running but
  empty podman; and only then does the order podman → lima → docker decide,
  with podman leading as the easiest (rootless, licence-free, docker's CLI)
  and lima the right answer when a job needs a full VM. act sits above them
  but is a driver, ready only when a runtime is. A machine with nothing
  installed is told the easiest thing to get, not the best, and
  a hand-written `pinned` value overrides the ranking and survives
  `--refresh`. Architecturally this adds no rung: a Linux runner changes
  *where* rungs 0 and 1 execute, so every floor and cap from 0.11.0 holds,
  and `CI is the lab` now means no local path exists at all. `ladder_plan.py`
  gains `--local-env container`, which doubles a step's CI-proxy estimate for
  its first run in a container and defers to the ledger afterwards.
  `references/local-runners.md` carries the podman/docker, act and lima
  recipes, the toolchain-to-image map and the architecture rule. Every start,
  pull and install is one AskUserQuestion, and a decline is recorded.

## v0.24.0 — 2026-09-10

### Added

- **`repo-hygiene` 0.11.0 — `ci-fix` isolates only where it pays, with a
  floor per level.** A new `scripts/ladder_plan.py` computes the entry rung
  and the remote mode from the duration profile. Locally (isolating costs
  seconds): a failed step expected over `--isolate-local` (30s) runs its
  failing IDs first, a shorter one runs whole; the whole step (rung 1)
  always runs when expected within a 10-minute cap and is asked about once
  above it. In CI (isolating costs a marked commit, a dispatch, and a
  second cycle): a plain push is both rung 2 and rung 3 unless CI is the
  only place the failure can be seen and the job is expected over
  `--isolate-remote` (5m); then the failing workflow is dispatched alone
  with only the failing tests through a `workflow_dispatch` filter input,
  with a one-time offer to add the input (`references/filter-input.md`,
  newline-split through `env:`, never `${{ }}` in `run:`, empty input runs
  the whole suite). Whole-workflow dispatch without a filter is gone from
  the fix path (runner minutes, not time). Local durations are
  recorded by `scripts/local_ledger.py` in a machine-level ledger so later
  fixes decide from local numbers. The profile reports runs per workflow and
  tops up starved workflows from their own listing; two workflow files with
  one `name:` are keyed by path and an unattributable run is reported as an
  ambiguous join. `extract_failures.py` reads vitest and cargo-nextest logs
  and recovers a pytest ID with an unmatched `[`. `--update-versions` and the
  pin audit name a replacement tag only after `git/refs/tags/<tag>` returns
  it (the `setup-uv@v10` lesson).

## v0.23.0 — 2026-09-09

### Added

- **`repo-hygiene` 0.10.0 — `ci-audit` is now `ci-fix`, and it fixes CI.**
  Every run measures first: the last successful runs are profiled through the
  REST jobs endpoint into per-job medians, queue wait, slowest step, a
  slow/fast/unmeasured class against `--slow-threshold` (default 2m), and a
  data-derived CI wait bound. Fix mode triages each red job, extracts the
  failing test IDs from the job log (pytest, jest, cargo, go; shell-safe
  quoted), reproduces before editing, and verifies up a ladder: the isolated
  tests locally, the failed step locally, a local sweep of every other fast
  job, then a push that dispatches only the failing workflow through
  `workflow_dispatch` with the fix commit carrying `[skip ci]` (the isolated
  tests again when the workflow declares a filter input), then every run on
  the pushed commit. Done means every job green on the last pushed commit.
  Then it offers once to add the failed check as a lefthook or pre-commit
  hook, staged by its measured duration. `--audit` reports only; `--optimize`
  dispatches a read-only sub-agent that returns ranked, evidence-backed speed
  changes without applying them. Three stdlib scripts (`ci_profile.py`,
  `extract_failures.py`, `workflow_inventory.py`), 55 tests with real
  fixtures, an end-to-end run on a scratch PR. `docs/skills/ci-audit.md` is a
  redirect stub. This repo's CI workflow now declares `workflow_dispatch`.
  (PROJECTS P42, P45 PR-1; PRs #49, #55)

### Changed

- **`clear-decision-communication` 0.2.0.** Addresses review CDC-01 through
  CDC-12: silence and skip preserve existing authorization; changed options
  receive a new question ID; decision-relevant checks finish before approval;
  missing human-supplied facts have an information-request path; delivery adapts
  to the available tool; resolved uncertainty can lower the final tier;
  length targets preserve material caveats; verbatim Unicode stays exact;
  neutral choices carry no recommendation marker; retry waiting is separated
  from total runtime; the pre-send check precedes delivery; reusable behavioral
  scenarios accompany a runner that separates process results from semantic
  grading. The original design record remains historical context. (PROJECTS P43)
- **`repo-hygiene` `pr-merge-flow`.** Routes every failing check-run (build,
  test, lint, coverage, workflow config) to `ci-fix`, not only build and test
  failures; reviewer-unavailable commit statuses stay excluded.
- **`session` 0.11.2.** `session-recap`'s red-CI prompt names `ci-fix`.

## v0.22.0 — 2026-09-08

### Added

- **`clear-decision-communication` plugin (0.1.2).** Decision requests from an
  agent to a human during a run, as inline ASCII text: a gate that refuses to
  ask for facts or for anything already authorized; seven diagnostic axes sized
  into three tiers (Confirm, Compact brief, Full brief) with length signals and
  caps; representation chosen from the change type out of a 21-form ASCII
  catalog (F1–F21, including the span chart, layer stack, containment boxes,
  decision tree, threshold on a scale, and a general tree); a six-question
  brief rendered decision-first with verified, inferred, assumed, and
  not-verified evidence told apart; numbered questions and lettered options
  (`Q1.A`) with the recommended option always A and a runner-up condition; a
  silence default that is always the most reversible option; plain text
  canonical with a derived dialog rendering behind the two-turn gate; decision
  records keyed by question ID. Self-contained: synthesizes the owner's
  decision-communication framework with the clarity rules and the two
  standards (ISO 24495-1, ASD-STE100) behind `clear-technical-communication`
  and the text forms of `show-me`; names no other skill; never produces HTML.
  Marketplace goes from 13 plugins / 30 skills to 14 / 31. (PRs #50, #51, #52;
  PROJECTS P43)

### Changed

- **Every skill description rewritten to an action-scoped trigger** (P41):
  what it does, "use when" a concrete action or event, "not for" at most one or
  two sibling collisions; `when_to_use` folded into `description`. Claude Code
  caps the skill listing and drops long descriptions first, and Codex
  truncates them, so a description that is invisible cannot route. Thirteen
  plugins patch-bumped: design-by-elements 0.1.1, document-merge 0.1.2,
  explain 0.3.3, factor-harness 0.1.2, guided-research 0.1.1, project-harness
  0.1.4, question-walkthrough 0.2.2, reader-steps 0.3.2, repo-finder 0.2.2,
  repo-hygiene 0.8.1, session 0.11.1, use-html-theme 0.11.1,
  clear-technical-communication 0.2.1. (PR #47)
- **`clear-technical-communication` 0.2.2.** The description no longer claims
  "make a decision request actionable"; a Not-for clause routes an agent's own
  in-run decision request to `clear-decision-communication`. The
  decision-request template in the body stays for human-authored drafts.
  (PR #50)

## v0.21.0 — 2026-08-12

### Added

- **8 skills adopted from the private harness.** `clear-technical-communication`
  (reader-centered review and rewriting of technical communication),
  `design-by-elements` (element-by-element prototyping of an artifact's form),
  `document-merge` (verifiable consolidation of overlapping documents), and the
  five `session-*` skills — `session-recap`, `session-loose-ends`,
  `session-handoff`, `session-status`, `session-agent-list` — as the new
  `session` plugin. Marketplace goes from 9 plugins / 21 skills to 13 / 30.
- **pytest job in CI.** `plugins/repo-finder/tests/` shipped tracked tests that
  nothing ran; `just test` and a `pytest` CI job now cover them, plus the new
  `tests/test_transcript_digest.py` — 36 tests total.

### Changed

- **`session-handoff` effectiveness log is now opt-in and user-scope.** It
  appends to `~/.claude/session-handoff/effectiveness.md` only when that
  directory already exists, and never creates it. Previously it wrote inside
  the skill's own directory, which mutates an installed plugin. Create the
  directory once to opt in.

## v0.20.0 — 2026-08-09

### Added

- **use-html-theme 0.11.0 — html-codesign wizard-by-default view +
  plain-language digest.** The codesign page now opens as a step-through
  wizard: one question per screen, explicit Next/Back with a
  "Question N of M" progress line and clickable answered/skipped dots, and
  a last-step "Finish → review" that lands on the list view with every
  section folded. A Wizard|List control-bar toggle reaches the classic
  full-list view and back at any time, resuming the exact question. The
  spec's optional `defaultView` ("wizard" when absent) can open small
  pages in list view; everything after open is DOM-only view state, so
  identical picks export identically from either view. Every question is
  now required to be self-explanatory in clear, plain language —
  `clear-technical-communication` is applied when installed, with an
  embedded digest in the skill as the fallback proxy.

## v0.19.0 — 2026-08-08

### Added

- **repo-hygiene 0.8.0 — pr-merge-flow `--one-pass`.** A single-pass override:
  run one triage/fix pass over the threads present, skip the step-5 re-review
  cycle entirely, and always end as a ready-report — never merging, because
  merging straight after a push without re-checking would merge over reviews
  still being written. It composes with any end mode (`--auto`/`--confirm`
  endings downgrade to the ready-report) and answers the "fix all the comments,
  just don't start another round" case that previously needed a repo-sticky
  `cycle-bound: 1` pref plus a check-in answer. The step-3 ledger rule gains a
  one-pass carve-out — the work set is fixed at the pass's inventory, and a
  final fully-paginated refresh at the exit boundary reports late arrivals as
  open rather than triaging them (PR #37; the refresh itself came from the
  PR's own Copilot and CodeRabbit review round).
- **repo-hygiene 0.7.0 — pr-merge-flow auto-mode consent.** An arming line
  printed every run naming the resolved mode, its source, and what it
  authorizes; a one-question arming confirmation when `auto` resolves from the
  prefs file (an explicit `--auto` flag is current consent and never asks); and
  a provenance gate that ignores the authority keys of a git-tracked prefs file,
  since a repo-shipped file is someone else's consent, not the user's (PR #33).

### Fixed

- **`argument-hint` backfilled fleet-wide across 7 skills** — repo-hygiene
  0.7.1/0.7.2, explain 0.3.2, use-html-theme 0.10.1. Flags documented only in
  SKILL.md body prose are invisible to the CLI's `/`-menu, so tab-completion
  had nothing to show for skills that honored the flags correctly when typed by
  hand (PRs #34, #35).
- **Local pre-commit now mirrors CI's static-checks job** — personal-path,
  private-tooling, and docs-placeholder scrubs run via lefthook, closing the
  gap where a violation passed locally and failed in CI (PR #35).

## v0.18.0 — 2026-07-27

### Added

- **repo-hygiene 0.6.0 — pr-merge-flow convergence guardrails.** Scope-gated
  triage of every valid finding (fix / defer / decline / refute / escalate)
  with a value floor; per-wave trajectory measurement with a ratcheting bar
  (findings-received, never fixes-chosen); a check-in with three endings
  (continue until clean · merge and defer the residue · pause for redesign);
  deferral destinations detected from repo evidence (`defer-target` pref);
  new `references/convergence.md`; seven new/split Red Flags rows. Grounded
  in eleven measured review episodes across four repos (PR #31; auto-mode
  consent question deferred to #32).
- **use-html-theme 0.10.0 — vendored `_shared` references and html-explain
  validation.** P33 close-out: `references/_shared` vendored into both page
  skills, `validate.py` extended to the html-explain scaffold with
  content-depth checks, preview-template updates (PRs #26–#28).

## v0.17.1 — 2026-07-26

### Fixed

- **html-codesign 0.9.1 — the gate's worked example no longer demonstrates the
  violation it forbids.** The example in the preflight ended with
  *"Generate it for these four?"* appended to the question list — inside the
  pre-read block. Eleven lines below, the same file rules that the pre-read
  **ends its turn, with no tool call of any kind after it**, and that the ask
  belongs in the dialog's option labels. An agent follows the concrete example
  over the prose rule, which is the entire reason the example exists, so the
  contradiction would have reproduced the same-turn bug v0.16.0 fixed. The
  shared `context-triage.md` had already been corrected during v0.17.0; this
  propagates it to the skill's own inline copy and states explicitly why the
  example stops where it does.

## v0.17.0 — 2026-07-25

### Added

- **use-html-theme 0.9.0 — a shared delivery close-out for both page skills**
  (`plugins/use-html-theme/references/delivery-close.md`). Purely additive:
  nothing in either skill's existing delivery step was changed or removed.
  - **The full absolute path, on its own line, every time** — now a hard rule
    in both skills. A relative path is only meaningful from a working
    directory the reader cannot see, and the person opening the file is
    routinely not in the shell that made it. When the file landed somewhere
    temporary, the close-out says so plainly, because a scratch path can be
    reaped.
  - **Then ask what they'd like to do next**, as a prose list rather than a
    dialog — the path has to stay visible, and prose sharing a turn with
    AskUserQuestion may never render.
  - Every offer is **strictly conditional**. *Open it in the browser* only
    when the session can actually reach one — never on web-hosted, remote,
    headless, or display-less sandbox sessions, where the command reports
    success while nothing opens; when in doubt, don't offer. *Add it to
    `shelf`* only when that skill is installed — if it isn't, it is not
    mentioned at all, not even as a suggestion to install it. *Where to save
    it* whenever the file sits somewhere temporary or anywhere the agent chose
    rather than the user — **read from context, never a fixed ranking**: the
    place this session already saves to, the home the repo already has for
    this kind of document, a new repo location flagged as new, `shelf` for
    standalone work with no clean home (only when that skill is installed),
    or **not saving at all** when the page is ephemeral. Never moved silently.
  - *Copy the path to the clipboard*, gated identically to the browser-open:
    only on the user's own machine. The remote case is worse here than for
    opening — a clipboard write reports success into a clipboard the user
    cannot reach, where a browser-open visibly does nothing. `printf '%s'`
    rather than `echo`, so no trailing newline rides into the clipboard.
  - Browser-open and clipboard commands **single-quote** the path on POSIX
    shells and PowerShell. Double quotes stop spaces but not expansion — a
    POSIX shell still resolves `$name`, runs backticks, and ends the string
    at an embedded `"` inside `"…"`, and PowerShell expands `$` there too.
    Windows opens with `explorer` **from PowerShell**, not `start` (which
    takes its first quoted argument as the window title, and is aliased to
    `Start-Process` under PowerShell) and not from cmd.exe, which expands
    `%VAR%` inside double quotes with no reliable escape at an interactive
    prompt.
  - Each skill's own next moves still lead: codesign's paste-back loop,
    html-explain's go-deeper / add-a-figure / restyle.

### Fixed

- **Direct-copy install docs for both page skills** — the instructions copied
  `plugins/use-html-theme/skills/<name>/` alone, which leaves the shared
  plugin-root references (`../../references/`) dangling. They now direct the
  reader to take the whole `plugins/use-html-theme/` directory. Pre-existing:
  `context-triage.md` has shipped with the same exposure since v0.16.0. The
  plugin install and the dev-symlink placement were never affected — a symlink
  resolves through to the plugin root.
- **html-codesign step 7 no longer contradicts the browser gate** — it opened
  with "open/preview it when the platform can", which is looser than the
  close-out's rule and would have let a remote or headless session receive a
  no-op offer.

## v0.16.0 — 2026-07-25

### Added

- **use-html-theme 0.8.0 — `html-explain`, and a shared confirm-first triage
  for both page skills** — a new read-only explainer skill for settled
  material, where diagrams, annotated figures, charts, build-up sequences and
  small manipulable widgets do work prose cannot. Its distinguishing move is
  budgeting the page by difficulty *before* drafting: rate each outline
  section by intrinsic difficulty, name what *kind* of hard it is (that column
  selects both the principles and the remedy), and spend the majority of the
  page on the hardest one or two — preventing uniform depth, the default
  failure. Because the map is pre-registered, enrichment cannot be justified
  after the fact; every figure must trace to a rated row or a critique defect,
  and interactive controls face a stricter bar (does *manipulating* it change
  understanding?). Clarity canon ships advisory and symptom-indexed, never as
  rules — cognitive load (Mayer, Sweller, Shneiderman), structure (Minto,
  Heath, Pinker, Feynman, McCloud, Rosling), encoding (Bertin, Cleveland &
  McGill, Tufte, Neurath, Ware, Corum), interactive form as calibration
  targets (Victor, Ciechanowski, Case, Red Blob, Distill, Bostock, Lupi).
  Charts defer to the bundled `dataviz` skill where it exists; because that
  skill is compiled into the Claude Code binary and does not exist on Codex at
  all, the standalone encoding fallback (including the Okabe–Ito CVD-safe
  palette, which needs no validator) is a correctness requirement for a plugin
  shipping portable across both tools. Birchline gains an explainer overlay;
  other themes derive from tokens.
- **Shared context-triage preflight** (`plugins/use-html-theme/references/context-triage.md`)
  — both page skills now classify recent context by density (many unanswered
  questions → codesign; settled design, implementation, or results → explain),
  state their confidence, and **always confirm before generating**. The gate
  fires on explicit invocation and with an argument supplied, because an
  argument settles the page type, not its contents. Each offers the other when
  triage disagrees, and both name the one genuine overlap: a recently-asked
  question can be *posed* (codesign) or *deep-dived* (explain). Codesign is
  scoped to UNANSWERED questions only.

### Fixed

- **html-codesign — the gate's pre-read owns its turn** — the confirmation
  question list was specified as prose in the same turn as the dialog, which
  this repo established in v0.15.0/v0.15.1 may never render. For a gate whose
  whole value is showing the real material before committing, that would
  collect approval for a page nobody reviewed. Now a two-turn Iron Law (the
  pre-read is the delivering turn's final content, no tool call after it),
  plus self-sufficient option labels so a lost pre-read still leaves a
  survivable dialog.
- **Both gates offer the conversational route** — `question-walkthrough` is a
  named option whenever any open question is in play, rather than something
  the user had to reach the generic escape hatch to ask for.
- **explain 0.3.1** — a See-also pointing its "inline in chat, always" rule at
  `html-explain` as the page destination. Body-only; description unchanged.

## v0.15.1 — 2026-07-23

### Fixed

- **question-walkthrough 0.2.1 — no tool call after the pre-read; same-turn
  prose loopholes closed** — a second field report confirmed same-turn prose
  may never render at all (the user receives only the question UI). The Iron
  Law is now two per-turn rules: the delivering turn ends with the pre-read
  as its final content, no tool call of any kind after it (the tool call
  opens the NEXT turn); the asking turn carries no prose the user needs —
  dialog-internal content only. Five loopholes patched (pile-confirmation
  list, sequencing rationale, re-evaluation narration before simple
  questions, intake-source listing moved into the dialog options, batch
  reports before parked re-asks) and two Red Flags added.

## v0.15.0 — 2026-07-23

### Added

- **question-walkthrough 0.2.0 — pre-read turns + note directives** — new Iron
  Law: every non-obvious question gets a pre-read (why it exists, impact,
  trade-offs, pros/cons, terms) delivered as a chat turn that ends BEFORE the
  AskUserQuestion dialog fires — same-turn context is invisible context, so
  the turn boundary is the delivery guarantee. Answer notes are classified
  (modifier / directive-extra / directive-redirect); directives get a one-line
  repeat-back + confirm, then run in an end-of-walk batch by default; the
  running tally gains `queued` and the closing table gains directive outcomes.
- **reader-steps 0.3.0 — every step carries its address** — browser steps give
  the literal deep-link URL; terminal steps give the working directory plus an
  executable that resolves on the reader's PATH; desktop and phone steps name
  the app and how it opens; placeholders say where their values come from; an
  address that cannot be sourced is stated as a gap, never guessed.
- **pr-merge-flow 0.4.0 (repo-hygiene) — Chrome fallback for GraphQL-blocked
  thread resolution** — a bounded browser-automation path (reset guard, route
  contract, degrade path) keeps thread triage moving when GraphQL quota blocks
  it; re-review cycle bound raised to 4 and now ends in a check-in; merge
  strategy defaults to merge commit per CLAUDE.md precedence.

### Fixed

- **repo-hygiene 0.5.0 (pr-merge-flow)** — red checks are classified before
  routing to ci-audit, so rate-limit statuses no longer misroute.
- **repo-finder 0.2.1** — searching a repo's name now returns that repo's
  worktrees; docs describe the actual local match instead of an
  exact-then-fuzzy ladder.
- **reader-steps 0.3.1** — private-tooling references removed from the address
  rule's examples (`~/.local/bin/demo-cli` convention), returning the CI
  no-private-tooling scrub to green.

## v0.14.0 — 2026-07-20

### Added

- **repo-finder — one-command repo resolution for agents (repo-finder 0.2.0)** —
  a thin skill wrapping a single-file, zero-dependency `uv` Python CLI that
  resolves a repo name to every local copy with the facts agents reach for
  next: path, origin, default branch, checkout-vs-worktree kind (worktrees
  labeled with their main repo), branch, dirty state, and build tooling. A
  config-bounded multi-root scan replaces `ls`/`find` cascades; matches are
  ranked deterministically (kind, then root order, then depth) with recency
  displayed rather than ranked, so the consuming model decides which copy is
  meant. On a local miss it filters server-side through one GitHub Search API
  call across the user's configured orgs and returns the exact `owner/name`
  plus a ready `git clone`. Designed from a session-history audit of 164
  Claude and 505 Codex sessions, which found roughly one session in eight
  spending tokens establishing where or what a repo is. Conforms to the CLI
  Design Standard v1.4.14 (small-CLI profile, minimal tier) with a committed
  conformance note; 25 tests.
- **question-walkthrough — adaptive one-question-at-a-time decisions
  (question-walkthrough 0.1.0)** — takes a pile of open questions or
  undecided to-dos (mined from the conversation, read from a document,
  given inline, or pulled from task systems), confirms the pile, sequences
  it by leverage so answers that could moot other questions come first, then
  walks it one question at a time with just-enough anchored context. Its
  defining move is re-planning after every answer: mooted questions dropped
  loudly, order revised, implied follow-ups added only with consent.
  Decisions are recorded back at their source and the walk closes with an
  outcome table.
- **reader-steps — the agent-to-human handoff format (reader-steps 0.2.0)** —
  renders actions only the reader can or will perform as a delineated,
  self-contained block: a bounded frame binding to the tracked item by exact
  ID, steps numbered with a stable tag and grouped by surface (terminal,
  browser, desktop or system UI, phone, physical world) under
  intent-carrying dividers, each step titled by its outcome with the literal
  command or UI path and a verification line beneath. `mono` means type it,
  **bold** means click it. It scales from a one-line inline form for a single
  step to a mapped, stop-pointed sequence past eight; nests reactive prompts
  inside the step that triggers them; re-renders across turns as a progress
  scoreboard; and states errors as cause and fix. Decisions are never steps —
  they are asked via `question-walkthrough` before anything is instructed.

### Fixed

- **project-harness: sandbox trigger boundary (project-harness 0.1.3)** —
  keeps the broad project/plan trigger on tracked work and routes Lima, VM,
  and sandbox execution-environment setup to the sandbox skills instead
  (via PR #2).

## v0.13.0 — 2026-07-18

### Changed

- **explain: gap diagnosis replaces the altitude ladder (explain 0.3.0)** —
  a follow-up `explain` no longer climbs a fixed rung sequence; it means
  "not enough to act on," and the skill re-reads its prior answer to
  diagnose what's blocking the action, trying remedies in
  observed-frequency order: step back to the bigger picture (the most
  common fix — the first answer was usually too specific), clearer plainer
  language, or a sharper more explicit example. Rewriting with the
  expansion woven in is the default (appending only small, self-contained
  deltas); follow-ups keep the prior answer's mode shape; a genuinely
  undiagnosable gap asks which part is unclear, with candidates. New house
  rule — the action anchor: every explanation is scoped to the live action
  in front of the user (what it changes, the value, the rationale, how it
  fits), or, with no live action, to recognizing when it matters later.

## v0.12.0 — 2026-07-18

### Added

- **explain follow-up invocations — the altitude ladder (explain 0.2.0)** —
  a bare `explain` (or `explain <guidance>`) right after an explanation is
  now a follow-up meaning "make that clearer": it climbs exactly one rung
  of an altitude ladder (rung 1 → clarify → deeper → internals), never
  repeating a rung. One similarity test arbitrates everything: a similar or
  bare re-invoke climbs; an argument naming an aspect of the current
  subject steers the climb; an argument outside it restarts at rung 1 on
  the new target; genuinely unclear cases repeat back the interpretation
  first. Explicit altitudes (`deeper`, accepting the closing go-deeper
  offer) jump straight there and set ladder position; above internals the
  ladder reports itself exhausted; cold starts target the last substantive
  subject or ask. Ships a follow-up-ladder calibration walkthrough.

- **pr-merge-flow post-merge cleanup + guarded default-branch sync
  (repo-hygiene 0.3.0)** — after a successful merge, the flow surveys
  cleanup read-only (local/remote PR branch, worktrees on the merged
  branch, prunable entries, stale merged branches) and runs only what is
  multi-select confirmed; plus an ask-first, ff-only sync of the local
  default branch with guards re-checked at execution time (dirty state,
  other-worktree checkout, local-ahead, in-progress git ops all block).

### Fixed

- v0.11.0 release notes backfilled with the explain plugin entry (it
  shipped inside v0.11.0 but was missing from the record).
- CI scrub: private-tooling references removed from P15/P17 project notes.

## v0.11.0 — 2026-07-18

### Added

- **explain plugin (new, v0.1.0)** — concrete-anchored explanation
  shorthand: `/explain <thing>` answers in a fixed anatomy (what it is →
  just-enough context → real before/after example pulled from the actual
  artifact → the payoff → a go-deeper offer), with options / deeper / steps
  modes inferred from the target (explicit argument wins; one clarifying
  question only on genuine ambiguity). Ships two worked calibration
  examples; least-privilege tools (Bash scoped to `git diff`/`log`/`show`);
  skill-quality gated and `verify --deep` green on both tools. Marketplace
  grows to six plugins, eighteen skills.

- **Codesign theme overlay coverage + fresh-session E2E** — all three theme
  overlays (Birchline, Technical-minimal, High-contrast-dark `codesign.md`)
  gain a token-sourced "New components" section styling the v0.9.0–v0.10.0
  html-codesign set: the context scaffold (what/why lead-ins, free-zone
  tables, ★ recommendation callout), collapsed summary rows with
  followed/went-against/skipped/question markers, the ★ rec badge, the
  Skip/Ask/hide-options action row, the question field, and the Slim/Full
  export toggle — no theme leaves neutral-styled islands. Plugin validator
  gains 30 overlay-coverage checks plus a per-overlay token-purity check
  (every var() must exist in that theme's tokens.md). Fresh-session E2E
  passed on both tools: clean claude-code and codex sessions each generated
  a page whose written and embedded specs pass validate_spec.py with the
  full component set and clean ID mirrors. use-html-theme 0.6.0 → 0.7.0.

## v0.10.0 — 2026-07-18

### Added

- **html-codesign ergonomics 2** — closes the gaps the first real codesign
  page exposed (governing principle: the page must work for a reader who
  wasn't in the room). A **Skip control on every question** (skipping
  clears picks; MD exports omit skipped sections while JSON records
  `skipped: true` so a v2 never re-asks unchanged); an **ask-a-question
  channel** per section (`q-NN` fields, a "Questions first" button that
  bundles every open question into one paste-back, `open_question` in both
  export formats — questions surface even on skipped sections); and
  **free-form context bodies** — the spec now carries only a context
  envelope (one-line summary, argued recommendation, recommended ids)
  while the page's context block holds unrestricted HTML (prose, pros/cons
  tables, inline SVG charts, data-URI images) on a clarity scaffold
  ("What this is" → "Why you're being asked" → analysis → ★
  recommendation) with hard authoring rules: question-shaped titles, zero
  session jargon. Full exports carry the envelope only — the page file is
  the durable rich-context archive. Legacy v0.8.0 `body` fields are
  tolerated as ignored extras. use-html-theme 0.5.0 → 0.6.0.

## v0.9.0 — 2026-07-18

### Added

- **pr-merge-flow skill** (repo-hygiene) — drives an open GitHub PR to
  merge by resolving every review thread: bounded wait for AI reviewer
  bots (Claude, Codex, Greptile, Copilot), per-thread triage (validate →
  verify by running code where possible → fix valid findings and push /
  refute invalid ones with a reasoned reply), re-review cycles (max 3),
  PR-title convention preflight, then ends per mode — `--auto`,
  `--confirm` (default), `--ready`, with opt-in `--deep` review. Per-repo
  preferences persist in a git-ignored `.claude/pr-merge-flow.local.md`.
  Quota-safe throughout: rate-limit preflight, 20–30s poll floor,
  hard-bounded monitors, gh → REST → curl ladder. repo-hygiene 0.1.0 →
  0.2.0.

## v0.8.0 — 2026-07-17

### Added

- **html-codesign ergonomics** — every question now opens with a required
  context-and-recommendation preamble (structured `contexts` layer joined to
  the AskUserQuestion-shaped sections core; ★ badge on recommended options;
  validator-enforced at generation), three layers of manual collapse
  (context block, hide-unchosen options with the note kept visible, whole
  sections folding to dense summary rows with followed/went-against-rec
  markers, plus Collapse/Expand all), and exports rebuilt as purpose-built
  `codesign-answers` documents — slim by default for the token-cheap agent
  loop, full ADR-style by toggle for human decision records. New
  `references/design-notes.md` records the AskUserQuestion lineage,
  input/output schema split, and edit invariants. Fixtures cover six new
  context error classes; template verified with 49 live-browser assertions.
  use-html-theme 0.4.0 → 0.5.0.

## v0.7.0 — 2026-07-16

### Added

- **html-codesign theme overlays** — Technical-minimal and High-contrast-dark
  now ship `codesign.md` overlays alongside Birchline, so codesign decision
  pages render in each theme's full personality instead of the neutral
  fallback: Technical-minimal's flat docs register (monospace IDs, tight
  geometry, blue accent), High-contrast-dark's color-scheme flip to layered
  near-black with off-white ink and a saturated accent. Every overlay value
  is sourced from that theme's `tokens.md` (no invented colors). Plugin
  validator generalized to assert all three overlays. use-html-theme 0.3.0 →
  0.4.0.

## v0.6.0 — 2026-07-16

### Added

- **html-codesign** — new skill in the `use-html-theme` plugin (0.2.0 → 0.3.0):
  interactive "pick and export" decision pages as single self-contained HTML
  files. Sections of pick-one/pick-any choices with per-section notes; stable
  IDs (`sec-01`, `ch-01-a`) that survive round-trips so "keep ch-01-a, swap
  ch-02-b" yields a diffable v2; an embedded, machine-validated spec
  (`validate_spec.py`, stdlib-only, fixture-tested); Markdown + JSON decision
  exports and clipboard re-prompts — a plain-text back-channel that works
  identically from Claude Code, Codex, or a stakeholder's browser. Theming
  cascades from the active use-html-theme theme (Birchline ships a rich
  `codesign.md` overlay) down to a neutral built-in. First-principles rebuild
  of the unpublished birchline-html-artifacts prototype: report mode dropped,
  constraints simplified to section-level exclusivity, theme lock-in removed.

## v0.5.0 — 2026-07-16

### Changed

- **use-html-theme** (0.1.0 → 0.2.0) — **migrated to a pure skill**: removed the
  `/theme` and `/theme-preview` slash commands. Slash commands are Claude
  Code-only — Codex and the other agents that read `~/.agents/skills` consume
  skills, not plugin `commands/` — so the plugin now behaves identically across
  every tool. All theme control is natural language ("switch to birchline",
  "no theme this session", "clear the theme", "list the themes", "remember this
  theme", "preview the themes" → renders the side-by-side catalog) plus
  `[theme: x]` / `[notheme]` inline flags. No capability lost.

## v0.4.0 — 2026-07-16

### Added

- **use-html-theme** — new plugin. On any HTML-generation (or restyle) request,
  offers a catalog of three fully-isolated visual themes — Birchline
  (warm editorial), Technical-minimal (docs-site neutral), High-contrast-dark
  (dashboard) — and applies the chosen one to all subsequent HTML in the
  session, with progressive disclosure (only the chosen theme's tokens are
  read). Ships the `use-html-theme` skill plus `/theme` and `/theme-preview`
  slash commands, a side-by-side preview template, and a structural validator.
  Overrides via natural language, `[theme: x]` / `[notheme]` inline flags, and
  the slash commands; the choice can persist per-project in
  `.claude/use-html-theme.local.md`. Brings the marketplace to five plugins,
  fifteen skills.

## v0.3.3 — 2026-07-10

### Fixed

- **project-next** — no longer claims "where are we?"; that utterance is now
  owned exclusively by the `session-recap` skill. Trigger carved out of the
  frontmatter `when_to_use`, the body's "When to use" list, and the docs
  page's "Triggers on" line.

## v0.3.2 — 2026-07-10

### Added

- **Docs backfill** — a dedicated page for every skill (14 pages under
  `docs/skills/`): what it does, trigger phrases, all three install modes,
  Codex specifics (`~/.agents/skills`), and an example session; guided-research
  carries its import provenance. README reworked around a single Install
  section with per-plugin skill tables linking to the pages.

## v0.3.1 — 2026-07-10

### Fixed

- **factor-harness** — `using-factor-harness` SKILL frontmatter corrected; same
  defect class as the document-merge frontmatter fix. A fleet-wide scan came
  back clean.

### Added

- **CI workflow** — `harness-kit gen --check` plus hardened static gates
  (absolute-path scrub, private-tooling-reference scrub, placeholder scan,
  marketplace parity); red-green proven on PR #1.

## v0.3.0 — 2026-07-05

### Added

- **guided-research** — an orchestration layer over the built-in `/deep-research`: decides when
  deep research is worth doing (four triggers + a value test), mode-gates (propose vs auto-run vs
  defer), shapes the prompt from project constraints, and organizes results into a durable,
  reusable research tree so knowledge gained once is never re-researched. Imported from a `.skill`
  bundle; scrub-verified clean.

## v0.2.1 — 2026-07-05

### Fixed

- **project-harness**: reconcile internal doc drift carried in from the standalone repo —
  the idea-capture cap is **four questions (fourth optional)** across `_conventions.md`,
  templates, and pointer blocks; `project-audit` runs **eleven** drift checks (its
  description previously said "ten"). No behavior change.

## v0.2.0 — 2026-07-05

First plugins land. The marketplace graduates from empty to three plugins, generated from
each plugin's `plugin.meta.toml` via the shared, anti-drift
[`harness-kit`](https://github.com/smorinlabs/harness-kit).

### Added

- **repo-hygiene** — four dev/release-readiness skills (`ci-audit`, `version-check`,
  `readme-sync`, `manual-test-guide`), converted from loose Claude commands.
- **factor-harness** — architecture-aware review, refactor, and cross-implementation dedup
  (4 skills + 3 subagents + hooks). Folded in from the now-archived
  `smorinlabs/factor-harness`.
- **project-harness** — lightweight `PROJECTS.md` project management (5 skills + 2 subagents
  + templates). Folded in from the now-archived `smorinlabs/project-harness`.

### Tooling

- Manifest generation via `harness-kit` (`just gen` / `just gen-check`) — a single source of
  truth (`plugin.meta.toml` + `harness.toml`) with byte-stable, anti-drift generated manifests.

## v0.1.0 — 2026-07-05

- Stand up the canonical lean, empty marketplace shape.
