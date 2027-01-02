# smorinlabs-skills

The public cross-platform plugin marketplace for **smorinlabs** — publishing a
Claude Code marketplace (`.claude-plugin/marketplace.json`), an OpenAI Codex
marketplace (`.agents/plugins/marketplace.json`), and Antigravity plugin
manifests (`.agents/plugins.json` + `plugins/*/.antigravity-plugin/plugin.json`)
from one tree. Seventeen plugins, forty-nine skills. Plugin metadata lives in a
single source of truth (`plugin.meta.toml` per plugin); the per-platform
manifests are generated, so they can't drift.

## Install

**Use it** — add the marketplace, then install a plugin:

```
/plugin marketplace add smorinlabs/smorinlabs-skills
/plugin install repo-hygiene@smorinlabs-skills
```

Codex: add the marketplace from a terminal, then install a plugin:

```
codex plugin marketplace add smorinlabs/smorinlabs-skills
codex plugin add repo-hygiene@smorinlabs-skills
```

These need a Codex CLI with the `codex plugin` commands; they were tested with
codex-cli 0.167.2. Upgrade Codex if `codex plugin add` is not recognized.

Antigravity (`agy`): install a plugin directly from a local clone or GitHub, or
let Antigravity discover every plugin automatically when this repo is open as a
workspace (via `.agents/plugins.json`):

```
agy plugin install https://github.com/smorinlabs/smorinlabs-skills/tree/main/plugins/repo-hygiene
# or from a local clone:
agy plugin install ./smorinlabs-skills/plugins/repo-hygiene
```

**Develop it** — clone the repo and symlink a skill straight into your local
skills directory to iterate on it:

```
git clone https://github.com/smorinlabs/smorinlabs-skills
ln -s "$(pwd)/smorinlabs-skills/plugins/<plugin>/skills/<skill>" ~/.claude/skills/<skill>
```

Codex, Antigravity, and borg1 users: dev-symlink the same skill into `~/.agents/skills`
as well (borg1 also loads `~/.borg1/skills`). To test the whole marketplace from your clone instead of GitHub, add it
by path in Codex (`codex plugin marketplace add ./smorinlabs-skills`) or open
the clone in Antigravity (where `.agents/plugins.json` discovers all 17 plugins)
and validate individual plugins with `agy plugin validate ./plugins/<plugin>`.

### muse-github

Install with `/plugin install muse-github@smorinlabs-skills` after adding this marketplace.
The skill's guide also covers development symlinks and direct copies.

| Skill | Does | Details |
|---|---|---|
| `muse-github-setup` | Installs or migrates member-only Muse reviews through the official Claude Code Action, with inline findings, `@muse` follow-ups, progress, reusable summaries, and optional manual fix PRs. Also migrates existing OpenCode CLI documentation audit jobs with separate, limited repair permissions. | [docs/skills/muse-github-setup.md](docs/skills/muse-github-setup.md) |

### fusion-runner

Windows GitHub Actions runners in VMware Fusion on Apple Silicon or Intel Macs.
Install both skills with `/plugin install fusion-runner@smorinlabs-skills`.
For local development or direct copies, see the setup skill's install guide.

| Skill | Does | Details |
|---|---|---|
| `fusion-runner-setup` | Prepares Fusion and Windows, or uses an available private recovery provider. Registers one-job runners from fresh checksum-verified programs under a standard account. A separate manual guide covers setup without a private provider. | [docs/skills/fusion-runner-setup.md](docs/skills/fusion-runner-setup.md) |
| `fusion-runner-run` | Starts, checks, stops, or explicitly resets the designated Windows VM. Supplies standard-account transport for local checks, verifies GitHub readiness separately, and preserves failure evidence and the saved baseline. | [docs/skills/fusion-runner-run.md](docs/skills/fusion-runner-run.md) |

### repo-hygiene

Repo & release-readiness skills.

| Skill | Does | Details |
|---|---|---|
| `ci-fix` | Repairs CI and hooks with pre/post-edit evidence, selected and affected tests, and compatible timing history. Uses existing Linux runners or suitable Fusion Windows execution of local files when the time tradeoff supports it. Pushed-code diagnostics and ordinary required CI remain available. `--audit` reports; `--optimize` proposes speed changes. | [docs/skills/ci-fix.md](docs/skills/ci-fix.md) |
| `version-check` | Reports the project version across manifest, git tag, main branch, and (with `--full`) the registry, flagging mismatches. | [docs/skills/version-check.md](docs/skills/version-check.md) |
| `readme-sync` | Audits README.md against the codebase (install steps, CLI usage, code examples, structure, links) and applies fixes with `--fix`. | [docs/skills/readme-sync.md](docs/skills/readme-sync.md) |
| `manual-test-guide` | Generates a copy-pasteable manual testing guide, prioritizing recently changed areas. | [docs/skills/manual-test-guide.md](docs/skills/manual-test-guide.md) |
| `pr-merge-flow` | Completes PR review and merge by default, with bounded waits, verified repairs shared with `ci-fix`, evidence replies, and a merge bound to the reviewed head. Refreshes reviews after repair pushes and verifies the actual merge result. Always shows cleanup recommendations inline with stable C IDs, grouped by PR relationship and labeled by session origin. Preserves owner decisions, non-convergence check-ins, explicit auto/confirm/ready modes, one-pass without merging, and separate cleanup authorization. Review-only or fix-only routing does not authorize merging. | [docs/skills/pr-merge-flow.md](docs/skills/pr-merge-flow.md) |
| `dependabot-sweep` | Sweeps configured Dependabot PRs with bounded repository workers, dependency-consumer evidence and incremental discovery. Saves complete results and prints every PR and follow-up recommendation inline. Auto-fix delegates to `ci-fix` and `pr-merge-flow`; `--check` reports only. | [docs/skills/dependabot-sweep.md](docs/skills/dependabot-sweep.md) |

### factor-harness

Architecture-aware review, refactor, and cross-implementation dedup.

| Skill | Does | Details |
|---|---|---|
| `using-factor-harness` | Orients across the bundle and routes to the right workflow skill. | [docs/skills/using-factor-harness.md](docs/skills/using-factor-harness.md) |
| `factor-architect` | Reviews a plan or shipped code against internal precedent and external patterns; produces a refactor spec. | [docs/skills/factor-architect.md](docs/skills/factor-architect.md) |
| `factor-scan` | Broad sweep for bugs, quality issues, and architectural smells over a code area. | [docs/skills/factor-scan.md](docs/skills/factor-scan.md) |
| `factor-dedup` | Compares N implementations and proposes a consolidation, or documents why to keep them separate. | [docs/skills/factor-dedup.md](docs/skills/factor-dedup.md) |

### project-harness

Lightweight `PROJECTS.md` project management (with optional schema-gated `feature-harness` contract references).

| Skill | Does | Details |
|---|---|---|
| `using-project-harness` | Bootstraps tracked project state and routes its changes; excludes VM/Lima/sandbox execution setup. | [docs/skills/using-project-harness.md](docs/skills/using-project-harness.md) |
| `project-add` | Captures a new project idea in at most 4 questions and reserves the next `P##` with an atomic commit. | [docs/skills/project-add.md](docs/skills/project-add.md) |
| `project-audit` | Runs 11 drift checks against `PROJECTS.md`/`projects/` (including schema-gated plain-text `Features` refs) and fixes per-finding on confirmation. | [docs/skills/project-audit.md](docs/skills/project-audit.md) |
| `project-next` | Surfaces a menu of in-progress, next-up, and recently touched projects, flagging deprecated or retired linked features. | [docs/skills/project-next.md](docs/skills/project-next.md) |
| `project-refine` | Refines notes, scopes an idea to ready (reading linked `FEATURES.md` contracts when present), or decomposes a project into tasks. | [docs/skills/project-refine.md](docs/skills/project-refine.md) |

### feature-harness

Living `FEATURES.md` product functional contract — records what users can do, why each capability exists, user stories, deprecations, and sunsets without coupling to implementation details.

| Skill | Does | Details |
|---|---|---|
| `feature-catalog` | Read-only view of available, preview, deprecated, sunset, and proposed features plus active project cross-references. | [docs/skills/feature-catalog.md](docs/skills/feature-catalog.md) |
| `feature-add` | Captures proposals, registers already-shipped features, or bulk-seeds a brownfield product catalog in `FEATURES.md` and `features/`. | [docs/skills/feature-add.md](docs/skills/feature-add.md) |
| `feature-refine` | Authors and evolves user stories, retires individual stories without breaking historical references, deprecates, sunsets, supersedes, or withdraws proposals with explicit confirmation on promise removals. | [docs/skills/feature-refine.md](docs/skills/feature-refine.md) |
| `feature-audit` | Validates `FEATURES.md` and `features/` deterministically (honoring per-feature `Not applicable`/`N/A` and repo-level `unused_fields` opt-outs) plus optional advisory what-and-why semantic review. | [docs/skills/feature-audit.md](docs/skills/feature-audit.md) |

### guided-research

Orchestration layer over the built-in `/deep-research`.

| Skill | Does | Details |
|---|---|---|
| `guided-research` | Decides when deep research is worth doing, shapes and runs it, and organizes results into a reusable research tree. | [docs/skills/guided-research.md](docs/skills/guided-research.md) |

### use-html-theme

Themed-HTML toolkit, three pure skills — controlled entirely in natural language, portable across Claude Code and Codex. The two page skills share one context-triage preflight and always confirm before generating: `html-codesign` for unanswered questions, `html-explain` for settled work, each offering the other when triage disagrees with the request. Both close delivery the same way — the full absolute path on its own line, then conditional convenience offers (open in the browser only when the session can reach one, add to `shelf` only when that skill is installed, and where to save it whenever the file sits somewhere temporary or anywhere the agent chose rather than you — read from context, never a fixed ranking).

| Skill | Does | Details |
|---|---|---|
| `use-html-theme` | Offers a catalog of three fully-isolated visual themes (Birchline, Technical-minimal, High-contrast-dark) on any HTML request and applies the chosen one to all subsequent HTML, with inline-flag and natural-language overrides, a side-by-side preview, and per-project persistence. | [docs/skills/use-html-theme.md](docs/skills/use-html-theme.md) |
| `html-codesign` | Builds interactive "pick and export" decision pages — self-contained HTML opened as a step-through wizard by default (Next/Back, clickable progress dots, Finish → review; Wizard\|List toggle to the classic full-list view, resuming the same question), with pick-one/pick-any sections, a collapsible free-form context-and-recommendation preamble per question on a clarity scaffold (★ badge on the recommended option; rich bodies: tables, inline SVG charts, images), a Skip control and ask-a-question channel on every section, notes, stable IDs (`ch-01-a`), three layers of manual collapse (context, unchosen options, whole sections to dense summary rows) for reviewing decisions, a validated embedded spec (optional `defaultView` opens tiny pages in list view), questions written self-explanatory in plain language (`clear-technical-communication` applied when installed, an embedded digest otherwise), and slim-default / full-toggle Markdown/JSON answers exports (skips and open questions round-trip) for diffable v2s. Styled by the active theme via a per-theme overlay, with a neutral fallback. Always confirms first — lists the unanswered questions it found, each with its ID and a recommendation, and waits for a yes even when invoked explicitly. | [docs/skills/html-codesign.md](docs/skills/html-codesign.md) |
| `html-explain` | Builds read-only explainer pages for settled material — self-contained HTML where diagrams, annotated figures, charts, build-up sequences, and small manipulable widgets do work prose cannot. Budgets the page by difficulty *before* drafting: rates each section by how hard it is intrinsically, names what kind of hard it is, and spends the majority of the page on the hardest one or two — then enriches ONLY where comprehension actually breaks, with every figure traced to a pre-registered difficulty (a removal test cuts the rest; controls face a stricter "does manipulating it change understanding" bar). Clarity canon (Mayer, Sweller, Minto, Heath, Tufte, Bertin, Cleveland, Victor) carried as advisory aids indexed by symptom, never as rules. Charts defer to `dataviz` where it exists, with a complete standalone encoding fallback — including the Okabe–Ito CVD-safe palette — for Codex and anywhere else the bundled skill is absent. Birchline ships an explainer overlay; other themes derive from tokens. | [docs/skills/html-explain.md](docs/skills/html-explain.md) |

### explain

Explain a subject in chat or turn it into a narrated video.

| Skill | Does | Details |
|---|---|---|
| `explain` | Answers `/explain <thing>` in a fixed anatomy — what it is, just-enough context, a real before/after example, the payoff — with options/deeper/steps modes inferred from the target (explicit argument wins), and follow-up aware: a bare `explain` after an explanation diagnoses what's blocking action (step back to the bigger picture, clearer language, sharper example) and rewrites rather than repeats. | [docs/skills/explain.md](docs/skills/explain.md) |
| `video-explain` | Plans or produces a narrated explainer. Chooses what to show from the viewer’s question and checks sources, captions and the exported video. | [docs/skills/video-explain.md](docs/skills/video-explain.md) |

### repo-finder

One-command repo resolution for agents — a thin skill wrapping a single-file,
zero-dependency uv Python CLI (CLI Design Standard conformant).

| Skill | Does | Details |
|---|---|---|
| `repo-finder` | Resolves a repo name to every local copy with orientation facts (path, origin, default branch, checkout-vs-worktree kind with the worktree's main repo, branch, dirty state, tooling) via a config-bounded multi-root scan, deterministically ranked; falls back to the user's configured GitHub orgs over `gh` REST-first and returns the exact `owner/name` plus a ready `git clone` command. With an optional repo index, also finds a repo by what it does. Replaces token-expensive `ls`/`find` cascades and repeated `gh repo view` identity checks. | [docs/skills/repo-finder.md](docs/skills/repo-finder.md) |
| `repo-index-update` | Adds, corrects, checks, and reviews entries of the optional repo index that `repo-finder` searches. The agent drafts summaries and topics from READMEs; the script pushes one commit per change without force. Reviewed entries are locked. | [docs/skills/repo-index-update.md](docs/skills/repo-index-update.md) |

### question-walkthrough

Adaptive one-question-at-a-time decision walkthrough — a pure-markdown
interaction engine, portable across Claude Code and Codex.

| Skill | Does | Details |
|---|---|---|
| `question-walkthrough` | Gathers open questions (conversation mining, a pointed-at doc, an inline list, or task systems), confirms the pile, sequences it by leverage, then walks it one AskUserQuestion at a time — every non-obvious question fronted by a pre-read turn (why, impact, trade-offs, terms, and an ASCII visual when the question is complex) that ends before the dialog is raised, answer notes classified and honored (modifiers apply now; directives repeat back, confirm, and run in an end-of-walk batch), the remaining pile re-planned after every answer, and decisions recorded back at their source with a final outcome table covering directive outcomes. | [docs/skills/question-walkthrough.md](docs/skills/question-walkthrough.md) |

### reader-steps

Style spec for the agent→human handoff moment — the canonical rules behind an
always-on digest users keep in their global instructions.

| Skill | Does | Details |
|---|---|---|
| `reader-steps` | Renders actions only the reader can or will perform (agent-impossible actions, manual verification handoffs, user-claimed work) as a delineated end-of-response block: a blockquote rail on prose/headers that breaks out into unprefixed fenced `sh` blocks (≤76-char lines, no `#`/`$`, split before placeholder dependencies, copyable `cd` when cwd matters), bare HTTPS URLs, and clean paste values, binding to the tracked item by ID with tag-numbered, surface-grouped steps (⌨️ 🌐 🖥️ 📱 🖐️), outcome titles, and `✓` checks. Scales from a one-line inline form to a mapped, stop-pointed long sequence; nests reactive prompts inside their triggering step; re-renders across turns as a scoreboard; states errors as cause and fix. Decisions are never steps (they're asked via question-walkthrough). | [docs/skills/reader-steps.md](docs/skills/reader-steps.md) |

### session

Thirteen session tools — take over, park, orient, sweep, hand off, glance, find, map, spin off, move, chain, observe, and fleet-triage.

| Skill | Does | Details |
|---|---|---|
| `session-recap` | Orients you when returning to a coding session that went idle, compacted, or reopened cold: the arc, done vs open, live git/PR/worktree state, ranked next steps, and a close-or-continue verdict. Strictly read-only. | [docs/skills/session-recap.md](docs/skills/session-recap.md) |
| `session-park` | Save unfinished work for later. Verify remote code and assets, record why decisions were made and what to do next, keep interim notes in gists or private storage, then optionally reclaim disk space or close selected tabs. | [docs/skills/session-park.md](docs/skills/session-park.md) |
| `session-takeover` | Continues an earlier session's work in this one, even when the old session ran out of quota. Finds it in Rex or in saved transcripts, confirms the match, reconstructs where it stopped, tells the old session it was taken over, and offers to close it. | [docs/skills/session-takeover.md](docs/skills/session-takeover.md) |
| `session-loose-ends` | The acting sibling of `session-recap`: sweeps working-state artifacts, running processes, unfulfilled promises, and tracking drift; reports each with evidence and a recommendation in both directions, then executes and verifies only what you confirmed item by item. | [docs/skills/session-loose-ends.md](docs/skills/session-loose-ends.md) |
| `session-handoff` | Packages the current session into a self-contained handoff a fresh, zero-context session — often on another machine — can act on cold: the outcome, repo identity and paths, resume state, and the tacit context that dies on compaction. | [docs/skills/session-handoff.md](docs/skills/session-handoff.md) |
| `session-status` | The mid-flight glance — a manually triggered, plain-language progress map of the active stream, with finished work rolled up and remaining work fine-grained where you stand; adds an ASCII kanban board of what's left when work runs in parallel or much remains. Probe-free and read-only. | [docs/skills/session-status.md](docs/skills/session-status.md) |
| `session-agent-list` | Finds and lists Claude Code, Codex, Muse, OpenCode, Antigravity (`agy`), and borg1 sessions across the machine as action-ready cards: end-state triage (open / handed off / closed clean / loose ends), each tool's session name, what is running now, lineage, and copy-paste resume or transcript commands. Filters by tool and by running sessions. | [docs/skills/session-agent-list.md](docs/skills/session-agent-list.md) |
| `session-map` | Maintains a saved project and session map with current owners, task counts, closure recommendations, and copyable tab commands. Refreshes changed evidence incrementally or renders saved data offline. | [docs/skills/session-map.md](docs/skills/session-map.md) |
| `session-spinoff` | Launches a side idea in a new worktree and Rex tab with a self-contained brief. Asks about the Rex session, agent, launch directory and permissions in one dialog. Choose Standard (`--no-yolo`), Trust workspace (`--trust`) or YOLO (`--yolo`) for Claude Code, Codex, Muse, Antigravity or borg1. Monitors startup for 5–10 minutes and can approve early prompts in any mode unless you pass `--monitor-only`. | [docs/skills/session-spinoff.md](docs/skills/session-spinoff.md) |
| `session-move` | Moves a Rex window (a tab in the Rex app) from one Rex session to another on the same computer. Rex cannot move a window between sessions, so the skill recreates it: the same agent (Claude Code, Codex, Muse, Antigravity, or borg1), the same conversation resumed by ID, the same working directory, and the same window name. The new window waits until the old agent has exited before it resumes, so two copies never write one transcript, and it falls back to a shell prompt when the agent exits. Refuses, with the reason, a window on another computer, a multi-pane window, or another window's agent that is mid-turn. | [docs/skills/session-move.md](docs/skills/session-move.md) |
| `session-chain` | Creates, runs, monitors, pauses, resumes, and closes out a multi-link serial chain of coding-agent sessions in Rex, where each non-closeout link (`implement`, `ci-audit`, `adversarial-review`, `validate`, `hardening`, or `custom`) runs in its own git worktree from `origin/<default-branch>` and `closeout` runs in the chain directory. Keeps chain state in a private external XDG directory with bounded locking, 2-phase startup-barrier launches, observational kickoff + worker `ack`, outcome-specific check/review/merge receipts, read-only cross-model review fallbacks, deferred worktree pruning, and verified single-pane tab closeout. | [docs/skills/session-chain.md](docs/skills/session-chain.md) |
| `session-observe` | Continuously observes running coding-agent panes in Rex (current session's sibling windows by default, a subset, all sessions, or pending sessions), unblocks routine permissions and obvious defaults via a pre-send fingerprint-locked CLI with hybrid policy (Option 1 for shell commands, Option 2 conversation-scoped for narrow bookkeeping tools; opt-in verified PR/merge approvals), prints session/window/command/selection receipts on every approval and objective completion evidence on every finished window, and stops automatically once all watched work is verified complete and cleaned up (`O1`–`O6`). | [docs/skills/session-observe.md](docs/skills/session-observe.md) |
| `session-sweep` | Audits every open Rex session, window, and hosted coding-agent pane in one deterministic read-only pass (Rex RPCs, process/socket anomalies, transcript bindings via `session-inventory`, deduplicated git/worktree/mtime/`ls-remote` state, batched GitHub GraphQL PRs, and global read-only `brot.db` records), enforces six fail-closed accuracy guarantees (`G1`–`G6`) over lightweight repo-clustered semantic auditors, renders globally numbered 6-bucket action tables (splitting merges into ready-now vs. rebase/review-fix), and executes user-selected closes, cleanups, or merges after live fingerprint freshness checks. | [docs/skills/session-sweep.md](docs/skills/session-sweep.md) |

### clear-technical-communication

Reader-centered technical communication — review, rewrite, and compose.

| Skill | Does | Details |
|---|---|---|
| `clear-technical-communication` | Makes technical communication reader-centered and actionable by minimizing what the reader must infer. Detects missing context, undefined terms, hidden logic, mixed status, false choices, absent consequences, and unframed examples. Names each artifact by its type, exact identifier, and role; preserves scope, conditions, and uncertainty while rewriting. Audits against the four ISO 24495-1 reader outcomes and uses selected ASD-STE100 mechanics for sentence control. | [docs/skills/clear-technical-communication.md](docs/skills/clear-technical-communication.md) |

### clear-decision-communication

Decision requests from an agent to a human during a run, as inline text with
ASCII diagram syntax and exact verbatim content.
A self-contained synthesis of a decision-communication framework with the
clarity rules of `clear-technical-communication` and the text forms of
`show-me`; it names no other skill and produces no HTML, so a downstream tool
can render its output.

| Skill | Does | Details |
|---|---|---|
| `clear-decision-communication` | Checks whether a decision is needed and prepares a self-contained brief. Connects the goal to the exact artifact and its role, states current behavior and the action each answer authorizes, and chooses examples for the reader's missing understanding. Recovers context when the reader is confused and replaces obsolete options when requirements change. Checks the completed draft against sources and reports measurements with their assets, baselines, and absolute values when available. Keeps question meanings stable and adapts to available question tools. States recommendations in full before IDs and presents numbered choices together. Scopes evidence to the claims it supports and preserves the effect of defer. Grounds each brief from the situation down to evidence, separates process decisions from the substantive question underneath, draws a visual whenever complexity requires one (three or more relationships, a sequence or state to simulate, or diverging option paths) and none for simple asks, and states what the recommended option costs and when the runner-up wins. States unperformed actions as next steps and keeps simple asks short. Includes thirty behavioral cases, an independent-reader procedure, and an optional evaluation experiment that separately reviews and revises captured drafts. | [docs/skills/clear-decision-communication.md](docs/skills/clear-decision-communication.md) |

### design-by-elements

Element-by-element prototyping for the form of an artifact.

| Skill | Does | Details |
|---|---|---|
| `design-by-elements` | Iteratively prototypes the visual or textual form of an artifact — terminal output, report and CLI layouts, table designs, page and email mockups — before building it: decompose into lockable elements, settle meaning before form, contrast opposed variants, lock each with its rationale, and promote every fix into a named rule. | [docs/skills/design-by-elements.md](docs/skills/design-by-elements.md) |

### document-merge

Verifiable consolidation of overlapping documents.

| Skill | Does | Details |
|---|---|---|
| `document-merge` | Merges multiple overlapping markdown documents into one or more consolidated outputs without losing information: every synthesis decision is logged with a stable ID, every source line range maps to an output section, and originals are archived byte-identical so the merge can be audited and reversed. | [docs/skills/document-merge.md](docs/skills/document-merge.md) |

`factor-harness` and `project-harness` were previously standalone repos (now archived);
they live here as plugins. Manifests are generated from each plugin's `plugin.meta.toml`
via [`harness-kit`](https://github.com/smorinlabs/harness-kit).

## Placement & tooling

Manifests are generated by the shared
[`harness-kit`](https://github.com/smorinlabs/harness-kit) (`just gen` /
`just gen-check`), depended on — never copied — so the anti-drift generator has
one home. Every push runs CI: gen-check plus static gates (path scrub,
placeholder scan, marketplace parity). Placement rules:
[`smorin-skills/docs/skills-placement-strategy.md`](https://github.com/smorin/smorin-skills/blob/main/docs/skills-placement-strategy.md).

### Hooks

One-time setup per clone: `lefthook install` (requires
[lefthook](https://lefthook.dev/), e.g. `brew install lefthook`). This wires the
`gen-check` hook (`lefthook.yml`) so a stale or hand-edited generated file fails
the commit locally, not just in CI. It installs into the shared `.git/hooks`, so it
activates for every worktree of that clone, not just the one it was run from.

## License

MIT — see [`LICENSE`](./LICENSE).
