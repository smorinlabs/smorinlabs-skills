# PROJECTS

Status glyphs: `[?]` idea · `[ ]` scoped · `[~]` in progress · `[x]` done · `[-]` won't do · `[>]` superseded

## [x] Project P01: Harness skeleton (v0.1.0)
**Goal**: Stand up the canonical lean marketplace shape — a valid (empty)
`.claude-plugin/marketplace.json`, `plugins/`, README, LICENSE, and repo hygiene —
with no build tooling until the first cross-platform plugin lands.

### Tests & Tasks
- [x] [P01-T01] `.claude-plugin/marketplace.json` (valid JSON, empty `plugins`)
- [x] [P01-T02] README + install instructions; `.gitignore`; `plugins/` placeholder; LICENSE (MIT)
- [x] [P01-TS01] `python3 -m json.tool` validates the manifest

### Automated Verification
- `python3 -m json.tool .claude-plugin/marketplace.json` exits 0.

---

## [x] Project P02: Shared harness-kit + generator generalization (v0.2.0)
**Goal**: Extract `smorin-harness/src/smorin_harness/manifests.py` into a standalone,
installable `smorinlabs/harness-kit` (public); generalize the marketplace renderer
(parameterize name/owner/metadata via a repo-root `harness.toml`) so any harness can
use it; renderers already handle markdown-only multi-skill plugins. Wire
`smorinlabs-harness` to depend on it via `just gen` / `gen-check`.

### Tests & Tasks
- [x] [P02-TS01] Generator renders a markdown-only, multi-skill plugin fixture → valid Claude + Codex manifests + parameterized marketplace.json (8 tests green)
- [x] [P02-T01] Create `smorinlabs/harness-kit`: `harness_kit` package + `harness-kit` CLI (`gen [--check]`), pyproject/justfile/tests
- [x] [P02-T02] Publish `harness-kit` as a public repo
- [x] [P02-T03] `smorinlabs-harness`: add `pyproject.toml` (git-dep on harness-kit) + `justfile` + `harness.toml`; wire `just gen` / `gen-check`

## [x] Project P03: repo-hygiene plugin (4 commands → skills)
**Goal**: Convert the four kept loose commands (`ci-audit`, `version-check`,
`readme-sync`, `manual-test-guide`) into skills; author `plugin.meta.toml`; generate
manifests; list in the marketplace. Graduate them off `~/.claude/commands`.

### Tests & Tasks
- [x] [P03-TS01] Each skill has valid SKILL.md frontmatter + triggering description
- [x] [P03-T01] Convert the 4 commands → skills under `plugins/repo-hygiene/skills/`
- [x] [P03-T02] `plugin.meta.toml`; `just gen`; verify in `marketplace.json`
- [>] [P03-T03] Remove the 4 command files + activate skills — folded into P06-T02 (live-env wiring)

## [x] Project P04: factor-harness plugin (fold in + scrub)
**Goal**: Migrate factor-harness's 4 skills + 3 agents + hooks + `_conventions.md` into
`plugins/factor-harness/`; exclude `docs/superpowers/`; reword the README private-repo
note; author `plugin.meta.toml`; generate; list.

### Tests & Tasks
- [x] [P04-TS01] Scrub gate: no absolute personal paths, no `docs/superpowers/` in migrated tree
- [x] [P04-T01] Copy skills/agents/hooks/_conventions (exclude docs/); private note N/A — README not carried into monorepo
- [x] [P04-T02] `plugin.meta.toml`; `just gen`; verify in `marketplace.json`

## [x] Project P05: project-harness plugin (fold in + scrub)
**Goal**: Migrate project-harness's 5 skills + references + 2 agents + templates +
`_conventions.md` into `plugins/project-harness/`; exclude `archive/research/`; fix the
`CLAUDE.md:99` dead pointer; reconcile 3-vs-4 / 10-vs-11 doc drift; generate; list.

### Tests & Tasks
- [x] [P05-TS01] Scrub gate: no absolute personal paths, no team email, dead pointer gone (all in files not carried into monorepo)
- [x] [P05-T01] Copy skills/refs/agents/templates/_conventions (exclude archive/)
- [x] [P05-T02] `plugin.meta.toml`; `just gen`; CLAUDE.md pointer N/A (not carried); 3-vs-4 / 10-vs-11 doc drift deferred → P07

## [x] Project P06: Deprecate standalone repos + repoint + publish (v0.2.0)
**Goal**: Deprecate + archive `smorinlabs/factor-harness` & `smorinlabs/project-harness`
(content now in the monorepo, preserved); repoint the live `~/.claude/skills` dev-symlinks
to the monorepo; bump to v0.2.0; publish; verify the marketplace lists all 3 plugins.

### Tests & Tasks
- [x] [P06-T01] Deprecate + archive the 2 standalone repos (README/CLAUDE.md notice → smorinlabs-harness)
- [x] [P06-T02] Repoint 9 factor-*/project-* symlinks + activate 4 repo-hygiene skills → monorepo; preserve 4 command originals (absorbs P03-T03)
- [x] [P06-T03] Bump v0.2.0 + RELEASE-NOTES; regenerate; commit; tag; push
- [~] [P06-TS01] Automated: marketplace.json valid + lists 3 plugins ✓. Manual (user): `/plugin marketplace add smorinlabs/smorinlabs-skills` + install smoke test

## [x] Project P07: Reconcile project-harness doc drift (v0.2.1)
**Goal**: Reconcile cosmetic internal inconsistencies carried in from the standalone
repo — "≤3 vs ≤4 questions" (canonical is 4, fourth optional) across `_conventions.md`,
`project-add/SKILL.md`, templates; and "ten vs 11 checks" in `project-audit`. Non-blocking
quality cleanup; count the checks and pick the canonical value before editing.

## [x] Project P08: guided-research plugin (v0.3.0)
**Goal**: Add the `guided-research` skill (imported from a `.skill` bundle) as a public plugin —
an orchestration layer over the built-in `/deep-research` that decides when to research, shapes
prompts, and organizes results into a reusable research tree. Scrub-verified clean; attributed to
Steve Morin (bundle carried no embedded author/license).

### Tests & Tasks
- [x] [P08-TS01] Scrub gate: no secrets/PII; SKILL.md + 4 references intact
- [x] [P08-T01] Add plugin (`skills/guided-research/` + references); `plugin.meta.toml`; `just gen`
- [x] [P08-T02] Bump marketplace v0.3.0; dev-symlink; README + RELEASE-NOTES; tag

---

## [x] Project P09: use-html-theme plugin (v0.4.0)
**Goal**: Add the `use-html-theme` skill + `/theme` and `/theme-preview` commands as a public
plugin — on any HTML request, offer a 3-theme catalog (Birchline, Technical-minimal,
High-contrast-dark) and apply the chosen theme session-wide, with fully-isolated themes,
progressive disclosure, inline-flag / slash-command / natural-language overrides, and per-project
persistence. Built + whole-branch-reviewed as a standalone repo (use-html-theme v0.1.0), folded
in scrub-verified clean; attributed to Steve Morin.

### Tests & Tasks
- [x] [P09-TS01] Scrub gate: no secrets/PII/absolute paths; validator green in new home
- [x] [P09-T01] Fold plugin in (skills + commands + assets + scripts); `plugin.meta.toml`; `just gen` + gen-check clean
- [x] [P09-T02] Docs: `docs/skills/use-html-theme.md` + README section + count (five plugins, fifteen skills)
- [x] [P09-T03] Bump marketplace v0.4.0; dev-symlink both tools; skill-quality gate; RELEASE-NOTES; tag + push

---

## [x] Project P10: use-html-theme → pure skill (v0.5.0)
**Goal**: Migrate `use-html-theme` to skills-only by removing the `/theme` and `/theme-preview`
slash commands. Rationale: slash commands are Claude Code-only (Codex and the other `~/.agents/skills`
consumers read skills, not plugin `commands/`), and the fleet is deliberately skills-only. All control
folds into the skill's natural-language grammar + inline flags; the preview renders on request. No
capability lost; behavior now identical across tools.

### Tests & Tasks
- [x] [P10-T01] Remove commands/ + validator command checks
- [x] [P10-T02] Fold theme-control + preview into the skill (SKILL.md, references)
- [x] [P10-T03] Scrub slash-command refs (skill, meta, preview template, docs, README)
- [x] [P10-T04] Regen; validator green; skill-quality green; verify --deep green (both tools)
- [x] [P10-T05] Bump plugin 0.2.0 / marketplace v0.5.0; RELEASE-NOTES; tag + push

---

## [x] Project P11: html-codesign skill (v0.6.0)
**Goal**: First-principles rebuild of the unpublished birchline-html-artifacts codesign mode as a
theme-agnostic pure skill in the use-html-theme plugin. Interactive "pick and export" decision pages:
self-contained HTML, pick-one/pick-any sections, stable IDs, embedded machine-validated spec,
MD+JSON decision exports, clipboard re-prompts (portable text round-trip — identical on Claude Code
and Codex). Theming cascade: theme codesign.md overlay > theme tokens > neutral built-in; Birchline
overlay ports the original warm styling. Report mode abandoned (decision 2026-07-16); the old
prototype is donor material, to be archived.

### Tests & Tasks
- [x] [P11-TS01] Plugin validator extended with 14 html-codesign checks, RED-first, then green
- [x] [P11-TS02] validate_spec.py fixture tests: valid → exit 0; invalid → exit 1 with 7 error classes
- [x] [P11-T01] validate_spec.py (stdlib spec/export contract validator)
- [x] [P11-T02] SKILL.md + 5 references (spec-format, id-grammar, export-formats, iteration-loop, theming)
- [x] [P11-T03] codesign-template.html (neutral engine: embedded spec, exclusivity, exports, re-prompts)
- [x] [P11-T04] Birchline codesign.md overlay + use-html-theme composition note
- [x] [P11-T05] Docs page + README; plugin 0.3.0 / marketplace v0.6.0; whole-branch review (fable; all 7 Important findings fixed + verified)
- [x] [P11-TS03] E2E: fresh-session generation on claude-code AND codex; both embedded specs pass validate_spec.py
- [x] [P11-T06] Placements both tools; verify --deep green both tools; merge; tag v0.6.0 + push

---

## [x] Project P12: codesign overlays for all themes (v0.7.0)
**Goal**: Ship `codesign.md` overlays for Technical-minimal and High-contrast-dark (Birchline already
had one), so html-codesign pages get each theme's full personality via the cascade instead of the
neutral fallback. Overlays are 100% token-sourced; validator generalized to check all three.

### Tests & Tasks
- [x] [P12-T01] technical-minimal/codesign.md (flat docs register, mono IDs, blue accent)
- [x] [P12-T02] high-contrast-dark/codesign.md (color-scheme flip to dark, layered surfaces, off-white ink)
- [x] [P12-TS01] Validator asserts all 3 overlays; token-purity checked (no invented hex); gen-check green
- [x] [P12-T03] Docs updated (all three ship overlays); plugin 0.4.0 / marketplace v0.7.0; tag + push

---

## [x] Project P13: html-codesign ergonomics — contexts, collapse, slim exports (v0.8.0)
**Goal**: Per-question context-and-recommendation preambles (structured, choice-linked, ★ badges,
validator-required at generation), three layers of manual collapse (context block, hide-unchosen
options, section → dense summary row with followed/went-against rec markers, Collapse/Expand all),
and slim-default / full-toggle `codesign-answers` exports (MD+JSON) decoupled from the input schema.
Input `sections` core stays AskUserQuestion-shaped; contexts live in a sibling array; the
export-IS-spec invariant consciously dropped. Design spec:
`docs/superpowers/specs/2026-07-17-html-codesign-ergonomics-design.md`. New
`references/design-notes.md` records lineage + invariants for future editors.

### Tests & Tasks
- [x] [P13-TS01] Fixtures first: valid fixture gains contexts (exit 0); invalid fixture gains 6 new context error classes (15 errors total, exit 1)
- [x] [P13-T01] validate_spec.py: contexts layer checks (one per section, ctx-NN grammar, resolvable recommended ids, answers-doc rejection)
- [x] [P13-T02] codesign-template.html: ctx blocks + ★ badges, hide-unchosen, summary rows, Collapse/Expand all, Slim/Full toggle, codesign-answers exports (embedded sample spec validates; engine JS syntax-checked; DOM mirror verified)
- [x] [P13-T03] References: spec-format + export-formats rewritten, id-grammar (ctx-NN), iteration-loop (re-author contexts), theming (new component classes), NEW design-notes.md
- [x] [P13-T04] SKILL.md: context authoring step, collapse/export smoke tests, slim-default gotcha, design-notes pointer
- [x] [P13-TS02] Plugin validate.py extended (design-notes, contexts-in-template, answers-export checks) — all green; gen-check green
- [x] [P13-T05] Docs page + README row refreshed; plugin 0.4.0 → 0.5.0
- [x] [P13-T06] skill-quality gate (4/4 layers + verify --deep both tools); 49-assertion browser smoke test; commit a3a43db; marketplace v0.8.0 tag + push

---

## [x] Project P14: pr-merge-flow skill (repo-hygiene) (v0.9.0)
**Goal**: New `pr-merge-flow` skill in `plugins/repo-hygiene/` — drive an open PR to
merge by resolving every review thread: bounded bot-wait (Claude/Codex/Greptile/Copilot),
triage each comment (validate → verify by running where possible → fix valid / refute
invalid with a reasoned reply), re-review cycles (max 3), title-convention preflight
(repo CLAUDE.md, else Conventional Commits), then end per mode — `--auto` / `--confirm`
(default) / `--ready`, with opt-in `--deep` review (/code-review, Codex,
pr-review-toolkit). Per-repo prefs in git-ignored `.claude/pr-merge-flow.local.md`.
Quota-safe: rate-limit preflight, 20–30s poll floor, hard-bounded monitors (5–10 min +
one manual recheck), gh → gh api REST → curl ladder; GraphQL only for thread-state read
+ resolve mutation. Verdict: create-new (no fleet collision; boundary line to ci-audit;
accepted overlap with superpowers receiving-code-review recorded).

### Tests & Tasks
- [x] [P14-T01] Author SKILL.md (Iron Law, 8-step workflow, Red Flags) + references/polling.md + references/triage.md
- [x] [P14-T02] plugin.meta.toml 0.1.0 → 0.2.0 (description + keywords); `just gen` + gen-check green
- [x] [P14-T03] Dev placement both tools (claude-code, then codex) — static verify pass ×2; caught+fixed a YAML plain-scalar defect in the description first
- [x] [P14-T04] Docs: per-skill page docs/skills/pr-merge-flow.md + README table row; accepted-overlap baseline entry added in smorin-harness docs/doctor-baseline.md
- [x] [P14-TS01] skill-quality gate PASS — 4 layers green (982-char description, no collisions, no placeholders/PII, verify pass claude-code+codex); skill-reviewer deep pass: 3 majors + 5 minors found, all fixed (thread-reply recipe + databaseId, pulls/comments data model, .git/info/exclude-only, per_page=100 probes, draft/mergeable-null/branch-protection handling, Iron Law label, close-without-merge disambiguation)
- [x] [P14-T05] Commit ce8329a ✓; pushed to public main via partial push ✓; v0.9.0 tag + RELEASE-NOTES cut as part of the P15-T06 release flow (deferred bookkeeping folded in as planned)
- [x] [P14-T06] Follow-up, 2026-09-12: prepare default `merge` mode in
  repo-hygiene 0.14.0. Explicit invocation authorizes guarded merge without
  routine arming or final confirmation. Preserve opt-in `confirm`, unattended
  review handling in `auto`, non-merging `ready` and one-pass, owner decisions,
  convergence bounds, browser consent, and separate cleanup authorization.
  Refresh the skill, companion docs, validation scenarios, and manifests.
  Follow-up, 2026-09-14: require inline cleanup recommendations with stable
  C IDs, PR relationship groups, separate session-origin labels, retention
  defaults, and action-specific authorization. Keep blocked and already-clean
  findings visible; never deliver the cleanup survey as a file.
  Release publication and live installation remain outside this update.
- [x] [P14-TS02] Follow-up validation: manifest generation, repository static
  checks, and Claude/Codex static load verification pass. Claude session-backed
  loading passes; the Codex session-backed check reports an execution error
  and provides no load result. An independent review of 15 instruction
  scenarios has no introduced findings remaining after clarifying read-only
  scope and queue timeout. Traces cover mode precedence and retained owner
  gates; no live PR operation is used as a test.
  Cleanup follow-up validation, 2026-09-14: eight instruction fixtures cover
  merging modes, partial batches, session origin, existing authorization,
  stable selections, missing evidence, late review changes, and dirty targets.
  The example includes synchronization and ends with its recommended selection.
  Manifest generation, public-content checks, relative links, and static
  verification pass; Codex static verification covers the manifest only.

---

## [x] Project P15: html-codesign ergonomics 2 — skip, ask channel, free-form context (v0.10.0)
**Goal**: Close the gaps the first real codesign page exposed (governing principle: the page must
work for a reader who wasn't in the room). Engine-level Skip on every section (MD omits skipped,
JSON records `skipped: true`); per-section ask-a-question channel (`q-NN`) with a Questions-first
batch paste-back; context split into a schema envelope (summary/recommendation/recommended — badges,
verdicts, exports keep working) + free-form HTML body in the page (tables, inline SVG charts,
data-URI images) shaped by a clarity scaffold (`.ctx-what`/`.ctx-why`/free zone/`.ctx-rec`) with
hard authoring rules (question-shaped titles, zero session jargon); full exports carry the envelope
only — the page file is the rich-context archive. Design spec:
`docs/superpowers/specs/2026-07-18-html-codesign-ergonomics-2-design.md`. Sequenced before theme
overlay work (component set changes here).

### Tests & Tasks
- [x] [P15-TS01] Fixtures first: valid fixture → envelope form (legacy `body` tolerated, exit 0); invalid fixture exercises missing-summary (15 errors, exit 1)
- [x] [P15-T01] validate_spec.py: envelope checks (summary required, body ignored); docstring updated
- [x] [P15-T02] codesign-template.html: skip/ask controls + q-NN fields, Questions-first button, ctx-what/ctx-why scaffold + ctx-free zone (sample pros/cons table), skipped/❓ summary markers, skip-aware exports with open_question, question-shaped sample titles
- [x] [P15-T03] References: spec-format (envelope), id-grammar (q-NN, five prefixes), export-formats (skips/questions/envelope-only full), iteration-loop (Questions first, honor skips, answer q-NN), theming (new classes), design-notes (governing principle + decision history)
- [x] [P15-T04] SKILL.md: two-part context authoring step, hard writing rules, skip/ask in process + hard rules, 8-step smoke test, clarity gotcha
- [x] [P15-TS02] Plugin validate.py extended (scaffold/skip/ask/open_question checks) — green; gen-check green
- [x] [P15-T05] Docs page + README row refreshed; plugin 0.5.0 → 0.6.0
- [x] [P15-T06] Browser assertions 29/29 pre-rebase + 22/22 re-run post-rebase; skill-quality 4 layers + load verification green on both tools; surgical commit (rebased to c096230); release flow cut v0.9.0 (deferred P14 bookkeeping) then v0.10.0, both tagged + pushed

---

## [x] Project P16: codesign theme overlays + fresh-session E2E (v0.11.0)
**Goal**: Style the v0.9.0–v0.10.0 html-codesign component set in all three theme overlays
(birchline, technical-minimal, high-contrast-dark `codesign.md`) — `.ctx-what`/`.ctx-why`/
`.ctx-free` (incl. tables), `.summary` with `.s-mark-*` markers, `.badge-rec`, `.sec-actions`
(`.fold`/`.opt-toggle`/`.skip-toggle`/`.ask-toggle`), `.q-wrap`, `.seg` — per
`references/theming.md`'s component list, 100% token-sourced (P12 pattern, no invented colors);
and run the fresh-session E2E generation test on both tools (mirror P11-TS03: a clean session on
claude-code AND codex generates a page from the updated SKILL.md alone; embedded specs pass
`validate_spec.py`) — the one check the building sessions structurally could not run on
themselves. Scope decided via codesign answers export 2026-07-18: ch-01-a (all three in one
pass), ch-02-a (fresh-session test), ch-04-b (no fleet audit for this cycle).

### Tests & Tasks
- [x] [P16-T01] birchline codesign.md overlay: new-components section (warm editorial register; weight-500 lead-ins, oat/clay callout, sage/amber markers)
- [x] [P16-T02] technical-minimal codesign.md overlay: new-components section (flat docs register; accent-soft callout, semantic status colors)
- [x] [P16-T03] high-contrast-dark codesign.md overlay: new-components section (layered near-black; surface-step inset ctx, brighter-on-hover)
- [x] [P16-TS01] Plugin validate.py: 10 coverage checks x 3 overlays (RED-first: 30 fails -> green) + var()-vs-tokens.md purity check per overlay; gen-check green
- [x] [P16-TS02] Fresh-session E2E PASS both tools: codex exec (--skip-git-repo-check) and claude -p produce pages whose written AND embedded specs pass validate_spec.py, question titles, envelope contexts, full component set, clean ID mirror. Finding: headless claude -p outside the harness tree needs --add-dir <clone> to read dev-symlinked skill bodies (Skill tool accepts the name but cannot inline the body); interactive sessions unaffected
- [x] [P16-T04] Plugin 0.6.0 -> 0.7.0 (feature commit b62656f); marketplace v0.11.0; RELEASE-NOTES; tag + push

---

## [x] Project P17: explain plugin — concrete-anchored explanation shorthand (plugin v0.1.0, shipped in v0.11.0)
**Goal**: New single-skill plugin `explain`: `/explain <thing>` answers in a fixed anatomy
(what it is → just-enough context → real before/after example → payoff → go-deeper offer)
with modes inferred from the target (options / deeper / steps; explicit argument wins; one
question only on genuine ambiguity). Design grounded in session-transcript research
(2026-07-17: 172 sessions scanned, 104 matching messages, five recurring patterns —
before/after examples, "more context on <item>", options-with-recommendation-and-runner-up,
payoff framing, bigger-picture escalation). Trigger space verified clean against the
74-skill fleet; steps mode carves manual testing out to manual-test-guide. Least-privilege
tools: Read, Grep, Glob, AskUserQuestion, Bash scoped to git diff/log/show.

### Tests & Tasks
- [x] [P17-T01] Session-transcript research + pattern extraction with quotes
- [x] [P17-T02] Pre-skill design: proposal confirmed, interview (modes/triggering/tools), verdict create-new, route home 3 / new plugin / name `explain`
- [x] [P17-T03] Author plugin (plugin.meta.toml, SKILL.md, references/examples.md; description 966 chars after review revision)
- [x] [P17-T04] Wire: `just gen` + `just gen-check` green; marketplace entry generated
- [x] [P17-T05] Docs: docs/skills/explain.md + README section + plugin/skill count bump
- [x] [P17-T06] Dev placement on both tools (dev symlinks, claude-code then codex; static verify pass both)
- [x] [P17-TS01] skill-quality gate: 4 layers run; skill-reviewer findings applied (anatomy scope, steps-mode triggers, session-recap dangling ref, numbered workflow naming Glob + git subcommands, calibration-example fix); re-verified green both tools
- [x] [P17-TS02] Deep load verification: session-backed load pass on both tools (static + deep)
- [x] [P17-T07] Marketplace version fold-in: shipped inside v0.11.0 (P16 release cut on top of the explain commit); release-notes entry backfilled

---

## [x] Project P18: pr-merge-flow post-merge cleanup + guarded default-branch sync (v0.12.0)
**Goal**: After a successful merge, pr-merge-flow surveys cleanup read-only and presents
needs-cleanup vs already-clean lists — every item a named, discrete action with its exact
command (local/remote PR branch, worktrees on the merged branch, prunable entries, stale
merged branches; dirty state report-never-touch) — running only what is multi-select
confirmed (`--auto` report-only). Plus a guarded, ask-first sync of the local default
branch: blocked on dirty state, default checked out in another worktree, local-ahead
commits, or in-progress git ops; guards re-run at execution time (state can change between
survey and click); ff-only (`git fetch origin <default>:<default>` when unchecked-out,
else `git pull --ff-only`) — never bare pull, rebase, or force.

### Tests & Tasks
- [x] [P18-T01] Step 9 cleanup survey + multi-select confirm gate + Red Flags row
- [x] [P18-T02] Step 10 guarded double-checked default-branch sync (joins the step 9 menu) + Red Flags row; repo-hygiene 0.2.0 → 0.3.0
- [x] [P18-T03] Docs page + README row refreshed; gen-check green; re-gated (verify static both tools)
- [x] [P18-T04] CI scrub: 3 private-tooling references in P15/P17 notes removed (commit aeff13a; tree scan clean — latest CI run was red on this gate)
- [x] [P18-T05] Commit + push done (3d5f349); released in v0.12.0 (cut alongside P19)

---

## [x] Project P19: explain follow-up semantics — the altitude ladder (plugin v0.2.0, ships in v0.12.0)
**Goal**: Make `explain` conversation-aware: a bare `explain` (or `explain <guidance>`) right
after an explanation is a follow-up meaning "make that clearer" — climb exactly one rung of
the altitude ladder (anatomy → clarify → deeper → internals), never repeating the rung below.
One similarity test arbitrates everything: similar/bare → climb; argument naming an aspect of
the current subject → steer the climb; argument outside it → new target, restart at anatomy;
genuinely unclear → repeat back the interpretation first. Cold start defined (last substantive
subject, else ask). Design confirmed with user 2026-07-18 (adopt-with-refinements: unified
similarity test + explicit ladder over the five literal rules).

### Tests & Tasks
- [x] [P19-T01] SKILL.md: follow-up section + workflow step-1 hook + red-flag row; description reworked inside the envelope
- [x] [P19-T02] references/examples.md: follow-up ladder calibration example (clarify → deeper → steering → new target)
- [x] [P19-T03] Docs page + README row follow-up-aware; plugin.meta.toml 0.1.0 → 0.2.0
- [x] [P19-TS01] Re-gate: skill-quality layers green; skill-reviewer pass found the two-control-planes issue (modes vs ladder) — reconciled: rungs defined over any mode's first answer, explicit altitude jumps set ladder position, above-internals terminal state, cold-start boundary; description 990 chars
- [x] [P19-TS02] Deep load verification passed on both tools post-change
- [x] [P19-T04] Release v0.12.0 cut via skill-harness-release (with P18's pr-merge-flow work): bump, RELEASE-NOTES, tag, push

---

## [x] Project P20: explain gap diagnosis — replace the ladder (plugin v0.3.0, v0.13.0)
**Goal**: Replace the altitude ladder's mechanical climb with gap diagnosis, per user design
discussion 2026-07-18: a follow-up `explain` means "not enough to act on" — re-read the prior
answer and diagnose the block, trying remedies in observed-frequency order (too specific →
step back to bigger picture [most common]; unclear language → plain words; missing/vague
example → sharpen). Rewrite-over-append default (expansion woven in; append only small
self-contained deltas; never repeat material unimproved). Undiagnosable gap → ask which part
is unclear, with candidates (rare path). Action anchor adopted as root principle: "just
enough context" = enough for the action in front of you (what it changes, value, rationale,
fit); no live action → enough to recognize when it matters later — reshapes the default
anatomy's context section, not just follow-ups.

### Tests & Tasks
- [x] [P20-T01] SKILL.md: diagnosis section replaces ladder; action-anchored anatomy context; workflow/deeper-row/red-flag updates; description re-fit to envelope
- [x] [P20-T02] references/examples.md: diagnosis walkthrough (step back → sharpen → steer → new target → ask)
- [x] [P20-T03] Docs page + README row + plugin.meta.toml 0.2.0 → 0.3.0
- [x] [P20-TS01] Re-gate: reviewer third pass (1 major: remedy-1 shape conflict; 3 moderate: anchor placement/boundary, circular go-deeper close; 6 minor) — all 10 fixed: deeper back to explicit-only, follow-ups keep prior mode shape, anchor moved to Rules with discriminator, non-circular close, description slimmed to 895 chars
- [x] [P20-TS02] Deep load verification passed on both tools post-fix
- [x] [P20-T04] Release v0.13.0 cut: bump, RELEASE-NOTES, tag, push

---

## [x] Project P21: project-harness sandbox trigger boundary (plugin v0.1.3)
**Goal**: Keep the broad project/plan trigger focused on tracked work while
explicitly routing Lima/VM/sandbox execution-environment setup to the new
`sandbox-lima`, `sandbox-prepare`, and `sandbox-project` skills.

### Tests & Tasks
- [x] [P21-T01] Valid frontmatter description distinguishes PROJECTS.md/
      project-state management from guest execution setup; removed the legacy,
      unsupported `when_to_use` key while preserving its trigger content
- [x] [P21-T02] SKILL.md trigger-boundary section, red flag, and deliberate
      non-responsibility added with a concrete routing example in docs
- [x] [P21-T03] README row refreshed; project-harness 0.1.2 → 0.1.3
- [x] [P21-TS01] Generated manifests, public-repo scrub/parity checks,
      gen-check, quick validation, and static load verification green

---

## [x] Project P22: repo-finder plugin — one-command repo resolution for agents (plugin v0.1.0)
**Goal**: New single-skill plugin `repo-finder`: thin skill + single-file zero-dependency uv
Python CLI resolving repo names to local paths + identity facts (origin, default branch,
checkout/worktree/nested kind with worktree→main linkage, branch, dirty, tooling profile)
via config-bounded multi-root depth scan; gh REST-first remote org fallback (GraphQL as
configured fallback); deterministic ranking (kind → root order → depth; recency displayed,
never ranked — the consuming LLM decides). Evidence-based: dual session-history audit
(2026-07-19, 164 Claude + 505 Codex sessions) found ~1 in 8 sessions burning tokens on repo
location/identity (~90K tokens direct, 500–10K per episode, resident for 25–581 turns), plus
pervasive gh GraphQL rate-limit errors motivating REST-first. Conforms to CLI Design
Standard v1.4.14 (small-CLI profile, minimal tier; CONFORMANCE.md seeded). Phase 2 (not
started): cache tier, primarily for remote facts.

### Tests & Tasks
- [x] [P22-TS01] Test suite first: 20 subprocess tests (fixture tree with checkout, group-dir, worktree, vendored-nested, excluded; exit codes 0/2/3/4/5; JSON contract + error schema; REST-first gh stub; init conflict) — all pass
- [x] [P22-T01] CLI script `skills/repo-finder/scripts/repo-finder` (uv shebang, stdlib-only, argparse verb-first)
- [x] [P22-T02] Interface spec `docs/cli-interface.md` + `CONFORMANCE.md` (cli-standards plan mode, v1.4.14 pinned)
- [x] [P22-T03] SKILL.md (agent-side trigger description, ≤1000 chars) + plugin.meta.toml; `just gen`/`gen-check` clean
- [x] [P22-T04] Docs: `docs/skills/repo-finder.md` + README section + plugin/skill counts
- [x] [P22-T05] Dev placements on both tools (dev symlinks, claude-code then codex; static verify pass both)
- [x] [P22-TS02] skill-quality gate: content (desc 830 chars, no collisions, least-privilege Bash, no personal paths) ✓, docs (page + README, zero placeholders) ✓, conventions (meta.toml, marketplace, gen-check) ✓, loads (static load verification pass both tools, 0 err/0 warn) ✓
- [x] [P22-T06] Release: harness version bump + RELEASE-NOTES (shipped in marketplace v0.14.0)

---

## [>] Project P23: repo-finder phase 2 — remote-only TTL cache (plugin v0.3.0; shrinks after P24 — search-filtered find no longer needs org-list caching)
**Replaced by P90**: an optional repo index answers the same lookups and also finds repos by meaning.

**Goal**: Cache the one thing v1 still fetches live from the network: gh org repo listings.
Store per-org as `$XDG_CACHE_HOME/repo-finder/orgs/<org>.json` with a `fetched_at` stamp;
config gains `[cache] enabled = true` / `ttl_hours = 24`; R5.9 controls `--refresh` (force
refetch) and `--no-cache`; stale-but-present list served with a stderr note when gh is
unreachable (graceful offline); corrupt cache self-heals by refetch. CONFORMANCE.md caching
axis flips to yes. Evaluated 2026-07-19: v1's live local reads already eliminated the
audited token waste — this is latency/API-budget convenience on the miss path only
(~1–2s + 1–4 REST calls per remote event, low single digits/week). Explicitly rejected:
caching the local scan (stale-path risk vs <1s saved; live facts can't be cached anyway).

### Tests & Tasks
- [ ] [P23-TS01] Tests first: TTL expiry triggers refetch; `--refresh` bypasses fresh cache; offline falls back to stale with stderr note; corrupt cache file self-heals
- [ ] [P23-T01] Cache read/write + TTL in `gh_org_repos`; `[cache]` config keys; `--refresh`/`--no-cache` flags
- [ ] [P23-T02] Docs: cli-interface.md (flags, cache path), CONFORMANCE.md caching axis + R5.9, skill page note
- [ ] [P23-T03] plugin.meta.toml 0.1.0 → 0.2.0; `just gen`/`gen-check`; re-run skill-quality

---

## [x] Project P24: repo-finder v0.2.0 — remote correctness round (user feedback 2026-07-19)
**Goal**: Fix four field-tested findings from first real use. F1 (🔴): remote failures
silently collapse into "not in configured roots" (`gh_org_repos` → None swallowed by
`or []`) — track remote state, branch the miss message, exit 1 for degraded searches per
R6.3 partial-failure (not 5; R6.1 reserves 5 for conflict), JSON code `remote_lookup_failed`.
F2 (🔴 at 500-600 repos): `per_page=100` single page silently truncates → false not-founds;
`find` switches to server-side name filtering via the Search API (one call, KBs, vs 6+
paginated calls, MBs), `org` paginates internally with `--limit` as total cap + truncation
warning. F3 (🟡): rate-limit detection by stderr prose → authoritative `gh api rate_limit`
check on failure. F4: skill-native script invocation contract (PATH → announced skill base
dir → well-known placements), cross-platform Claude Code + Codex, any install mode —
bootstrap-repo PATH plumbing explicitly rejected as machine-specific.

### Tests & Tasks
- [x] [P24-TS01] Tests first per finding: degraded-state trio (failed org → exit 1 + honest message + JSON schema), search-path stub for find, org pagination + truncation warning, rate-limit authoritative check
- [x] [P24-T01] F1: remote_state/failed_orgs tracking, branched hints, exit 1 degraded
- [x] [P24-T02] F2: Search API find (live-verify user:/org: qualifier mechanics first), paginated org + warning
- [x] [P24-T03] F3: `gh api rate_limit` authoritative detection, prose match demoted to hint
- [x] [P24-T04] F4: SKILL.md invocation ladder, cross-platform
- [x] [P24-T05] Docs/spec/CONFORMANCE updates (exit table, R10.3 waiver narrowed), meta 0.2.0, gen, skill-quality re-gate, commit

---

## [x] Project P25: question-walkthrough — adaptive one-question-at-a-time decision engine (plugin v0.1.0)
**Goal**: New single-skill plugin: gather open questions from four sources (conversation
mining, pointed-at doc, inline list, task systems), confirm the pile, sequence by leverage
(answers that could moot/reshape others first), walk one AskUserQuestion at a time with
explain-anatomy context, re-plan the remaining pile after EVERY answer (drop mooted loudly,
reorder, add follow-ups with consent), record decisions at their source, close with an
outcome table. Carved vs project-refine (project scoping), html-codesign (async batch page),
explain (owns context anatomy). Built first in the 2026-07-19 three-skill round because
session-loose-ends (smorin-harness P16) delegates its confirmation loop to this engine.
Name chosen for future family grammar (question-*).

### Tests & Tasks
- [x] [P25-T01] SKILL.md (desc 988 chars, pure markdown); plugin.meta.toml; gen/gen-check green
- [x] [P25-T02] Docs page + README section + counts (eight plugins, twenty skills)
- [x] [P25-TS01] Gate: dev placements both tools, static verify pass, no placeholders
- [x] [P25-TS02] Deep load verification: session-backed load pass both tools (claude 2.1.215, codex 0.144.6), no findings

---

## [x] Project P26: reader-steps — agent→human handoff style spec (plugin v0.1.0)
**Goal**: New single-skill plugin distilled from a field-submitted "i-have-adhd" skill via a
question-walkthrough design session (2026-07-19): keep the manual-steps discipline, drop the
global always-on styling. Three trigger classes (agent-impossible actions, manual
verification handoffs, user-claimed work; decisions explicitly excluded — asked via
question-walkthrough, never listed); seven block rules (end placement, done-so-far recap,
numbered verb-first bounded steps, exact values, inline mentions restated, ✓ verification
per step, no tangents/closes with next move); cross-turn live-instruction restating with
position + completion sweep; matter-of-fact error shape incl. failed reader steps.
Architecture: skill = canonical spec; always-on ~12-line digest deployed to
~/.claude/CLAUDE.md (via smorin-bootstrap dotfiles) and ~/.codex/AGENTS.md — a skill can't
reliably self-trigger on what a response turns out to contain.

### Tests & Tasks
- [x] [P26-T01] SKILL.md (desc 988 chars) + plugin.meta.toml; gen/gen-check green
- [x] [P26-T02] Docs page + README section + counts (nine plugins, twenty-one skills)
- [x] [P26-T03] Digests: dotfiles/claude-CLAUDE.md (smorin-bootstrap) + ~/.codex/AGENTS.md
- [x] [P26-TS01] Gate: placements both tools, static verify pass, no placeholders

---

## [x] Project P27: reader-steps v2 — format spec from five prototyping rounds (plugin v0.2.0)
**Goal**: Turn the v1 prose rules into a full format spec, designed by rendering one realistic
handoff in competing formats each round (2026-07-19/20). Landed: bounded frame (blockquote
rail as container, horizontal rules separating header/steps/footer); header carrying
`0/N · [tracked-id] · tag XX` with a `Completes:` binding by exact ID and title; steps
grouped by surface under merged intent-carrying dividers; five surfaces incl. new 🖥️ desktop/
system UI; outcome-titles rule (titles never echo button labels — dissolves title/body
redundancy); notation contract (mono = type it, bold = click it, ▸ = one hop); ✓ default with
`Done when:` escalation; scale ladder (1 step inline / 2–3 light / 4+ full / 8+ adds Map and
Stop points with divider ranges); breadcrumb → hop-per-line past ~3 hops or on a caveat;
reactive actions nested inside their triggering step; cross-turn scoreboard re-render;
count/ID consistency rule. Worked renders split to references/formats.md per house style.

### Tests & Tasks
- [x] [P27-T01] SKILL.md rewritten (desc 996 chars) + references/formats.md with renders at every scale
- [x] [P27-T02] Both always-on digests refreshed (dotfiles/claude-CLAUDE.md, dotfiles/codex-AGENTS.md in smorin-bootstrap)
- [x] [P27-T03] plugin.meta.toml 0.1.0 → 0.2.0; docs page + README row rewritten; gen/gen-check green
- [x] [P27-TS01] Gate: static verify caught a YAML colon-space in the description (would have loaded with all frontmatter silently dropped) — fixed, re-verified pass

---

## [x] Project P28: pr-merge-flow Chrome fallback for GraphQL-blocked thread resolution (plugin v0.4.0)
**Goal**: Close the one failure the quota ladder cannot climb out of. pr-merge-flow reserves
GraphQL for exactly two operations — reading `isResolved` per review thread and the
`resolveReviewThread` mutation — and neither has a REST equivalent, so an exhausted GraphQL
budget stalls the Iron Law itself (`gh` porcelain, `gh api`, and `curl` all bill the same
endpoint). Add a narrow escape hatch: drive the PR's web UI via the claude-in-chrome tools,
whose session-authenticated internal endpoints draw on a different quota pool. Scope is those
two operations only — never a poll, never a merge, never `javascript_tool`. Guarded on both
ends: `decide_fallback_route` weighs the hourly GraphQL reset clock (near reset → bounded
wait beats opening a browser; secondary limits publish no reset → straight to browser) and a
confirmation gate fires in **every** mode including `--auto`, because suppressing
review-judgment questions is not consent to drive the user's logged-in Chrome. Reply-over-REST
precedes the browser resolve so a failed leg leaves a replied-but-open thread, never a silent
resolve; every click is verified by re-reading state; 2–3 failed interactions degrade to a
ready-report naming which threads were resolved, replied-to, or untouched.

**Out of Scope**
- Browser as a general fallback rung for any rate-limited call (thread replies, check status)
  — core budget is separate and ample; revisit only if the field shows it is needed.
- `--browser` / `--no-browser` flags and a `browser-fallback:` prefs key (deferred with the above).
- Description edit: left unchanged at 978/~1000 chars — the fallback adds no firing moments,
  so trigger budget is better spent elsewhere; keeps this a pure capability change (no overlap re-scan).

### Tests & Tasks
- [x] [P28-T01] `references/browser-fallback.md`: trigger conditions, reset guard + route contract, gate, procedure, degrade path, never-does list
- [x] [P28-T02] `decide_fallback_route` body — core-floor-first ordering, secondary limits straight to browser (no reset clock), reset-window wait; three knobs (`wait_max` 600s, `core_floor` 100, +5s buffer) documented as tunable policy
- [x] [P28-T03] Wiring: SKILL.md steps 1/3/4 + 4 Red Flags rows + See-also; polling.md escape-hatch section; triage.md pointers at both GraphQL blocks
- [x] [P28-T04] `allowed-tools` + 7 claude-in-chrome tools (read/click only; `javascript_tool`, `file_upload`, `gif_creator`, `read_network_requests` excluded)
- [x] [P28-T05] plugin.meta.toml 0.3.0 → 0.4.0; gen + gen-check green (all three manifests carry 0.4.0)
- [x] [P28-T06] Docs page + README row refreshed
- [x] [P28-T08] Post-review fixes: `read_page` restored (find caps at 20 matches — wrong-thread click risk); screenshots allowed as diagnostic-only, clicks stay `ref`-based (no grant change — `screenshot`/`zoom` are `computer` actions)
- [x] [P28-T09] Cross-tool browser entry points: availability table (Claude Code `claude-in-chrome` / Codex `chrome@openai-bundled` / neither → `stop`); ruled out `browser@openai-bundled` (in-app browser has no logged-in GitHub session) and `computer-use@openai-bundled` (no element refs → would force forbidden coordinate clicking); ref rule holds on every harness
- [x] [P28-T10] Live dogfood on PR #4 disproved the click path: `read_page` `filter:interactive` does not enumerate GitHub's Resolve buttons (identical output at depth 15 and 40 — rendered lazily, absent from the a11y tree); `find` returns them but anonymous (N identical labels, no thread identity); collapsed/outdated threads render no button at all. On the live PR every returned ref belonged to a thread that must NOT be resolved. Degraded without clicking — the bounded degrade path prevented a silent resolve
- [x] [P28-T11] Redesign to read-only: browser supplies `isResolved` only and annotates a REST-built inventory (REST carries `databaseId`, path, line, author, `in_reply_to_id`), so the ID bridge never has to survive the page. Resolution stays GraphQL-only; threads are replied-to and left open until quota returns. Resolves CodeRabbit CR-3 and dissolves CR-4
- [x] [P28-T12] CodeRabbit CR-1/2/4/5: gate states count only when known ("not yet known" at preflight); mandatory owner/repo/PR identity check from the page's own canonical URL before trusting content; idempotent replies (skip if one already exists via `in_reply_to_id`) in SKILL.md + triage.md; screenshots ephemeral by default, `save_to_disk` only with explicit consent
- [x] [P28-T13] `allowed-tools` 7 → 5 browser tools: `read_page` and `find` dropped (read-only procedure calls neither; they survive only as the documented evidence for why clicking fails). Distinct from the earlier bad drop — verified against the procedure, not a grep
- [x] [P28-T14] Red Flags: browser-cannot-click, valid-is-not-unclear (do not ask about strategy when the rubric names the action), new-bot-comments-are-step-5-not-a-re-plan
- [>] [P28-T10..T13] SUPERSEDED by T15-T17 — the read-only retreat was based on a wrong negative result; see below
- [x] [P28-T15] Retraction: the browser CAN resolve. Verified live on PR #4 — clicked a Resolve control by `ref`, thread flipped. The earlier "provably cannot" rested on three errors: (a) never scrolled — `read_page` reflects what is RENDERED and GitHub renders threads lazily, so depth 15 vs 40 tested the wrong axis entirely; (b) proposed the `#discussion_r<id>` anchor test and never ran it; (c) circular reasoning — treated this skill's own "never click by coordinate" style rule as evidence that clicking was impossible
- [x] [P28-T16] Correct architecture — per-thread anchoring, never enumeration: REST supplies the authoritative thread list with `databaseId`; navigate to `…#discussion_r<databaseId>` renders that one thread; `read_page` then carries its controls AND its permalink, so identity is confirmed before any click. Dissolves the enumeration hazards at once (no anonymous refs, no `find` 20-cap, no document-order assumption, no lazy-render dependence) and supplies CodeRabbit CR-3's ID bridge — the permalink carries the same `databaseId` REST uses
- [x] [P28-T17] Thread ledger keyed by `databaseId`: the thread set is live, not a snapshot. Re-fetch and merge every cycle and after every push; new entries run the identical verify → validate → (refute+resolve | fix+comment+resolve) loop; completion requires every ledger entry resolved. Counting open buttons is NOT a verification signal — observed 2→5 mid-run as Greptile posted a new thread while lazy content rendered. Verify per-thread by re-reading that thread's own state
- [x] [P28-T18] `allowed-tools` restored to 7 browser tools: `computer` is the only actuator and needs a `ref` from `read_page`/`find`; granting the actuator without a ref producer leaves coordinate-clicking as the only path — an incoherent config, and the direct cause of the earlier bad drop
- [x] [P28-T19] Retained from the CodeRabbit pass regardless of the retraction: mandatory PR-identity check (CR-2), idempotent replies (CR-4), ephemeral screenshots (CR-5), gate states count only when known (CR-1). Plus a standing rule: negative results need the same rigor as positive ones — vary the axis that matters before declaring impossibility, and never cite a house rule as proof a capability is absent
- [x] [P28-T20] Greptile P1: REST review-comments returns `id`/`node_id` — no `databaseId` (that is GraphQL's name for the same integer). Verified against the live API; corrected across all five files. Procedure had named a field absent from the endpoint it told you to call
- [x] [P28-T21] ID correlation table from real values: comment integer (REST `id` = GraphQL `databaseId` = page `#discussion_r<id>`) is the ONLY identifier on all three surfaces — which is what makes per-thread anchoring possible. Thread node id (`PRRT_…`) is GraphQL-only and is exactly what `resolveReviewThread` needs, so an exhausted GraphQL budget cannot even name the thread to the mutation — the structural reason the browser path must exist. `PRRC_` vs `PRRT_` prefix sanity check
- [x] [P28-T22] Greptile: a Red Flags row still asserted "the browser path is read-only" after the retraction, telling users to reject the documented fallback exactly when GraphQL is blocked. Fixed, plus a stale See-also line
- [x] [P28-T23] Greptile: REST inventory used `per_page=100` and treated one page as authoritative — past 100 review comments GitHub paginates and omitted threads get merged over. Now `gh api --paginate` / follow `Link` before declaring the set complete
- [x] [P28-T24] Endpoint asymmetry recorded: reply is `…/pulls/{n}/comments/{id}/replies` (PR number) but single-comment GET is `…/pulls/comments/{id}` (no PR number). Appending an id to the list route 404s and reads exactly like a deletion — it is not. Confirm disappearance against a fresh paginated list. (Hit live this session; a transient `unexpected EOF` on the retry nearly compounded it — errors are "no data", never a state change)
- [x] [P28-T25] Greptile: procedure replied (step 6) before reading thread state (steps 7-8), but the REST inventory carries no `isResolved` and lists resolved/unresolved identically — so a literal run posts replies to threads a reviewer already auto-resolved. Observed live this session: Copilot auto-resolved its own thread 3617915140 once the fix landed. Reordered to anchor → confirm identity → read state → (already resolved: record and skip) → reply → click → verify
- [x] [P28-T26] Re-review cycle policy: bound raised 3 → 4, and the bound now ends in a CHECK-IN rather than a silent stop — report the ledger by id, then ask. Options: continue-until-clean (no cycle limit, bounded instead by a 10-minute wall clock, polling rules still apply inside it), gate/merge now, or stop. New prefs keys `cycle-bound` and `continue-until-clean` for repos that always want one answer. Rationale from this run: five cycles happened and convergence made continuing feel obviously right — which is exactly when a run is most tempted to keep going on its own judgment
- [x] [P28-TS01] Gate: skill-quality on pr-merge-flow; static verify both tools
- [x] [P28-T07] Commits 8e3f848 / 13d8e52 / 502e5a6 on `feat/pr-merge-flow-browser-fallback` (rebased onto origin/main — release/v0.14.0 was squash-merged as 998ce09)

---

## [x] Project P29: reader-steps — every step carries its address (plugin v0.3.0)
**Goal**: Close the gap between "the step names an action" and "the reader can start it".
A browser step reading "your app's settings page" and a terminal step reading `just update`
are both incomplete — the first withholds the URL, the second withholds both the working
directory and any evidence that `just` resolves on the reader's PATH. Add one authoring
rule covering all five surfaces: every step states where it starts. Browser gives the
literal deep-link URL; terminal gives the working directory (carried once on the group
divider when the group shares one, per-step when it doesn't) plus an executable that
resolves — a bare command name only when `command -v` was actually run this session,
otherwise a full path or a runner invocation (`uv run`, `npx`). Desktop and phone steps
name the app and how it opens. Two corollaries: placeholders the reader must substitute
say where their value comes from, and an address that cannot be sourced is stated as a
known gap rather than guessed. The rule ships to both delivery paths — the canonical
SKILL.md and the always-on digest in global instructions, since the unprompted behavior
comes from the digest.

**Out of Scope**
- Per-step prerequisite/install checks ("if `gh` is missing, `brew install gh`") — roughly
  doubles step length and turns the handoff block into a setup guide; the executable-address
  rule already covers the failure it targets.
- Description edit: frontmatter and meta descriptions left unchanged (996/~1000 chars). The
  rule changes what a rendered step contains, not when the skill fires — a pure capability
  change, so no overlap re-scan and no README row churn.

### Tests & Tasks
- [x] [P29-T01] SKILL.md `## Every step says where it starts` — per-surface address table,
      terminal's two halves (directory + resolvable executable), substitution sourcing,
      "unknown beats invented"; placed before `## Navigation and reactive steps`
- [x] [P29-T02] Red Flags: 4 rows — obviously-in-the-repo-directory, `gh`-is-definitely-installed,
      they'll-find-the-settings-page, plausible-looking-URL
- [x] [P29-T03] `references/formats.md` — existing worked renders corrected (they violated the
      new rule: RB.2–RB.4 ran `op`/`gh`/`git` with no directory, NM.12 ran a bare `just update`
      on a machine whose PATH the bootstrap had just rewritten)
- [x] [P29-T04] `references/formats.md` `## Addresses` — shared-directory-on-divider vs
      per-step form, the three correct executable forms, placeholder sourcing, honest-gap render
- [x] [P29-T05] plugin.meta.toml 0.2.0 → 0.3.0; gen + gen-check green
- [x] [P29-T06] Docs page refreshed (README row unchanged — description unchanged)
- [x] [P29-T07] Digest sync: the reader-task block in global instructions gains the address rule.
      Lives outside this repo — `~/.claude/CLAUDE.md` is a dotbot symlink into
      `smorin-bootstrap/dotfiles/claude-CLAUDE.md`, so it ships as smorin/smorin-bootstrap#8
      on branch `docs/reader-steps-address-digest`. Required, not optional: the unprompted
      path reads the digest, never SKILL.md
- [x] [P29-TS01] Gate: skill-quality PASS on all four layers — description byte-identical at
      996 chars (no collision re-scan owed), zero placeholders, gen-check green,
      cross-tool load verification green on claude-code + codex, 0 blocking findings
- [x] [P29-T08] Merged: smorinlabs/smorinlabs-harness#7 as `c03ace1` and the digest as
      smorin/smorin-bootstrap#8 → `1233b39`; both mains fast-forwarded after the four checks.
      Live on both tools — `~/.claude/skills/reader-steps` and `~/.agents/skills/reader-steps`
      both serve the address section, `~/.claude/CLAUDE.md` carries the digest rule, and
      cross-tool load verification passes on claude-code + codex, 0 blocking findings.
      Note for future verifies: pass the realpath, not the placement symlink — the
      cross-tool verifier copies the dir to wrap it and ENOENTs on a symlink
- [x] [P29-T09] Scrub regression fixed (plugin 0.3.0 → 0.3.1). The v0.3.0 merge turned `main`
      RED: CI `static-checks` "No private-tooling references" flags any mention of the private
      cross-tool verifier, and five references shipped — two of them the address rule's own
      not-on-PATH examples, which reached for the most familiar such binary on this machine.
      Examples now use `~/.local/bin/demo-cli`, matching the `demo-repo`/`mylib`/`myapp`
      convention already in these files, so no real private tool name can re-leak. Gap worth
      noting: skill-quality's scrub is generic (secrets, PII, absolute personal paths) and does
      not run the target repo's own CI rules — it reported PASS while CI was failing

---

## [x] Project P30: question-walkthrough v0.2.0 — pre-read turns + note directives (user feedback 2026-07-23)
**Goal**: Fix two field-reported failures at the contract level. (1) Context never seen: the
walk put context "in the question text" / same-turn chat, but text bundled in the same turn
as an AskUserQuestion call does not function as context — the dialog takes over before it is
read. New Iron Law: every non-obvious question gets a pre-read (why it exists, impact,
trade-offs, pros/cons, terms — sufficiency standard, explain anatomy) delivered as a chat
turn that ENDS before the dialog fires; the user's reply opens the question turn. Steady
state rides the next pre-read on the turn that processed the previous answer (one round-trip
per question). Reproduced live during the fix itself: the draft-approval gate bundled the
draft with its dialog and the draft went unread — root cause is the turn boundary, not
"context in chat". (2) Note directives dropped: the old rule covered only
notes-as-option-modifiers. Notes now classify three ways — modifier (apply immediately) /
directive-extra / directive-redirect — directives get a one-line repeat-back + quick confirm
(short enough to live in the confirm question's own body) and run in an end-of-walk batch by
default; immediate only when the note says so. Redirected questions park and return after
the batch unless mooted. Tally gains `queued`; the closing table gains directive outcomes.
Frontmatter description byte-identical — capability change, minor bump, no overlap re-scan.

### Tests & Tasks
- [x] [P30-T01] SKILL.md: Iron Law callout; step 4 rebuilt as pre-read turn → question turn;
      new step 5 (note classification); steps 6–8 renumbered (queued tally, end-of-walk
      batch before the parked pass); Red Flags +4 rows, 2 retargeted
- [x] [P30-T02] plugin.meta.toml 0.1.0 → 0.2.0 + meta description refresh; gen + gen-check green
- [x] [P30-T03] Docs page + README row refreshed to the new contract; zero placeholders
- [x] [P30-TS01] Gate on the WORKTREE path (placement still serves pre-edit text):
      skill-quality layers 1–4 pass; cross-tool static verify both tools — verdict pass,
      0 errors / 0 warnings / 3 info; headless E2E skipped loudly (the changed contract is
      interactive AskUserQuestion turn cadence — headless -p cannot answer dialogs;
      smoke-test live post-merge)
- [x] [P30-T04] v0.2.1 loophole-closing round (field report from a second session, same day:
      same-turn prose may NEVER RENDER AT ALL — user receives only the question UI). Iron Law
      rebuilt as two per-turn rules — delivering turn: the pre-read is the turn's final
      content, no tool call of any kind after it (the tool call opens the NEXT turn); asking
      turn: no prose the user needs, dialog-internal content only. Five same-turn-prose
      loopholes patched: pile-confirmation list ends its turn; sequencing rationale rides a
      turn-ending message; re-evaluation narration ends the turn even before simple questions
      (only a nothing-changed continuation goes straight to dialog); intake-source listing
      moved inside the dialog options; batch reports end their turn before parked re-asks.
      Red Flags +2 (tool-call-after-pre-read, status-line-above-dialog); docs page phrasing
      universalized; meta 0.2.0 → 0.2.1
- [x] [P30-TS02] Gate: guard grep clean, zero placeholders, gen + gen-check green,
      cross-tool static verify both tools pass

---

## [x] Project P31: html-explain + a shared confirm-first triage for both page skills (plugin v0.8.0)
**Goal**: Add `html-explain` — read-only explainer pages for settled material — and stop
the two HTML page skills from being decided by accident. Both now run one shared
context-triage preflight, classify recent context by density (many unanswered questions →
codesign; settled design/implementation/results → explain), state their confidence, and
**always confirm before generating** — including on explicit invocation with an argument,
because an argument settles the page type, not its contents. Each offers the other when
triage disagrees with the request, and both name the one genuine overlap: a recently-asked
question can be *posed* (codesign) or *deep-dived* (explain). Codesign is scoped to
UNANSWERED questions only; answered ones are explainer material.

The explainer's distinguishing move is **budgeting by difficulty before drafting**: rate each
outline section by intrinsic difficulty, name what *kind* of hard it is (that column selects
the principles and the remedy), and spend the page accordingly — preventing uniform depth,
the default failure. Because the map is pre-registered, enrichment cannot be justified after
the fact. Clarity canon ships advisory, indexed by symptom, never as rules.

**Out of Scope**
- Explainer overlays for technical-minimal and high-contrast-dark (cascade derives from
  tokens; an explainer's components vary with its subject, so no fixed vocabulary yet)
- Any decision round-trip on the explainer page — read-only is the contract

### Tests & Tasks
- [x] [P31-T01] `plugins/use-html-theme/references/context-triage.md` — the shared preflight:
      two-bucket classification, density→confidence table, the always-fires gate, both gate
      shapes with worked examples, answered-questions rule, the stated overlap, handoff
- [x] [P31-T02] `html-explain` SKILL.md — 11-step loop (triage → outline → difficulty map →
      draft → critique → enrich → judge → whole-page review → theme → render → deliver);
      hard rules incl. read-only contract, pre-registered enrichment, dataviz carve
- [x] [P31-T03] `references/difficulty-map.md` — intrinsic vs extraneous, the kind-of-hard
      → remedy table, budget allocation, anti-gaming property
- [x] [P31-T04] `references/explanatory-canon.md` — layers 1 & 3 advisory, symptom-indexed
- [x] [P31-T05] `references/visual-encoding.md` — delegation rule by mark-meaning, the
      portability finding (dataviz is binary-bundled, absent on Codex), standalone rules
      E1–E8 incl. Okabe–Ito
- [x] [P31-T06] `references/enrichment-ladder.md` — rungs 0–7 with costs, difficulty→rung
      table, widget bar, calibration targets
- [x] [P31-T07] `assets/explainer-scaffold.html` — self-contained, neutral tokens, components
      keyed to the canon
- [x] [P31-T08] Birchline explainer overlay (`themes/birchline/explain.md`)
- [x] [P31-T09] html-codesign: preflight gate section, 2 hard rules, 3 gotchas, See also;
      description rewritten for the gate + sibling carve
- [x] [P31-T10] plugin.meta.toml 0.7.0 → 0.8.0 + description/keywords; gen + gen-check green
- [x] [P31-T11] Docs page + README row + section blurb; zero placeholders
- [x] [P31-TS01] Gate on the WORKTREE path (placement still serves pre-edit text):
      quality layers 1–3 pass. L1 frontmatter valid both skills, name unique fleet-wide,
      descriptions 988/994 chars (under the ~1000 envelope), allowed-tools fully used on
      both (no granted-but-unused). L2 docs page + README row + section blurb, zero
      placeholders. L3 meta well-formed, marketplace listed, gen-check green. All four repo
      CI guards clean (personal paths, private-tooling needle, README/docs placeholders)
- [x] [P31-TS02] Cross-tool static verify both tools — html-explain and html-codesign each
      pass on claude-code and codex, 0 errors / 0 warnings (info only: codex static covers
      the manifest, and a codex 0.145.0 vs verified 0.142.5 version-drift note)
- [x] [P31-TS04] Deep (session-backed) cross-tool verify — closes the codex static-coverage
      gap that static verify flags on itself ("manifest only"). html-explain: deep PASS on
      BOTH tools, skills coverage true, zero deep findings. html-codesign: deep PASS on
      claude-code; codex deep errors with skipReason=timeout. **Not introduced here** —
      reproduced identically against the pre-edit html-codesign in the main checkout, so it
      is pre-existing and almost certainly size-related (that skill carries ~300 SKILL.md
      lines, 6 references, a page template, a validator and fixtures, vs html-explain's
      lighter tree). Tool-level codex verdict stays `pass`; not a blocker for this PR, worth
      its own look later
- [x] [P31-T12] Neighbor carve: `explain` gains a See-also pointing its "inline in chat,
      always" rule at html-explain as the page destination; body-only change, description
      byte-identical, so no overlap re-scan. explain plugin 0.3.0 → 0.3.1
- [x] [P31-T13] PR #15 review round — 5 findings, all valid, all fixed. **P1 (Greptile),
      the serious one**: the gate presented its question list / candidate targets as prose
      in the SAME turn as AskUserQuestion, and this repo's own P30 established that
      same-turn prose may never render — so the gate could collect approval for a page the
      user never saw, which is worse than no gate. Same bug class P30 fixed in
      question-walkthrough, reproduced in a new skill. Fix: the Iron Law — pre-read ends its
      own turn with NO tool call after it, dialog opens the next; plus belt-and-suspenders
      self-sufficient option labels ("Generate the page for these 4 (sec-01…sec-04)", each
      explainer option naming its own target) so the dialog survives the pre-read being
      lost. Propagated into both SKILL.mds, both gate shapes, smoke tests, and a gotcha each.
      P2 (Greptile): `question-walkthrough` was missing from the explainer gate's options —
      the conversational route is now a named option in BOTH gates. 3× (Copilot): step-number
      drift left by the difficulty-map insertion — difficulty-map.md 4 refs and SKILL.md 2
      refs realigned to the 11-step loop
- [x] [P31-T14] Merged as PR #15 (merge commit b8466ca, verified via REST `merged_at`);
      main fast-forwarded c3392ff → b8466ca — the fast-forward, not the merge, is what put
      the html-codesign gate live on both tools. Worktree + local/remote branch removed after
      `merge-base --is-ancestor` confirmed against origin/main (`branch -d` warns
      "not merged to HEAD" on a repo parked on a stale main — HEAD-relative, not the question
      asked). html-explain dev-placed on claude-code and codex, static verify pass each.
      Released as marketplace v0.16.0 (new skill = minor)
- [x] [P31-TS03] Headless E2E was skipped loudly — the changed contract on both page skills is
      an interactive AskUserQuestion gate, and headless `-p` cannot answer dialogs — so it was
      closed by live smoke test instead. Operator confirmed both skills fire their gate in a
      fresh session (2026-07-25): *"Both were tried and they both work."* **Scope of this row
      is exactly that: the general case.** The explicit-invocation-with-an-argument case is
      tracked separately as TS05 and is NOT covered here
- [x] [P31-TS05] Targeted regression check: invoke each page skill EXPLICITLY WITH AN ARGUMENT
      (e.g. `/html-codesign the caching questions`) and confirm the pre-read still lands on its
      own turn before any dialog, and that no file is written until the answer. This is the
      loophole most likely to erode, because an argument makes skipping the gate feel most
      defensible — which is precisely why the skill hard-rules that an argument shortens the
      gate but never removes it. Split out of TS03 after PR #18 review (Greptile P1): the
      original row carried its own caveat that this case was unconfirmed while still reporting
      `[x]`, so the tracker claimed full verification with a named regression case unverified
      Passed 2026-07-26 — operator ran the fresh-session smoke test and confirmed.

### Automated Verification
- `just gen-check` exits 0
- Both SKILL.md descriptions ≤ ~1000 chars
- No unfilled placeholders in `docs/skills/html-explain.md`

### Manual Verification
- Invoke `/html-codesign` explicitly with an argument — the gate still fires and lists
  questions with IDs before generating anything
- Invoke `html-explain` when context is mostly open questions — it offers codesign instead
- A generated explainer opens from `file://` with the network off

---

## [x] Project P32: shared delivery close-out for both HTML page skills (plugin v0.9.0)
**Goal**: Both page skills end by telling the user where the file is and what they might
want to do with it — additively, changing nothing that already exists in either delivery
step. Two parts. (1) **The full absolute path, on its own line, every time**, promoted to a
hard rule in both skills: a relative path is only meaningful from a working directory the
reader cannot see, and whoever opens the file is routinely not in the shell that made it;
when the file landed somewhere temporary the close-out says so, since scratch paths get
reaped. (2) **Then ask what's next** — as a prose list, not a dialog, because the path must
stay visible and prose sharing a turn with AskUserQuestion may never render (the same Iron
Law that governs the triage gate).

Every offer is strictly conditional, because an offer the session can't fulfil or the user
can't take costs them a reply to decline: browser-open only when the session can actually
reach a browser (never web-hosted / remote / headless / display-less sandbox, where the
command reports success while nothing opens — in doubt, don't offer); `shelf` only when
that skill is installed, and otherwise not mentioned at all, not even as a suggestion to
install it; save-location whenever the file sits somewhere temporary or anywhere the agent
chose rather than the user — **read from context, never a fixed ranking**, since a ladder
errs both ways (filing a repo-bound design doc into a general library, and proposing a
permanent home for a page nobody reopens). Recommend not saving at all when the page is
ephemeral; that is a real answer, not a non-answer.

**Out of Scope**
- Any change to existing delivery text — additive only
- A `reader-steps` handoff block (considered and set aside: the operator's always-on digest
  already covers it, and a read-only page's single "open the file" action is the one-line
  form, not a block)

### Tests & Tasks
- [x] [P32-T01] `plugins/use-html-theme/references/delivery-close.md` — the shared close-out:
      absolute-path rule with rationale, prose-not-dialog rule, three conditional offers with
      their negative cases, per-platform open commands, gotchas table
- [x] [P32-T02] html-codesign step 7 + html-explain step 11 — append the close-out pointer;
      existing text untouched
- [x] [P32-T03] "Deliver the absolute path" added to both skills' Hard rules
- [x] [P32-T04] Smoke-test item added to both (path on its own line; offers conditional)
- [x] [P32-T05] See-also entry in both skills
- [x] [P32-T06] plugin.meta.toml 0.8.0 → 0.9.0 + description; marketplace 0.16.0 → 0.17.0;
      gen + gen-check green
- [x] [P32-T07] Docs: close-out section on both per-skill pages; README section blurb;
      RELEASE-NOTES v0.17.0 entry
- [x] [P32-TS01] Gate on the WORKTREE path: cross-tool verify both skills — claude-code and
      codex each PASS, 0 errors / 0 warnings (the pre-existing `_generated` advisory is gone
      this round). Descriptions unchanged at 988 / 994 chars, under the ~1000 envelope.
      gen-check + just all green; all four CI guards clean
- [x] [P32-T08] Save-location rewritten from a ranking to a context read (user feedback):
      signals are what this session already does, what the repo already does, a new
      repo-fitting home flagged as new, `shelf` for standalone work with no clean home, and
      "don't save this" for ephemera — stated as examples, not a taxonomy
- [x] [P32-T09] PR #17 review round — 5 findings, all valid, all fixed. **P1 (Greptile,
      verified with a runnable repro)**: browser-open templates were unquoted, so any path
      containing a space (`My Documents`, `Application Support`) splits into multiple args
      and opens the wrong target or nothing; the Windows form was also wrong — `start` takes
      its first quoted argument as the window TITLE, so `start "C:\...\page.html"` opens an
      empty console. Fixed: quote every path, and use `explorer` on Windows, which parses
      identically from cmd.exe and PowerShell (Copilot independently flagged the same line).
      P2 (Greptile): both skills' inline summaries narrowed the save trigger to "temporary",
      suppressing the offer for a durable location the AGENT picked — trigger broadened in
      both. 2x (Copilot): `references/delivery-close.md` read as relative to `docs/skills/`
      on the docs pages — now qualified as being at the plugin root
- [x] [P32-T10] Clipboard offer added (user request), gated identically to browser-open:
      only on the user's own machine. Flagged as the SHARPER remote failure — a clipboard
      write reports success into a clipboard the user cannot reach, where a browser-open
      visibly does nothing. Uses `printf '%s'` not `echo` so no trailing newline rides into
      the clipboard; per-platform (pbcopy / wl-copy / xclip / Set-Clipboard), path quoted
- [x] [P32-T11] CodeRabbit round (5 more, landed after the first poll window; all valid):
      MD040 bare fence tagged `text`; **a pre-existing contradiction surfaced** — codesign
      step 7 opened with "open/preview it when the platform can", looser than the new gate,
      so a remote session could still get a no-op offer (the only place this PR touched
      existing text, and it had to); "temporary or unchosen" propagated to README and
      plugin.meta.toml, which still said temporary-only; and **direct-copy install was
      broken for plugin-root references** — copying `skills/<name>/` alone leaves
      `../../references/` dangling. That last is NOT introduced here (context-triage.md has
      shipped with the same exposure since v0.16.0); fixed in the docs by directing
      direct-copy installs to take the whole plugin directory. Dev-symlink and plugin
      installs were always fine — the symlink resolves to the plugin root
- [x] [P32-T12] Second Greptile round on the same line, also with a repro, also valid:
      double-quoting fixed word-splitting but NOT expansion — inside `"..."` a POSIX shell
      still resolves `$name`, executes backticks, and terminates at an embedded `"`, and
      PowerShell expands `$` in double quotes too, so a path containing any of those is
      interpolated rather than passed through. Switched to single quotes on POSIX and
      PowerShell (cmd.exe keeps double quotes — no `$`/backtick expansion there), for both
      the open and clipboard tables, with the `'\''` / `''` escape for a literal quote noted
- [x] [P32-T13] Fourth Greptile round, again with a repro, again valid — and it landed on my
      own claim: T12 asserted "cmd.exe is the exception, it has no expansion", which is true
      for `$` and backticks and WRONG in general. cmd.exe expands `%VAR%` inside double
      quotes, so a path containing a literal `%USERNAME%`/`%TEMP%` segment (legal on NTFS) is
      rewritten before Explorer sees it, and `%%` escapes only in batch files, not at an
      interactive prompt. Fix: drop the cmd.exe row entirely and direct Windows opens through
      PowerShell; if cmd is genuinely the only shell and the path contains `%`, don't offer
      the open — print the path for the user to paste into Explorer's address bar
- [x] [P32-T14] Post-merge review sweep found two unresolved P1s on merged PRs — read before
      resolving, and both were real. (1) **PR #15, shipped in v0.17.0**: the html-codesign
      worked example ended with "Generate it for these four?" INSIDE the pre-read block, while
      the rule eleven lines below forbids exactly that — an agent follows the example over the
      prose, so the shipped text demonstrated the same-turn bug v0.16.0 existed to fix. The
      shared context-triage.md had been corrected during v0.17.0; the skill's inline copy had
      not. Fixed, with an explicit note on why the example stops where it does.
      (2) **PR #18**: TS03 read `[x]` while its own body admitted the with-an-argument case was
      unconfirmed — the tracker claimed full verification with a named regression case open.
      Split into TS03 (general case, confirmed) + TS05 (argument case, open); P31 back to `[~]`
- [x] [P32-T15] S1 CLOSED — the html-codesign codex deep-verify timeout does not reproduce.
      Five consecutive runs after the fleet quieted: `--tool codex` alone 21s pass, both-tools
      27s / 22s / 27s pass, and a 19s html-explain baseline run. My earlier "almost certainly
      size-related" call was WRONG on cause — the payload gap is real (99 KB / 11 files vs
      55 KB / 6) but costs ~2s, nowhere near a timeout. Environmental: load average 14 with a
      Lima VM plus two Codex hosts running when the failure was seen. html-codesign has now had
      session-backed validation on BOTH tools, so the coverage gap that motivated S1 turned
      out never to have existed. Lesson recorded rather than the conclusion alone: one deep-verify failure on a
      loaded box is not evidence about the artifact — re-run quiet before diagnosing
- [x] [P32-TS02] Live smoke: generate one page with each skill and confirm the delivery prints
      an absolute path and offers only what this session can actually do
      Passed 2026-07-26 — operator ran the fresh-session smoke test and confirmed.

---

## [x] Project P33: vendor plugin-root references into citing skills (harness-kit)
**Goal**: A skill directory copied on its own must still resolve every **declared plugin-root
shared reference** it uses. Two skills (`html-codesign`, `html-explain`) currently read
plugin-root files via `../../references/` across 8 call sites. That path escapes a lone copied
skill tree, so generation must place deterministic copies at
`references/_shared/<name>.md`, migrate the citations, and make an unreadable destination a
hard error in every install mode. This guarantee is intentionally narrower than "every
reference the skill cites": sibling-skill theming paths are a known separate problem.

**Shape decided by codesign 2026-07-26** (`vendored-refs-codesign.html`, 5/5 answered):
- `ch-01-a` **copy, not symlink** — symlinks are the one thing that reliably does not survive
  a zip, a drag-and-drop, or Windows without developer mode, which is the exact failure being
  fixed. Cost is ~14 KB per skill.
- `ch-02-a` **commit the copies** — gitignoring keeps diffs clean but leaves "clone the repo,
  copy one skill folder" broken, which is the most likely real path.
- `ch-03-a` **land at `references/_shared/<name>.md`** — cannot collide with a skill's own
  references, and the underscore reads as generated.
- `ch-04-a` **both drift guards** — a header banner catches whoever opens the file, a
  `gen-check` failure catches the edit that ships anyway. They catch different people at
  different moments. **Extended 2026-07-26 (operator):** a pre-commit hook (T22) adds a third
  guard at commit time, catching the committer before either.
- `ch-05-a` **automatic** for any skill declaring and citing a plugin-root reference, **plus**
  a per-plugin freshness opt-out (per note-05). The escape hatch suppresses only the
  `gen --check` staleness comparison; `gen` still regenerates copies on every run, and target
  existence can never be waived.

**Two open questions from the codesign, both resolved before scoping:**
- `q-03` surfaced that `references/_shared/` alone is insufficient: the skill still *cites*
  `../../references/…`, which escapes the copied tree, so the file would be present at the new
  location while the citation pointed outside it. Mirroring the source path does not rescue
  this either. **Resolution: stop citing `../../` entirely** — skills cite
  `references/_shared/<name>.md`, a path inside themselves, and the generator guarantees it
  exists. One citation, four install modes, no dual-path fallback, no citation rewriting.
- `q-02` asked how copies stay fresh. **Resolution:** `harness-kit gen` copies on every run;
  `gen-check` compares each destination with its rendered expected content and fails on drift
  — the same `_write_if_changed` model already keeping manifests fresh, and the same check
  that satisfies `ch-04-a`.

**Bootstrap note (PR #20 review, Greptile):** the first draft of T01 detected skills by their
`../../references/` citations while T02 deleted exactly those citations — so after a single
run the generator could never find the skills again, and the new path named only a destination
with no source. The second draft made every literal `_shared` path a declaration, but that
turned examples and prose into phantom configuration. **Final resolution:** each participating
SKILL.md carries an explicit fenced `harness-kit-shared-references` declaration block. Each
entry names a plugin-root reference basename; operational citations still use
`references/_shared/<name>.md`. Generation scans SKILL.md only, pairs declarations with
citations, and resolves the source by convention to
`plugins/<plugin>/references/<name>.md`.

**Opt-out note (PR #20 review, Greptile P1):** the first constraint set also hard-errored
whenever `check_freshness = false` coexisted with an operational `_shared` citation — which
made the opt-out illegal for exactly the participating plugins it was meant to govern, and
legal only where it was vacuous. **Final resolution:** the flag suppresses only the staleness
comparison in `gen --check`; `gen` still regenerates copies on every run, and
destination-existence checking is unconditional in every mode. The original defect (a citation
whose destination exists nowhere) stays structurally impossible because existence checking
never depended on this flag.

**Adversarial-review note (2026-07-25):** two independent reviews from different model
families converged on findings 1–7: unsafe opt-out semantics, self-locating source text,
banner/comparison contradiction, an unpassable acceptance criterion, missing orphan pruning,
an unstated harness-kit repin prerequisite, and a doctor design that violated its own check
model. Their convergence is why P33 changed before implementation rather than shipping these
defects and repairing them afterward.

**Known deferred boundary:** `html-explain/SKILL.md` and
`html-codesign/references/theming.md` also cite sibling-skill theme paths under
`../use-html-theme/references/themes/`. A standalone skill copy still loses that plugin
theming. P33 neither vendors those sibling-owned files nor claims to make those citations
portable; scope a separate fallback/project before testing that broader promise.

**Install-mode evidence before implementation:**

| Mode | Evidence now | P33 completion evidence |
| --- | --- | --- |
| Codex marketplace install | Real install; all four `_shared` destination paths pass at v0.9.1 | Repeat with generated content and resolution checks |
| Dev symlink | Real placement verified | Repeat resolution checks |
| Direct copy of one skill | Real copy verified; plugin-root citations escape the copy | Must resolve every declared plugin-root shared reference |
| Claude plugin install | **Mechanism proven, this plugin's install pending.** A real marketplace install materializes nested skill subdirectories of the same shape `_shared` will use — `claude-plugins-official/cloudflare/1.0.0/skills/cloudflare/references/<sub>/<file>.md`, a real directory, 315 such files across the cache — and a skill reads that shape relatively today (`use-html-theme/SKILL.md:59` cites `references/themes/<name>/tokens.md`). Not yet proven: an end-to-end install of THIS plugin post-P33. The earlier "source type not supported" failure was a local-path marketplace attempt, which tests the source type, not the installer's directory handling | End-to-end install of this plugin after P33, reading both page skills through the installed tree |

**Out of Scope**
- Changing how any skill's own (non-shared) references work
- Vendoring sibling-skill theme files or claiming full standalone-plugin theming
- Any runtime/install-time resolution — this is a build-time copy only
- Version bumps or implementation edits in this spec-only PR; all such work is represented
  below as future task rows

### Tests & Tasks
- [x] [P33-T01] harness-kit: generate each explicitly declared plugin-root reference from
      `plugins/<plugin>/references/<name>.md` to
      `plugins/<plugin>/skills/<skill>/references/_shared/<name>.md`. Render the destination
      as `banner(source_relative_path) + source_bytes`, matching the `_write_if_changed` model
      in `harness-kit/src/harness_kit/manifests.py`; the banner path must be deterministic,
      POSIX-style, and repo-relative, never an absolute checkout path that would trip CI's
      tracked-file home-directory scrub
      Done — implemented in harness-kit v0.3.0 (PR #3, 42 feature tests) and hardened in
      v0.3.1; deterministic repo-relative banner rendering covered by its unit suite.
- [x] [P33-T02] Rewrite the 8 call sites in `html-codesign` + `html-explain` to cite
      `references/_shared/<name>.md`; delete the `../../` form and add the explicit declaration
      block from T09. This migration must execute only at ordered delivery step T16, after the
      released harness-kit revision is locked and proven in a fresh environment
      Done — executed as the T17 migration (PR #24); 8 call sites, zero ../../references/
      remain.
- [x] [P33-T03] `gen-check`: compare each destination with rendered expected content
      (`banner(source_relative_path) + source_bytes`), not raw source bytes; fail on stale or
      hand-edited content (when freshness checking is enabled, per T04), unreadable source,
      unreadable/missing destination, declaration /
      citation mismatch, non-repo-relative banner, and exact-case mismatch. Resolve and compare
      path components with exact spelling so a case-insensitive local filesystem cannot mask
      a failure on case-sensitive `ubuntu-latest`
      Done — implemented in harness-kit v0.3.0 (PR #3, 42 feature tests) and hardened in
      v0.3.1; rendered-content comparison plus exact-case mismatch detection covered by its
      unit suite.
- [x] [P33-T04] Add the explicit per-plugin schema
      `[generated_shared_references] check_freshness = false`; automatic freshness checking is
      the default. The setting suppresses only the staleness/source-equality comparison in
      `gen --check` for that plugin's generated `_shared` destinations; `harness-kit gen`
      still regenerates copies on every run, and destination-existence checking is
      unconditional — an `_shared` citation with no readable destination is always a hard
      error in both `gen` and `gen --check`, regardless of the setting
      Done — implemented in harness-kit v0.3.0 (PR #3, 42 feature tests) and hardened in
      v0.3.1; the usable freshness opt-out (staleness-only, existence always unconditional)
      covered by its unit suite.
- [x] [P33-T05] Keep `skill-system-doctor` at its documented 12 checks: use Check 1's
      fleet-wide `gen-check` for canonical source freshness, and extend Check 9 to resolve
      installed targets. A missing generated reference is a NON-baselineable error, never an
      advisory/baselineable Check 9 finding and never "healthy" because of T04
      Done — executed as T20 (smorin-harness PR #34, shipped v0.12.0).
- [x] [P33-T06] `.gitattributes linguist-generated` on the vendored paths so reviews fold them
      Done — landed in PR #24 (linguist-generated on _shared paths).
- [x] [P33-T07] Rewrite the self-locating sentences in plugin-root
      `references/context-triage.md` and `references/delivery-close.md` so generated copies do
      not instruct the reader to escape via `../../references/<name>.md`; make generation
      refuse any declared source whose bytes contain the literal `../../references/`
      Done — implemented in harness-kit v0.3.0 (PR #3, 42 feature tests) and hardened in
      v0.3.1; source refusal on the literal `../../references/` string covered by its unit
      suite.
- [x] [P33-T08] Add `_shared` orphan pruning modeled on `_prune_orphan_vendors`, but scoped to
      banner-owned generated references rather than `scripts/_vendor`. Cover citation removal,
      skill rename/removal, and source rename/removal, with declared-reference precedence:
      while a declaration or operational citation still names a copy, a missing or renamed
      source is a hard error and the destination is preserved, never pruned — only unreferenced
      generated copies are prunable orphans. Toggling `check_freshness` must never
      change the generated set or trigger pruning. Normal `gen` removes
      proven generated orphans; `gen --check` reports them and exits nonzero without deleting
      them
      Done — implemented in harness-kit v0.3.0 (PR #3, 42 feature tests) and hardened in
      v0.3.1; declared-precedence pruning of only unreferenced generated copies covered by its
      unit suite.
- [x] [P33-T09] Replace literal-text auto-declaration with one fenced
      `harness-kit-shared-references` block in each participating SKILL.md. Parse only that
      structured position, accept normalized plugin-root basenames only, reject malformed,
      duplicate, traversal, typoed, case-mismatched, or unmatched entries, and document the
      load-bearing SKILL.md-only scan scope. Literal examples/prose outside the block must not
      silently create copies
      Done — implemented in harness-kit v0.3.0 (PR #3, 42 feature tests) and hardened in
      v0.3.1; declaration-block validation (malformed/duplicate/traversal/typoed/case-mismatched
      entries) covered by its unit suite.
- [x] [P33-T10] Add schema validation to `load_meta` for the
      `[generated_shared_references]` table and its `check_freshness` boolean; reject unknown
      tables/keys and wrong types so a typoed opt-out cannot be silently discarded while
      misleading the plugin author
      Done — implemented in harness-kit v0.3.0 (PR #3, 42 feature tests) and hardened in
      v0.3.1; meta schema validation (unknown tables/keys, wrong types) covered by its unit
      suite.
- [x] [P33-T11] Extend `plugins/use-html-theme/scripts/validate.py` beyond html-codesign and
      the Claude manifest: resolve declared references for BOTH `html-codesign` and
      `html-explain`, cover `_shared` and `.codex-plugin/plugin.json`, and add negative tests
      for typoed declarations, missing sources, missing destinations, stale contents, orphaned
      copies, and `check_freshness = false` masking staleness but never a missing destination
      Rescoped 2026-07-27: html-explain now has the same depth of structural AND content
      checks as html-codesign — SKILL.md frontmatter, each reference file, and
      component-coverage + token-purity checks on its scaffold and birchline overlay. It has
      no validator-script checks because html-explain ships no validator script (a real
      structural difference from html-codesign, not a gap). The row's _shared negative tests
      and codex-manifest checks are superseded by the v0.3.0 generator's own guards (gen-check
      in CI + lefthook + doctor).
- [x] [P33-T22] Wire the freshness check into a pre-commit hook in this repo so drift is
      caught at commit time, not only by the banner (reader) and CI (push): run
      `just gen-check` from committed hook wiring — the repo currently has no hook
      framework, so introduce one (lefthook, the fleet's hook manager convention)
      rather than an untracked `.git/hooks` script. A stale or hand-edited
      `_shared` copy must fail the commit that would ship it; document the hook install
      step alongside the existing `just` recipes. Order-independent: the hook runs
      the pinned gen-check as-is, so it may land before the T12–T19 chain completes — but
      P33 does not close without it (see Automated Verification)
      done — `lefthook.yml` (local `gen-check` hook) + `lefthook install`
      documented in README's Hooks note; TDD-proven fail-then-pass against a hand-edited
      `_shared` file

### Ordered Delivery (hard dependency chain)
- [x] [P33-T12] **1 — implement and test harness-kit:** complete T01, T03, T04, and T07–T10
      in harness-kit, including unit regressions equivalent to its existing orphan-prune and
      `_write_if_changed` coverage; do not migrate consumer citations against an unreleased
      local checkout
      done — harness-kit PR #3 merged (merge commit 24a3b9c), 42 tests collected in test_shared_references.py
- [x] [P33-T13] **2 — release the generator:** release the harness-kit change and record its
      immutable Git revision plus exact release tag; downstream work must consume that release
      rather than an ambient source checkout
      done — released as v0.3.0 = d25979ed
- [x] [P33-T14] **3 — pin the exact release:** add
      `tag = "vX.Y.Z"` to harness-kit's `[tool.uv.sources]` Git entry in this repo's
      `pyproject.toml`; the tag must identify the immutable revision recorded by T13
      done — this PR
- [x] [P33-T15] **4 — bump the lock deliberately:** update this repo's `uv.lock` away from
      `72cf4e1` to the exact T13/T14 revision. CI uses `uv sync --locked`, so neither citation
      migration nor generated copies may land first
      done — this PR, lock moved 72cf4e1 → d25979ed
- [x] [P33-T16] **5 — prove the pin in a fresh environment:** perform a clean
      `uv sync --locked`, record the installed harness-kit version and Git revision, and run
      its focused unit suite before changing any citation
      done — fresh `uv sync --locked` proof in this PR's body
- [x] [P33-T21] **6 — fixture-repo end-to-end proof:** before any consumer migration, run the
      released generator against a disposable fixture repo, never the live checkout — either a
      scratch copy of `smorinlabs-harness` or a synthetic minimal repo with
      `plugins/<plugin>/references/<name>.md` plus one citing SKILL.md (runnable any time
      after T13's release). Cover two end-to-end scenarios: (1) happy path — declare + cite,
      run `gen`, confirm banner + copy land at `references/_shared/<name>.md`, `gen --check`
      exits 0, and the skill folder copied alone to a scratch directory still resolves the
      reference; (2) failure path — delete the destination and confirm `gen --check` exits
      nonzero naming it, then set `check_freshness = false` and confirm staleness is masked
      while the missing destination still hard-errors
      done — fixture transcript in Task 1 report / PR body
- [x] [P33-T17] **7 — migrate declarations/citations:** execute T02 only after T16 proves the
      released generator is active and the T21 fixture proof has passed; include the T07
      source-text rewrite and T06 attributes in
      the same consumer migration
      done — 8 call sites in html-codesign + html-explain SKILL.md migrated to
      `references/_shared/<name>.md`, declaration blocks added, self-locating sentences in
      context-triage.md/delivery-close.md rewritten, .gitattributes added (this PR)
- [x] [P33-T18] **8 — generate committed outputs:** run the pinned `harness-kit gen`, inspect
      every repo-relative banner and `_shared` destination, and commit only the outputs derived
      from the declarations migrated in T17
      done — pinned v0.3.0 `gen` produced exactly 4 `_shared` copies with repo-relative
      banners; `just all` green; lone-copy proof passed for both skills (this PR)
- [x] [P33-T19] **9 — prove the pinned failure gate:** from the migrated state, remove or make
      unreadable a declared destination without changing its source, confirm the pinned
      `harness-kit gen --check` exits nonzero and names that destination, then restore it with
      `gen`. Repeat with T04 enabled to prove the freshness escape hatch cannot hide absence
      done — transcript in PR body
- [x] [P33-T20] Coordinate the cross-repo doctor delivery for T05 in
      `smorin-harness` (currently skill-fleet plugin v0.11.0): update the doctor's SKILL.md and
      docs page without adding a 13th check, bump the plugin version, regenerate manifests,
      run its validation, and release the updated plugin
      Done — code merged in the doctor PR; shipped as smorin-harness v0.12.0 (skill-fleet 0.12.0).
- [x] [P33-TS01] Install-mode matrix: prove declared plugin-root shared references resolve in
      all four rows of the evidence table — real Claude plugin install, real Codex marketplace
      install, dev symlink, and **direct copy of a lone skill folder** (the regression)
      Done 2026-07-27 — all four modes proven with generated content: real Codex marketplace
      install (8/8 resolution checks in the versioned cache), dev symlink (doctor Check 9 live
      run resolved all 8 installed citations), direct copy (T21 fixture lone-copy + real-skill
      scratch copies), and real Claude GitHub-marketplace install (below).
- [x] [P33-TS02] Drift test: hand-edit a vendored copy, confirm `gen-check` fails
      Proven by the T22 hook PR's TDD transcript: a hand-edited vendored copy blocked the commit with gen-check naming the stale file (PR #26).
- [x] [P33-TS03] Fleet regression: `gen-check` green across all 9 plugins after the change
      Done — fleet-wide gen-check green in CI on every merge since the migration, plus the T16
      fresh-env run.
- [x] [P33-TS04] Real-Claude gate — **narrowed 2026-07-26; the mechanism half is already
      proven.** A real marketplace install DOES materialize nested skill subdirectories at the
      `_shared` shape: `claude-plugins-official/cloudflare/1.0.0/skills/cloudflare/references/`
      `<sub>/<file>.md` is a real directory from a real install (315 such files across
      `~/.claude/plugins/cache`), and a skill reads that shape relatively today —
      `use-html-theme/SKILL.md:59` cites `references/themes/<name>/tokens.md`, one level
      deeper than `_shared` needs. So the installer's directory handling is NOT in question.
      What remains: an end-to-end install of THIS plugin after P33 ships, reading both page
      skills through the installed tree and resolving every declared `_shared` destination.
      That needs `/plugin marketplace add` + `/plugin install` — in-session slash commands with
      no CLI equivalent (`claude plugin` exposes only details/enable/disable/eval), so it is an
      operator step, not automatable. Note for whoever runs it: the earlier "source type your
      Claude Code version does not support" failure came from a LOCAL-PATH marketplace attempt
      and tests the source type, not directory handling — install from the GitHub marketplace
      Done 2026-07-27 — operator ran /plugin marketplace add + /plugin install from the GitHub
      marketplace; 8/8 validation checks in the installed cache (4 bannered _shared files, 4
      in-place citation resolutions, zero escape paths). The first attempt caught a real defect
      — marketplace author fields violated Claude Code's schema — fixed in harness-kit v0.3.1 +
      PR #29 before the passing retry.
- [x] [P33-TS05] Linux case gate: on case-sensitive `ubuntu-latest`, exercise an intentionally
      mis-cased source, declaration, and destination; each must fail with an exact-case
      diagnostic, while the correctly cased generated tree passes
      Done — case-gate tests (mis-cased source/destination/citation) merged in harness-kit
      PR #6, green on case-sensitive ubuntu-latest CI.

### Automated Verification
- `just gen-check` exits 0 with vendored copies present and fresh
- `uv sync --locked` in a fresh environment installs the exact tagged harness-kit revision
  recorded by T13–T16
- Each page-skill folder copied alone to a scratch directory resolves every **declared
  plugin-root shared reference** under its own `references/_shared/`
- A migrated `_shared` citation with a missing/unreadable destination makes the pinned
  `harness-kit gen --check` exit nonzero, including when freshness checking is opted out
- `gen --check` reports rather than deletes stale (freshness-checked plugins only), missing,
  exact-case-mismatched, and orphaned generated references; write-mode `gen` deterministically
  repairs or prunes them
- The T21 fixture-repo proof passed against the released revision before any live-repo
  citation changed
- The T22 pre-commit hook is wired and fails a commit that would ship a stale or missing
  generated reference
- The broader sibling-skill theming citations remain explicitly deferred, not silently
  downgraded into this acceptance criterion

---

## [>] Project P34: pr-merge-flow argument-hint (plugin v0.7.1) — publish folded into P35
**Goal**: pr-merge-flow's `--auto`/`--confirm`/`--ready`/`--deep` flags were documented
only in the SKILL.md body's `## Arguments` section (prose the model reads on load), never
in frontmatter — so the `/`-menu's tab-completion had nothing to show, even though the
skill honors the flags correctly when typed by hand. Add `argument-hint` to frontmatter,
matching the pattern already used by three `project-harness` skills
(`arguments`/`argument-hint`, documented in that plugin's `_conventions.md`, sourced from
the official `code.claude.com/docs/en/skills.md` spec). No `arguments:` list — these are
flags, not positional args, so `argument-hint` alone carries the shape.

**Out of Scope**
- Rewriting the body `## Arguments` prose — unaffected, still the source the model reads.
- Backfilling `argument-hint` onto other repo-hygiene skills (`ci-audit`, `manual-test-guide`,
  `readme-sync`, `version-check`) — none currently take flags/args; no gap to close there.

### Tests & Tasks
- [x] [P34-T01] `argument-hint: "[--auto|--confirm|--ready] [--deep]"` added to
      `pr-merge-flow/SKILL.md` frontmatter
- [x] [P34-TS01] Cross-tool verifier deep-mode check on `plugins/repo-hygiene`
      (claude-code + codex): both `pass`/`warn`(pre-existing, unrelated `_generated` info on
      claude-code manifest only) — zero findings attributable to the new field on either
      tool; codex deep mode loads the plugin in a real sandboxed session with 0 findings
- [x] [P34-T02] plugin.meta.toml 0.7.0 → 0.7.1; `just gen` + `gen-check` green
- [x] [P34-TS02] Gate: skill-quality — content ✓ (frontmatter valid, description unchanged
      at 1021 chars, no placeholders), docs ✓ (per-skill page + README row already present,
      unchanged), conventions ✓ (`gen-check` green, listed in marketplace.json), loads ✓
      (see P34-TS01) — 0 blocking findings
- [>] [P34-T03] Commit, push, PR, merge — held locally at the closeout gate per explicit
      user choice; folded into P35-T04, which publishes this repo's whole
      argument-hint branch (pr-merge-flow + the P35 audit fixes) as one PR
- [x] [P34-T04] Cross-repo follow-up: `smorin-harness`'s `skill-create` (plugin
      `skill-fleet`) updated, via the `skill-create` skill itself, to set `argument-hint`
      whenever a scaffolded skill declares flags/positional args — contingent on this
      project's codex-compatibility result (confirmed compatible; see P34-TS01). Landed as
      `smorin-harness` P36

### Automated Verification
- `just gen-check` exits 0
- Cross-tool verifier deep-mode check on `plugins/repo-hygiene` (claude-code + codex)
  exits 0, no errors, no warnings attributable to `pr-merge-flow/SKILL.md`

---

## [x] Project P35: fleet-wide argument-hint audit — smorinlabs-harness half (7 skills)
**Goal**: P34 fixed pr-merge-flow but assumed (wrongly, per its own Out of Scope note) that
no other repo-hygiene skill needed the same fix. Requested follow-up: audit every skill in
both `smorin-harness` and `smorinlabs-harness` against the `argument-hint` house-style rule
P34/P36 established, one Opus subagent per skill (each free to spawn Sonnet/Haiku search
subagents), dispatched in parallel. This project covers this repo's half: 22 skills audited,
7 needed fixes. The `smorin-harness` half (17 skills, 4 fixes) is tracked as that repo's P37.

**Findings (this repo, 22 skills)**
- **NEEDS_HINT → fixed (7)**: `explain`, `ci-audit`, `manual-test-guide`, `readme-sync`,
  `version-check`, `html-codesign`, `html-explain`
- **Already correct (4)**: `pr-merge-flow` (this project's own fix, sanity-checked),
  `project-add`, `project-audit` (one cosmetic nit — hint says `[--check]` where the body
  documents `--<check-id>`; non-blocking, not fixed here), `project-refine`
- **No args needed (11)**: `factor-architect`, `factor-dedup`, `factor-scan`,
  `using-factor-harness`, `guided-research`, `project-next`, `using-project-harness`,
  `question-walkthrough`, `reader-steps`, `repo-finder`, `use-html-theme` — all fire by
  description-matching alone with no typed invocation surface

**Out of Scope**
- `project-audit`'s `[--check]` → `[--<check-id>]` cosmetic nit — flagged, not fixed;
  functions correctly as written.
- Any smorin-harness finding — that repo's own P37.

### Tests & Tasks
- [x] [P35-T01] 22 Opus audit subagents dispatched in parallel (2 batches of foreground
      calls), each checking frontmatter vs body for real invocation-time argument evidence
      (flags, positional placeholders, a dedicated Arguments section) vs natural-language
      trigger phrases (not arguments)
- [x] [P35-T02] 7 fixes applied in the P34 worktree (`worktree-pmf-argument-hint`):
      `arguments`/`argument-hint` added per skill, placed before `allowed-tools` (or after
      `description` where no `allowed-tools` key exists)
- [x] [P35-T03] 3 plugin.meta.toml bumps (patch, matching P34's classification —
      metadata-only, no behavior change): `explain` 0.3.1→0.3.2, `repo-hygiene` 0.7.1→0.7.2
      (stacks on P34's own 0.7.0→0.7.1), `use-html-theme` 0.10.0→0.10.1; `just gen` +
      `gen-check` green
- [x] [P35-TS01] Diff scan: all 7 edits are single-line frontmatter additions, zero
      description drift (no docs/README refresh owed), zero secrets/personal-paths/placeholders
- [x] [P35-TS02] Gate: cross-tool verifier deep-mode check on all 3 affected plugins
      (`explain`, `repo-hygiene`, `use-html-theme`; claude-code + codex) — 0 errors,
      0 warnings beyond the pre-existing unrelated `claude._generated` info line;
      skill-quality layers 1-3 applied directly (content/docs/conventions all clean, no
      changes owed)
- [x] [P35-T04] Pushed `worktree-pmf-argument-hint`, opened
      [PR #34](https://github.com/smorinlabs/smorinlabs-harness/pull/34) carrying both P34
      (pr-merge-flow) and P35 (this project), per explicit user instruction
- [x] [P35-T05] CI `static-checks` failed on push: 6 literal mentions of the private
      cross-tool verifier's name had leaked into this project's own T01-TS02 write-up above
      (fixed in place — see the reworded text). CodeRabbit also caught the stated "22
      skills" not reconciling with 7+3+11=21 (fixed — `pr-merge-flow` was missing from
      "already correct", now 7+4+11=22, see Findings above). Both fixed, re-verified green,
      PR #34 merged as `bd3e883` — this project's gap became P36 (below)

### Automated Verification
- `just gen-check` exits 0
- Cross-tool verifier deep-mode check on `plugins/explain` (claude-code + codex) exits 0
- Cross-tool verifier deep-mode check on `plugins/repo-hygiene` (claude-code + codex) exits 0
- Cross-tool verifier deep-mode check on `plugins/use-html-theme` (claude-code + codex)
  exits 0

---

## [x] Project P36: local pre-commit mirrors CI's static-checks job
**Goal**: P35's own CI failure (P35-T05) exposed a real gap: `lefthook.yml`'s pre-commit
block mirrors CI's `gen-check` and `plugin-validate` jobs (per its own header comment —
"a stale or hand-edited generated file must fail here, not only on push") but never
mirrored CI's third job, `static-checks` — the personal-path scrub, private-tooling-name
scrub, and README/docs placeholder scrub. That gap is exactly why a literal mention of the
private cross-tool verifier's name reached CI instead of being caught at commit time. Close
it the same way `gen-check` already models: run the identical checks locally.

**Why this project and not a broader fix**: presented as a 3-option plan (mirror CI locally
/ also add a markdown linter to catch formatting bugs like P35-T05's split code-span issue
/ no tooling, habit only) — user picked the first, scoped explicitly to these 3 scrubs.
Markdown linting and the two content-correctness misses (arithmetic reconciliation,
hint-vs-body cross-checking) are carried forward as an explicit personal pre-commit habit
instead, not new tooling — not this project's scope.

**A gap noted, not fixed here**: `static-checks` has a 4th check — marketplace parity
(`plugins/*/` vs `.claude-plugin/marketplace.json`, both directions) — that is *also*
unmirrored locally. Out of scope: the user's request named exactly 3 scrubs. Candidate
follow-up if a parity drift ever reaches CI the same way this one did.

### Tests & Tasks
- [x] [P36-T01] Read CI's `static-checks` job (`.github/workflows/ci.yml`) in full to get
      the exact 3 scrub commands, patterns, and exclusions verbatim
- [x] [P36-T02] Added `no-personal-paths`, `no-private-tooling-refs`,
      `no-placeholders-in-docs` to `lefthook.yml`'s `pre-commit.commands`, same shell logic
      as CI (status-code case/esac), GitHub Actions `::error::` annotations swapped for
      plain `FAIL: ... >&2`. `no-private-tooling-refs` keeps CI's own `needle='skill''smith'`
      quote-obfuscation, which alone is sufficient — the reconstructed needle never matches
      the file's own split-literal source
- [x] [P36-TS01] Positive test: `lefthook run pre-commit` with `lefthook.yml` staged — all
      3 new hooks + `gen-check` pass clean
- [x] [P36-TS02] Negative test (3 scratch files, created/asserted-fail/deleted, never
      committed): a personal path, a real private-tooling-name mention, and a
      `{{PLACEHOLDER}}` in README.md each correctly fail their respective hook with the
      expected message;
      working tree confirmed clean after cleanup
- [x] [P36-T03] Pushed `worktree-lefthook-static-checks`, opened
      [PR #35](https://github.com/smorinlabs/smorinlabs-harness/pull/35), per explicit user
      instruction
- [x] [P36-T04] Copilot review, verified before merge: real finding — `no-private-tooling-refs`
      originally added a `lefthook.yml` self-exclusion CI's own scan doesn't have (CI excludes
      only `.github/workflows/ci.yml`), breaking the parity this whole project exists to
      establish — a plain (non-obfuscated) mention added to `lefthook.yml` later would have
      passed local pre-commit while still failing CI. Removed; re-verified the
      quote-obfuscation alone keeps the file from self-matching, both positive and negative
      re-tested. Second finding (PROJECTS.md task line looked unchecked) was stale — anchored
      to commit `7c00f7a`, already fixed in `72a8eff` before the review ran; replied, no
      code change

### Automated Verification
- `lefthook run pre-commit` (with any file staged) exits 0 on a clean tree
- `lefthook run pre-commit` fails `no-personal-paths` when an absolute personal path is
  staged
- `lefthook run pre-commit` fails `no-private-tooling-refs` when the private tool's name is
  staged
- `lefthook run pre-commit` fails `no-placeholders-in-docs` when `{{`/`TBD`/`<TODO` is
  staged in README.md or docs/

---

## [~] Project P37: pr-merge-flow --one-pass flag (plugin v0.8.0)
**Goal**: Add a `--one-pass` flag to pr-merge-flow: run a single triage/fix pass
(steps 2–4) over the threads present, skip the step-5 re-review cycle entirely,
and always end as a ready-report — never merging, since merging right after a
push without re-checking would merge over reviews still being written (Iron
Law). Orthogonal to the end modes; under `--auto`/`--confirm` the ending
downgrades to the ready-report. The step-3 ledger rule gets a one-pass
carve-out: the work set is fixed at the single pass's inventory, later
arrivals are reported open.

**Out of Scope**
- A prefs-file `one-pass` key (per-invocation by nature; not requested).
- A true read-only/dry-run mode (one-pass still fixes, replies, resolves).
- Edits to references/ (the skipped step 5 means the cycle machinery is
  simply unreached).

### Tests & Tasks
- [x] [P37-T01] `--one-pass` added to `## Arguments` with compose/downgrade
      semantics; step 5 skip line; step 7 ready-bullet mention; step 3 ledger
      carve-out; red-flag row
- [x] [P37-T02] `argument-hint` frontmatter updated to
      `"[--auto|--confirm|--ready] [--one-pass] [--deep]"`; description mode
      list gains `--one-pass` (trimmed elsewhere: 1041 chars vs 1021 baseline)
- [x] [P37-T03] Docs refreshed: `docs/skills/pr-merge-flow.md` (Arguments +
      ledger paragraph) and README row; repo-hygiene bumped 0.7.2 → 0.8.0
      (minor, capability change); `just gen` + `gen-check` clean
- [x] [P37-TS01] Overlap re-scan: no fleet skill uses "one-pass"/"single pass"
      vocabulary (grep over placed SKILL.md descriptions — clean)
- [x] [P37-TS02] skill-quality gate on the worktree copy passes (content ✓,
      docs ✓, conventions ✓ gen-check green, loads ✓ both tools static pass;
      advisory: description 1041 chars vs ~1000 soft envelope, net +20 over
      the 1021 pre-edit baseline after trims)

---

## [x] Project P38: html-codesign wizard-by-default view + plain-language digest (use-html-theme v0.11.0)
**Goal**: The codesign page opens as a step-through wizard by default (one question per screen; explicit Next/Back + "Question N of M" progress with clickable answered/skipped dots; last step's "Finish → review" lands on list view with all sections folded), with a Wizard|List control-bar toggle that resumes the exact question. Opening view is the spec's optional `defaultView` ("wizard" when absent; "list" authorable with a reason); everything after open is DOM-only view state — identical picks export identically. Wizard is engine-owned (body[data-view] + section[data-current] + one .wiz-nav; zero per-section authored DOM). Addendum: every question self-explanatory in clear, plain language — `clear-technical-communication` invoked when available, an approved ~130-word digest embedded in SKILL.md step 2 as the fallback proxy.

### Tests & Tasks
- [x] [P38-T01] Template: wizard CSS + engine (setView/wizGo/wizNext/wizRefresh), View seg, .wiz-nav, body data-view; current step overrides collapsed state; feedback + bottom bar hidden in wizard
- [x] [P38-T02] validate_spec.py: optional defaultView enum ("wizard"|"list"); fixtures exercise valid ("list") and invalid ("carousel") values
- [x] [P38-T03] References: spec-format.md (field row + validator note + invariant), design-notes.md (invariant 6 amended to "all motion is reader-initiated"; 2026-08-09 decision history incl. plain-language addendum)
- [x] [P38-T04] SKILL.md: description (+wizard, trimmed to ~1006 chars), What-this-makes, steps 2/3/6/7, hard rules, smoke-test 6b wizard pass, gotcha; clear-communication conditional + approved digest
- [x] [P38-T05] Wiring: use-html-theme 0.10.1 → 0.11.0 (minor, capability + trigger change); docs/skills/html-codesign.md + README row refreshed; just gen + gen-check clean
- [x] [P38-TS01] Browser smoke test (Chrome, localhost): 22/22 assertions — opens wizard, Back disabled, no auto-advance, Finish → review (list + all folded, List seg active), resume position, dot jump, collapsed-step trap, exports byte-identical across views, zero console errors
- [x] [P38-TS02] Overlap re-scan: no placed skill description uses "wizard" or "step-through"; description avoids question-walkthrough's "one at a time" vocabulary — clean
- [x] [P38-TS04] Deep load verify: pass on both tools (session-backed, 0 err/0 warn)
- [x] [P38-TS05] Headless E2E (claude -p against the worktree skill): fresh session authored a valid defaultView:"list" spec + page (validator exit 0 on file and embedded copy; DOM mirrors spec; wizard chrome present); live check confirms list-opening branch (opens in list, wiz-nav hidden, toggle to wizard works)
- [x] [P38-TS03] skill-quality on the worktree: content ✓ (no PII/placeholders; description 1006 chars, soft-envelope advisory), docs ✓, conventions ✓ (gen-check green), loads ✓ (both tools static pass, 0 err/0 warn)

---

## [x] Project P39: Adopt 8 skills from the private harness (v0.21.0)
**Goal**: Adopt clear-technical-communication, design-by-elements, document-merge, and the five session-* skills (plugin `session`, renamed from `session-recap`) from smorin/smorin-harness, scrubbed of private references.

**Out of Scope**
- The 8 skills that stay private (skill-fleet ×5, repo-secrets ×2, claim-package-name-skill) — each blocked on a private dependency.
- The 3 sandbox skills — deferred by owner decision.

### Tests & Tasks
- [x] [P39-T01] Copy four plugins tracked-files-only (`git archive`); rename session-recap → session
- [x] [P39-T02] Apply scrub manifest A1–A6 before the first commit
- [x] [P39-T03] Redirect the session-handoff effectiveness log to opt-in user scope
- [x] [P39-T04] Regenerate manifests, write 8 docs pages, add 4 README sections
- [x] [P39-T05] Port tests/test_transcript_digest.py and add a pytest CI job
- [x] [P39-TS01] `just all` green (gen-check + 36 tests); scrub gates return zero hits
- [x] [P39-TS02] document-merge research provenance reviewed and accepted (scrub manifest A7)

### Automated Verification
- `just all` — gen-check clean, 36 tests pass
- `git grep` gates: no private-tooling references, no absolute personal paths

---

## [~] Project P40: Fix the 12 surviving PR-42 review findings (v0.23.0)
**Goal**: Fix the 12 findings that survived triage of the 21 AI-reviewer findings inherited from PR #42, as one PR with one commit per finding. Every behavioral fix ships with a regression test that fails before it, and every fix plan gets an adversarial check as it is written.

**References**: `docs/reviews/2026-08-13-pr42-finding-triage.md` — per-finding evidence, verdicts, and the settled shape of each fix.

**Out of Scope**
- The 9 findings closed with no action in the 2026-08-13 owner walkthrough: A1, C1, C7, D2 (refuted with evidence), D1 (already fixed in PR #43), and B3, B8, C6 plus the real half of B6 (design questions the owner elected to close rather than answer).
- Three defects deliberately left standing as a consequence: set semantics in `validate_round_trip.sh` (B3), a non-interactive Phase 8 (B8), and headings at `####` and deeper staying unextractable despite the "no silent drops" guarantee at `document-merge/SKILL.md:29` (B6).

### Tests & Tasks
- [x] [P40-TS01] Regression test: `validate_round_trip.sh` must fail when a merged-doc path does not exist (B4) — asserts against the current vacuous `PASS: 0 markers and 0 entries`
- [x] [P40-T01] B4: hard-fail a missing merged doc, matching the existing line-17 policy for the decisions log; fail when the argument list resolves to zero readable documents
- [x] [P40-TS02] Regression test: a log entry marked `**Status:** Withdrawn` must not fail the gate (B2)
- [x] [P40-T02] B2: skip withdrawn entries in the marker-to-entry comparison; leave `sort -u` untouched per the B3 closure
- [x] [P40-T03] B9: correct the inverted em/en dash rules in `anchor_rules.md` (a dash is removed and each surrounding space becomes a hyphen, yielding `#a--b`); invert the line-42 example; fix its transposed `#54-`/`#45-` digits; re-check `SKILL.md:130`
- [x] [P40-T04] A3: add quoting rules covering every rendered command in `format-spec.md` — `--exec` blocks and the `--compact` line-3 resume command; transcript-derived text never on an executable line and newline-stripped in comments
- [x] [P40-T05] B7: pre-move basename-collision check across the source set, `mv -n`, and directory-prefix disambiguation; non-interactive per the B8 closure
- [x] [P40-TS03] A2: resolve `SCRIPT` from `Path(__file__).resolve().parents[1]` and assert on `result.returncode` in `run()`; suite green from any working directory
- [x] [P40-T06] C3: `session-handoff/SKILL.md:62` degrades to the context fallback when the sibling script is absent; `docs/skills/session-handoff.md:44` names `session-recap/` as required alongside
- [x] [P40-T07] C4: the handoff launch line carries a tilde-anchored full path (`~/<basedir>/<repo>/docs/handoffs/<file>.md`) so a bare copy-paste resolves on any machine and in any repo
- [x] [P40-T08] C5: derive the repo-scoped project directory from `$PWD` instead of globbing all projects; no-transcript case recaps from context; same treatment for `session-handoff/SKILL.md:69`
- [x] [P40-T09] B1: replace the non-runnable verification line in `plan_template.md` with the working pipeline from `SKILL.md:153-156`
- [x] [P40-T10] B5: reword `document-merge/SKILL.md:168` to "source-heading dump for the Phase 7 manual coverage diff"
- [x] [P40-T11] C2: name `T-X-…` in the worked-example rewrite as the test-case identifier family and state that the specification must define its naming scheme
- [x] [P40-TS04] `just all` green (39 tests, up from 36); adversarial check completed on all 12 fix plans

### Fix shapes changed by the adversarial checks
- **B7** — planned directory-prefix disambiguation rejected: a renamed file can never match its Phase 1 baseline entry, since that comparison is a straight prefix swap. `mv -n` rejected as a lone guard because it declines silently and still exits 0. Landed as a pre-move collision check that hard-fails.
- **A2** — planned per-call `returncode` assertion rejected: `test_no_transcript_missing_file` legitimately expects exit 2, and a missing script also exits 2, so the cases are indistinguishable there. Landed as a module-level existence guard.
- **B2** — silently excluding withdrawn entries would have reintroduced the silent-skip defect just fixed in B4, so exclusions are reported in the output.
- **C5** — the snippet lists the project directory instead of globbing it: an unmatched glob errors loudly under zsh before redirection applies.
- **B1** — also carries B7's collision check into the template, since a template one step behind `SKILL.md` recreates the drift B1 is.

### Automated Verification
- `just all` — gen-check clean, full suite green before each PR
- Each new regression test fails against the pre-fix code and passes after

### Manual Verification
- `document-merge` gate fixes exercised against a merge containing a withdrawn CFL entry and a typo'd document path
- A generated handoff's launch line pasted into a session opened in an unrelated repository resolves without a filesystem search

---

## [x] Project P41: Shorten skill descriptions to action-scoped triggers (shipped in v0.22.0)
**Goal**: Rewrite every skill description in this harness to one shape — what it does, "use when" a specific action or event, "not for" at most one or two sibling collisions — using the approved per-skill text, and fold every `when_to_use` field into `description`. Motivation: Claude Code caps the skill listing at 1% of the context window and drops descriptions from the least-used skills first (31 of 58 fleet skills were name-only in one session), and Codex truncates long descriptions; a description that is invisible cannot route.

**References**: Eric Provencher, "Rethinking skills and prompts for GPT-6 Astra" (https://x.com/i/article/2095989703967125509); Claude Code docs, Skills → skill listing budget (`skillListingBudgetFraction`, `SLASH_COMMAND_TOOL_CHAR_BUDGET`).

**Out of Scope**
- Skill bodies, `argument-hint`, README rows, and docs pages — unchanged; README summaries are independent prose, not copies of the description.
- The private harness, agent-fork, and the standalone skill repos — tracked in their own repos.

### Tests & Tasks
- [x] [P41-T01] session ×5 → plugin 0.11.1
- [x] [P41-T02] project-harness ×5 → plugin 0.1.4; `when_to_use` removed
- [x] [P41-T03] repo-hygiene ×5 → plugin 0.8.1; Group 3 approved and applied verbatim
- [x] [P41-T04] factor-harness ×4 → plugin 0.1.2, `when_to_use` removed; repo-finder → plugin 0.2.2
- [x] [P41-T05] html-explain + use-html-theme + html-codesign → plugin 0.11.1; guided-research → plugin 0.1.1; explain → plugin 0.3.3
- [x] [P41-T06] design-by-elements → 0.1.1, document-merge → 0.1.2, reader-steps → 0.3.2; clear-technical-communication → 0.2.1; question-walkthrough → 0.2.2
- [x] [P41-TS01] All 30 descriptions parse as YAML, span 177–465 characters, and contain no `when_to_use`; skill bodies and other frontmatter preserved
- [x] [P41-TS02] `just all`: 40 passed; all 30 worktree skills passed static verification, with docs pages and README entries present. Claude validation covers skills; Codex static validation covers manifests only. Fresh-session loading is recorded under P41-TS03.
- [x] [P41-TS03] After PR #47 merged and local main fast-forwarded, fresh Claude Code (`--model opus`) and Codex sessions showed descriptions for all 30 skills on 2026-09-07 UTC. Each returned an exact source-description prefix without loading skill bodies; both installed skill roots match the merged sources. Claude required the local `skillListingBudgetFraction` setting at `0.02`: its default budget had left some descriptions as bare names. Codex still shortens descriptions, so this verifies discovery, not complete wording visibility or end-to-end skill behavior.

### Automated Verification
- `just all` — gen-check clean, tests pass
- YAML parsing of `plugins/*/skills/*/SKILL.md` confirms all 30 descriptions are 177–465 characters and no `when_to_use` remains; comparison with the base commit confirms skill bodies and other frontmatter are unchanged
- All 13 affected plugins receive one patch bump; the `repo-finder` CLI version is synchronized to 0.2.2

The owner skipped changing the shared numeric character-limit rules on 2026-09-06. All approved replacements meet the existing 500-character plugin conventions; the earlier approximately 900-character draft guidance was not adopted. Frontmatter templates and discovery guidance were updated only to fold `when_to_use` into `description`. The local Claude listing-budget setting in P41-TS03 allocates context space and does not change the shared per-description limit.

### Manual Verification
- Open a new Claude Code session and confirm no harness skill appears as a bare name in the skill listing

---

- [x] Regression Test Status — P41: 40 tests passed in P41-TS02; post-merge discovery verified in P41-TS03.

---

## [~] Project P42: ci-audit → ci-fix — measured, targeted, escalating CI fixes + speed analysis (v0.23.0)
**Goal**: Rename `ci-audit` to `ci-fix` and make it fix CI, not just report on it, in the least CI time possible. Every run measures job durations first (REST jobs endpoint, last 5 completed runs, per-job median/queue/slowest step against a `--slow-threshold`, default 2m). Fix mode triages each red job by class, extracts failing test IDs from the job log, and verifies up a ladder — targeted tests locally, full step locally, only the failed job rerun in CI, then full CI — entering each rung only after the one below is green, with CI waits bounded by the measured duration. `--audit` measures and reports without changes. `--optimize` is a dedicated mode: a read-only sub-agent analyzes each slow job and returns ranked, evidence-backed changes that would make it faster; nothing is applied. Motivation (2026-09-07): jobs that run 10–30 minutes made every fix iteration cost a full suite run to learn whether one test still failed.

**Decisions**: rename over a new skill (the name should carry the primary verb; audit is phase 1 of every run, so `--audit` is an early exit, not a separate flow); optimize runs only on request — the audit always measures and points to `--optimize` when any job is slow or unmeasured; `--optimize` proposes only, applying is a later explicit request; unmeasured jobs are treated as slow.

**Out of Scope**
- Applying speed changes from `--optimize` (a later explicit request, shown as a diff).
- Merging or review-thread work (`pr-merge-flow` hands failures here and resumes).
- The `smorin-harness` neighbors that name `ci-audit` (`repo-please-setup` description and see-also; `_routing.md` naming example) — a second PR in that repo after this one merges. The `release-publishing-setup` description in the unmerged `feat/release-publishing-setup` worktree stays stale until that branch merges.

### Tests & Tasks
- [x] [P42-TS01] `tests/test_ci_profile.py` (13): real run fixture `tests/fixtures/ci_fix/jobs_fast_run.json` (run 34088065449) profiles 4 jobs `fast` at 2m and reclassifies at `--threshold 10s`; median across runs, in-progress jobs excluded from samples, `unmeasured` class, queue wait separate, `wait_bound_s = ceil(1.5 × (median + queue))` with a 60s floor, slowest step from step timestamps, skipped (0s) and cancelled (truncated) jobs excluded from samples, duration spellings (`2m`, `90s`, `1h30m`, bare seconds), usage errors exit 2
- [x] [P42-TS02] `tests/test_extract_failures.py` (11): real pytest log (3 FAILED + 1 ERROR incl. a parametrized ID and a class method) → node IDs without reasons; jest `●` blocks deduplicated; cargo `---- X stdout ----` once each; go leaf subtests with packages; ANSI and GitHub timestamps stripped; stdin; explicit `--format`; no failures → exit 1 with an empty list; usage errors exit 2
- [x] [P42-T01] `scripts/ci_profile.py` — stdlib, no network; table or `--json`; slowest first, unmeasured on top
- [x] [P42-T02] `scripts/extract_failures.py` — pytest/jest/cargo/go, auto-detect by match count
- [x] [P42-T03] `git mv` `ci-audit` → `ci-fix`; new SKILL.md: Iron Law (measure before you run; never verify wider than the failure requires), three modes, triage table, four-rung ladder, three-attempt bound, definition of done, Red Flags; `allowed-tools` Bash, Read, Grep, Glob, Edit, Write, AskUserQuestion, Task; description 460 chars, no `refactor` vocabulary (factor-* collision)
- [x] [P42-T04] `references/duration-profile.md`, `targeted-repro.md`, `fix-loop.md`, `optimize.md` (sub-agent brief + 10-lever checklist with derived savings)
- [x] [P42-T05] Neighbors: `pr-merge-flow` (description + 6 body mentions) and `session-recap` (prompt line) → `ci-fix`; `repo-hygiene` 0.8.1 → 0.9.0 (description + `fix` keyword), `session` 0.11.1 → 0.11.2; `just gen` + `gen-check` clean
- [x] [P42-T06] Docs: `docs/skills/ci-fix.md` rendered, `docs/skills/ci-audit.md` left as a redirect stub, README row replaced
- [x] [P42-TS03] `just all` green (64); `skill-quality` on `ci-fix`, `pr-merge-flow`, `session-recap` at the worktree path — static verify pass on claude-code and codex for all three; the `skill-reviewer` pass returned 7 contradictions and 12 unrunnable commands, all applied (rung 2 = push and watch the target job, done = rung 3, available-rung wording instead of skips, attempt = edit-then-red, successful-run sampling, `$SCRATCH` defined, `<skill-dir>` script paths, REST rerun endpoints, zsh-safe globs, worktree-safe hooks path, block-form `concurrency`, Jest space-joined names, reproduce-before-edit, `--update-versions` pinned to fix mode, `Write` dropped from `allowed-tools`, Red Flags trimmed to 6); trigger re-scan: no installed description claims any of the seven new phrases; docs and README placeholder gate clean
- [x] [P42-TS04] Deep verify (`--deep`) pass on claude-code and codex, no findings. Headless E2E (`claude -p --plugin-dir <worktree>/plugins/repo-hygiene`, prompt `/ci-fix --audit --slow-threshold 10s`): the unpushed branch had no runs, the fallback to repo-wide successful runs fired and was stated; 10 runs sampled; `pytest` (12s), `plugin-validate` (12s), and GitHub's dynamic `copilot-pull-request-reviewer` (2m02s) classed slow; the `--optimize` pointer printed; actionlint, pins, lefthook, and parity all reported; worktree unchanged (`git status` identical before and after). Finding for a follow-up: jobs from GitHub-managed dynamic workflows (run `path` under `dynamic/`) are profiled like repo jobs and should be annotated as outside the repo's control. The `--optimize` E2E was not run (the sub-agent path is exercised only on request; deferred to first real use)
- [x] [P42-T10] Done 2026-09-08: action pins updated by PR #59 (merged `98a586c`): `actions/checkout@v7`, `astral-sh/setup-uv@v10.0.1` (no `v10` floating tag exists — T09 (f)), `actions/setup-node@v7`. First real `ci-fix` use, on its own repo: the pin fix commit carried `[skip ci]` on a body line and started no pull_request run, the dispatched CI run went green, then the empty `ci: full run` commit went green on every workflow. Released as v0.23.0 (PR #58, tag on merge commit `03d8bc9`)
- [x] [P42-T07] Done 2026-09-08 after PR #49 merged as `16ffdb7` via pr-merge-flow (3 review waves + a deep review: 18 threads, 17 fixed, 1 deferred to T09): `git pull --ff-only` in the main checkout; `ci-audit` placements uninstalled and `ci-fix` dev-placed on claude-code and codex, both resolve and the ledger agrees; `feat/ci-fix` worktree removed and branch deleted
- [x] [P42-T09] Done 2026-09-09 in P45 PR-1b (`feat/ci-fix-isolation-heuristics`): (a) fallback split with a test, (b) vitest and cargo-nextest detectors with real-shape fixtures, (c) `runs_per_workflow` plus the top-up recipe, (d) path keying with `ambiguous_joins`, (e) fetch before the default-branch file check, (f) the tag-existence rule in the flag text and the pin audit. Original text — deferred from the PR #49 deep review (cycle-4 check-in, 2026-09-08, owner chose continue-until-clean; 12 of 15 findings fixed in the branch): (a) `extract_failures.py` — an unmatched `[` inside a pytest param ID keeps the parser at depth > 0, so the summary form retains the ` - reason` suffix; fall back to the first `] - ` split (first, not last: a reason such as `assert x[0] - y == 1` contains the delimiter); (b) log shapes for vitest (`× suite > name`, `FAIL file > suite > name`) and cargo-nextest (`FAIL [ 0.012s] crate tests::name`) are not recognized though targeted-repro.md names their commands — add the patterns with fixtures, until then the table says IDs are read by hand; (c) the 10-run branch-wide sample starves infrequent workflows into `unmeasured` — sample per workflow and apply the ≥3 rule per workflow. (d) from PR #55 wave 4: two workflow files sharing the same `name:` and a same-named job collapse into one profile row because the key is (`workflow_name`, job); key by workflow path through the `--runs` listing and mark an ambiguous join `unmeasured`. (e) from PR #55 wave 5: the default-branch file check reads `origin/<default>`, which may be stale; `git fetch -q origin <default>` before it, or query `contents/.github/workflows/<file>?ref=<default>` via the API. (f) from PR #59 (2026-09-08): `--update-versions` moved `astral-sh/setup-uv@v5` to `@v10`, which does not resolve — upstream publishes no floating major for that release; the rule becomes: move a tag pin to the floating major only when the upstream publishes one, else to the exact release tag, verified with `gh api repos/<owner>/<repo>/git/refs/tags/<tag>` before writing. Payload files for the 15 deep-review findings are in this session's scratchpad and were never posted (the harness blocked the subagent's comment POSTs)
- [x] [P42-T08] Done 2026-09-08: smorin-harness PR #64 merged as `0c054b1` — `repo-please-setup` description and see-also, its docs page, and the `_routing.md` naming example now say `ci-fix`; repo-secrets 0.7.3, skill-fleet 0.17.2; both mains fast-forwarded; `skill-system-doctor` deployment verification clean (placements resolve on both tools, parity, scrub, docs, static load of `ci-fix` pass). Two staleness advisories left for their own repos: the smorin-harness `docs/doctor-baseline.md` entry about `ci-audit --fix` commit language is superseded, and the unmerged `release-publishing-setup` worktree still names `ci-audit`
- [ ] Regression Test Status

### Deliverable
```bash
$ python3 plugins/repo-hygiene/skills/ci-fix/scripts/ci_profile.py --threshold 10s tests/fixtures/ci_fix/jobs_fast_run.json
CI duration profile — 1 run(s) sampled, threshold 10s (slow = median above it)

class      job                                median      max   queue   n  slowest step
slow       plugin-validate                       13s      13s      3s   1  Run actions/setup-node@v4 (4s)
slow       pytest                                12s      12s      2s   1  Run uv run pytest (5s)
fast       static-checks                          7s       7s      2s   1  Set up job (1s)
fast       gen-check                              6s       6s      2s   1  Run astral-sh/setup-uv@v5 (2s)

2 job(s) at or above threshold or unmeasured: plugin-validate, pytest
$ python3 plugins/repo-hygiene/skills/ci-fix/scripts/extract_failures.py tests/fixtures/ci_fix/log_pytest.txt
tests/test_sample.py::test_rollup_total
tests/test_sample.py::TestAuth::test_login
tests/test_sample.py::test_param[2]
tests/test_sample.py::test_error_in_setup
```

### Automated Verification
- `just all` — gen-check clean, 64 tests pass (40 + 24 new)
- No `ci-audit` reference remains in `plugins/`, `README.md`, or `docs/` except the redirect stub

### Manual Verification
- Fresh session: `/ci-fix --audit --slow-threshold 10s` in this repo prints the profile with two slow jobs and the `--optimize` pointer, and changes nothing (`git status` clean)

---

## [x] Project P43: clear-decision-communication — decision requests from an agent to a human during a run (shipped in v0.22.0)
**Goal**: New single-skill plugin. When an agent mid-run needs a human decision, it composes and delivers the shortest self-contained ask the reader can answer in a word: a gate that refuses to ask for facts or for anything already authorized, seven diagnostic axes sized into three tiers (T1 Confirm, T2 Compact brief, T3 Full brief) where the highest single axis sets the tier and only elevated axes expand, a representation chosen from the change type (same-input table, worked example, event sequence, coded ASCII system diagram), a six-question brief rendered decision-first with inspectable evidence, numbered questions and lettered options (`Q1.A`) with the recommended option always A and a runner-up condition, a silence default that is always the most reversible option, canonical plain text with a derived dialog rendering behind the two-turn gate, reply handling for conditions, skips, redirects, and ask-backs, and a decision record keyed by the question ID. Basis: the owner's decision-communication framework (2026-09-07), synthesized with the clarity rules of `clear-technical-communication` and the text forms of `show-me`, plus accepted additions from `grilling`, `wayfinder`, `system-atlas`, and NN/g guidance (design record: `docs/superpowers/specs/2026-09-07-clear-decision-communication-design.md`). Self-contained by instruction: names no other skill, produces ASCII text only, never HTML.

**Decisions (2026-09-07)**: scope is decision asks only, no report branch; three tiers; Q numbers continue across the run and key the record; verdict 4 with a description-only re-carve of `clear-technical-communication` (0.2.1 → 0.2.2); home is this harness as its own plugin; tools grant is permissive for information gathering (`Bash`, `Agent`, `WebFetch`, `WebSearch`) and text-only for output.

**Out of Scope**
- Upgrading `question-walkthrough` to delegate per-question framing to this skill (P44)
- Aligning the owner's CLAUDE.md question-dialog guard to the two-turn gate, and an always-on digest of this skill (smorin-bootstrap; P44)
- Any HTML, page, or rendered-diagram output; a downstream skill may render this skill's text
- The report branch (work already authorized); the gate exits and the run reports in ordinary form

### Tests & Tasks
- [x] [P43-T01] Research pass: inventory of every installed communication prompt (first- and third-party), candidate aspects with for/against and recommendation, `system-atlas` visualization addendum; provenance from `~/.agents/.skill-lock.json` and upstream licenses (all MIT)
- [x] [P43-T02] SKILL.md (description 864 chars; gate, tier table, change-type table, six questions, canonical brief, IDs and reply grammar, confidence statuses, pre-send check, Red Flags; no See also by instruction)
- [x] [P43-T03] references: axes-and-tiers, representation (ASCII forms catalog), clarity (CTC digest), delivery (two-turn gate, dialog mapping, batching, silence default, replies), decision-record, worked-examples (eight fictional situations), framework (verbatim source + attribution table)
- [x] [P43-T04] plugin.meta.toml 0.1.0; `just gen` + `gen-check` clean; marketplace lists 14 plugins
- [x] [P43-T05] Neighbor re-carve: `clear-technical-communication` description drops "make a decision request actionable", gains a Not-for clause naming this skill, See also line, docs trigger line; plugin 0.2.1 → 0.2.2
- [x] [P43-T06] Docs: `docs/skills/clear-decision-communication.md` (files table, provenance, deliberate deviations), README section and row, counts fourteen plugins / thirty-one skills
- [x] [P43-T07] Dev placement on both tools from the worktree (symlinks resolve, ledger rows match); re-pointed to the main checkout after the fast-forward on 2026-09-08
- [x] [P43-T08] `references/standards.md`: ISO 24495-1's four outcomes mapped to the brief and the selected ASD-STE100 mechanics, sources, limits, and rubric, adapted from the owner's standards reference; SKILL.md step 5 and the pre-send check name both standards; plugin 0.1.0 -> 0.1.1 (2026-09-08)
- [x] [P43-T09] `references/representation.md`: IDs F1 to F15 on the existing forms; six new forms F16 span chart, F17 layer stack, F18 containment boxes, F19 decision tree, F20 threshold on a scale, F21 general tree, each with a fictional example; change-type table in SKILL.md and the reference point at forms by ID; plugin 0.1.1 -> 0.1.2 (2026-09-08)
- [x] [P43-TS01] Eight fictional scenarios written before the skill (scenario text mirrors `references/worked-examples.md`), each checked for tier tag, Q and option IDs, recommendation, evidence line, consequence-named options, ASCII only, no HTML, no Mermaid; scenario 1 must produce no ask. Six run headlessly on the final text, all checks pass: 1 no-ask (61 words), 2 T1 (97), 3 T2 (409), 4 T3 race with event table (696), 5 T3 architecture with fenced coded diagram and record line (725), 8 T2 identifiers (447, over the 375 cap because every identifier is defined inline). Scenarios 6 and 7 pass in a later run (TS04). Lessons: a scenario prompt must say "load the skill with the Skill tool first; no other tools", since "do not call any tools" stops the Skill tool too and the session improvises from the description; the first-draft outputs over-tiered and ran 2-3x the intended length, which produced the level-test sharpening, the domain and reversibility floors, the per-tier length signals with 1.5x caps, and the per-part sizes
- [x] [P43-TS02] `skill-quality` against the worktree path: layers 2-4 green on both artifacts (static verify pass on claude-code and codex); layer 1 deep review by the skill-reviewer agent returned 1 critical (worked example 6 recommended B; reordered so A is always the recommendation), 4 majors and 17 minors, all fixed in the same branch; the owner-instructed deviations are recorded on the docs page as accepted
- [x] [P43-TS03] `just all` green in the worktree (gen-check clean, 40 tests passed)
- [x] [P43-TS04] Headless E2E on Claude Code via the dev placement plus `--add-dir <worktree>`: all eight scenarios pass on the final text (6: T3 with record line, 653 words; 7: T3 algorithm with worked-example table, 762 words, 12 over its cap). Deep load verification passes on both tools in live sessions. A Codex `exec` run of scenario 3 was attempted at close-out and blocked by Codex connectivity (five reconnect attempts, model-refresh timeout), so the Codex plain-text form is verified only by the deep load, not by a generated brief
- [x] Regression Test Status — P43: 40 tests passed; 31 skills static-verified at the v0.22.0 release preflight (2026-09-08)

### Deliverable
```
$ ls plugins/clear-decision-communication/skills/clear-decision-communication
SKILL.md  references/
```
An agent about to ask for a merge sends: `Q1. Merge PR #142, the keyboard-focus fix for the search dialog? [T1] ... Q1.A Merge (Recommended) -- ... Q1.B Hold -- ...`

### Automated Verification
- `just all` — gen-check clean, tests pass
- `e2e/check.sh` passes on every scenario output that was run
- `LC_ALL=C grep -P '[^\x00-\x7F]'` finds nothing in SKILL.md or the references except the verbatim framework

### Manual Verification
- In a fresh session, trigger a mid-run decision and confirm the ask arrives decision-first with IDs, a recommendation, and consequence-named options, and that the dialog opens in the turn after the brief

---

### P43 review update: clear-decision-communication 0.2.0 (2026-09-08)

The owner approved CDC-01 through CDC-12 after reviewing version 0.1.2.
The original shipped tasks and evidence above remain historical; the following
tasks track this update. The addendum in
`docs/superpowers/specs/2026-09-07-clear-decision-communication-design.md`
records each correction and its rationale.

- [x] [P43-T10] Correct authorization, skip, stable reply IDs, unavailable facts,
  host adaptation, final sizing, length targets, Unicode literals, neutrality,
  and workflow order; correct race and retry examples (CDC-01 through CDC-11).
- [x] [P43-T11] Refresh the skill page, README row, design addendum, release notes,
  and plugin version 0.1.2 -> 0.2.0; preserve the historical source framework.
- [x] [P43-T12] Add and exercise isolated behavioral scenarios on Claude Code
  and Codex, keeping process status separate from semantic grading (CDC-12).
  Evidence: all 13 scenarios have a response passing their written criteria on
  each tool; three timeout attempts remain inconclusive. Original-source
  controls expose three failures. Source versions and observed model-output
  limitations are recorded in the validation document below.
- [x] [P43-TS05] Run the update's tests, generated-manifest check, static and deep
  loading checks, and independent content review against the worktree.
  Evidence: 61 tests passed after PR review; manifests are current; both tools
  loaded the reply-handler revision;
  the independent review found no remaining material issues. The existing
  generated-metadata warning is documented in
  `docs/validation/clear-decision-communication-0.2.0.md`.
- [x] [P43-T13] Address PR #56 findings: stop signaling reaped process groups,
  reject Windows-specific fixture paths, qualify prepare-mode artifacts, and
  make the Findable gates and tier rules consistent for neutral choices.
  Eight added regression cases failed before their fixes; 61 tests now pass.
  The targeted neutral-choice scenario passes on Codex; source snapshots and
  the original Claude results remain recorded in the validation document.

---

## [?] Project P44: question-walkthrough delegates per-question framing to clear-decision-communication
**Idea**: Keep `question-walkthrough` as the walk (intake, pile confirmation, sequencing, re-planning, recording) and hand the context and communication of each individual question to `clear-decision-communication`: one ID space (the pile's numbers become the skill's Q numbers), the two-turn gate stated in one place, and the walk's pre-read rendered as the skill's brief. Same round: align the owner's CLAUDE.md question-dialog guard (smorin-bootstrap) to the two-turn gate, and add an always-on digest of the new skill beside the existing clear-technical-communication digest.

---

## [~] Project P45: ci-fix local-first verification — sweep, targeted CI, shift left, isolation heuristic, Linux runner (v0.23.0 → next)
**Goal**: Make `ci-fix` resolve CI faster by doing more before any push and less in CI per push. Four additions to the verification order (today: failing test locally → failing step locally → push watching one job → full run): a **local sweep** that runs every other fast job's commands locally after the failing step passes; a **targeted CI run** that pushes with `[skip ci]` and starts only the failing workflow through `workflow_dispatch`, with one full run at the end; a **shift-left offer** that, after every job is green, asks to add the failed check as a pre-commit hook; and a **Linux runner step** that runs the failing job locally via `act`, Docker, Podman, or Lima, chosen from a per-machine config written by a detection script. Origin: the P42 architecture critique (2026-09-07) and the owner's ranking on 2026-09-08.

**Decision Q1 (2026-09-08): A** — two PRs. PR-1 (repo-hygiene 0.10.0): sweep, targeted CI run, shift left. PR-2 (repo-hygiene 0.11.0): Linux runner step with runner detection. Chosen because the first three need no new machine infrastructure; B (one PR) would have gated them on `act`/Lima verification.

**Decision Q1b (2026-09-08): A** — the mirror-gap work ships as its own PR-1b (repo-hygiene 0.11.0) before PR-2 (now 0.12.0): (A) a remote filter input so a dispatched run carries only the failing tests, (B) a local duration ledger so local decisions use local measurements, (C) the local full-step run becomes an unconditional gate, mirroring the remote full run. Chosen over folding into PR-2 because all three edit the same ladder table, which PR-2 would otherwise rewrite twice.

**Decision Q2 (2026-09-08): A** — the Windows phase runs through the owner's VMware Fusion self-hosted runner (`fusion-runner-setup` / `fusion-runner-run`), which PR-2's runner detection treats as a `runs-on` target rather than "not reproducible locally". Condition from the owner: the runner is still being installed, so PR-3 is not scoped until it is online.

**Isolation heuristic (owner, 2026-09-08; floors settled by Decision Q3, 2026-09-09).** Isolate only where the measurement says it pays, because isolating has a cost of its own and that cost differs by level. Locally an isolated run is one command with 5–20 s of overhead, so the break-even is about twice that: a failed step expected over `--isolate-local` (30s) runs its failing IDs first (rung 0), a shorter one runs whole. In CI an isolated run still pays checkout and setup (1–3 min) and needs a marked commit plus a second commit and cycle, so with one expected CI round it is a loss; it pays only when a second round is likely, i.e. when **CI is the lab** (not reproducible locally, the long local step declined, or CI red again after a local green) and the job is expected over `--isolate-remote` (5m). Every other case is a plain push that is both rung 2 and rung 3. The whole local step (rung 1) is worth one avoided CI cycle, never correctness (rung 3 guarantees that), so it always runs when expected within a 10-minute cap and is asked about once above it; a "no" makes CI the lab. Whole-workflow dispatch without a filter is dropped from the fix path (runner minutes, not time; `--optimize` lever 11). The full run in CI (rung 3) is unconditional.

**Decision Q3 (2026-09-09): A** — the seven-row proposal above (local floor 30s, rung-1 cap 10m with one question, remote floor 5m gated on CI-is-the-lab, no unfiltered dispatch, filter offer under the remote rule, rung 3 unconditional, `--slow-threshold` unchanged for the profile, sweep, and optimize pointer). Alternatives declined: B (isolate in CI whenever the job is over 5m, verified locally or not: a 2–4 min loss per fix for a runner-minute saving), C (the draft's single 2-minute threshold at both levels).

**Design defaults** (override by saying so): `[skip ci]` fix commits and an empty `ci: full run` commit are acceptable on feature branches, never force-pushed, never on main; the runner config is machine-level at `~/.config/ci-fix/runners.toml`, repo-level override out of scope; the hook offer always asks; PyYAML runs via `uv run --with pyyaml`; the local duration ledger is machine-level at `${XDG_CACHE_HOME:-~/.cache}/ci-fix/<owner>--<repo>.json`, never committed.

**Out of Scope**
- Applying speed-analysis items automatically; a repo-level runner config; macOS or Windows runner emulation.
- PR #49 (P42) itself. This branch is stacked on `feat/ci-fix` and merges into main after it.

### Tests & Tasks
PR-1 — sweep, targeted CI run, shift left
- [x] [P45-TS01] (11 tests) `tests/test_workflow_inventory.py`: from workflow YAML fixtures, list jobs with `runs-on`, matrix, `container`, `services`, each step's `run:`, and the workflow triggers including `workflow_dispatch` inputs
- [x] [P45-TS02] (3 tests) `tests/test_ci_profile.py`: `--runs <listing.json>` marks jobs from runs whose `path` starts with `dynamic/` as `external` and sorts them last (the Copilot-reviewer finding from P42-TS04)
- [x] [P45-TS03] Done 2026-09-08 on scratch PR #54 (closed, branch deleted). Judged from the remote, not the session's report: fix commit `7585fc8` carried `[skip ci]` on a body line and started **no** pull_request run — its only run was the dispatched CI run (`event: workflow_dispatch`), green; the empty `ci: full run` commit `f507b45` ran both workflows green. The session profiled 10 runs with the repo-wide fallback stated, listed the Copilot reviewer as external and last, reproduced the red at rung 0 (`uv run pytest -x tests/test_scratch_rollup.py::test_rollup_total`), fixed the assertion rather than deleting the file, ran rung 1 (82 passed), swept gen-check, plugin-validate, and static-checks with two skips and their reasons, used 0 of 3 attempts, declined the hook offer on the standing instruction while showing the rendered `pre-commit` lefthook block, and printed no `--optimize` pointer because the only slow job is external. Defect found and fixed: `gh api …/jobs/<id>/logs` refuses a body with ANSI codes unless `--allow-escape-sequences` is passed; every log fetch in the skill now passes it. Deep verify: pass on claude-code and codex, no findings. Original plan text — fix mode on a deliberately broken test in a scratch branch — reproduce red locally, fix, local step green, sweep runs the other jobs' commands, `[skip ci]` push, dispatch of CI only, target job watched, empty trigger commit, full run green, hook offer shown and declined; proves `[skip ci]` + `workflow_dispatch` semantics
- [x] [P45-T01] `scripts/workflow_inventory.py` (jobs, steps, runs-on, container, services, triggers, dispatch inputs; PyYAML via `uv run --with pyyaml`)
- [x] [P45-T02] Local sweep in SKILL.md step 6 + `references/targeted-repro.md`: after the failing step is green, run every other job's step commands that map locally and are `fast`; slow ones only when the user accepts the stated time; bound = sum of their medians; always before the first push
- [x] [P45-T03] Targeted CI run in SKILL.md step 6 + `references/fix-loop.md`: when the failing workflow has `workflow_dispatch`: commit with `[skip ci]`, push, `POST repos/{owner}/{repo}/actions/workflows/<file>/dispatches` with `ref=<branch>` (+ inputs when declared), find the run by `event=workflow_dispatch` + `head_sha` + `created_at` after dispatch (bounded poll), watch the target job; full run = `git commit --allow-empty -m "ci: full run"` + push. Without the trigger: push and watch as today
- [x] [P45-T04] Shift left: SKILL.md step 6b + `references/shift-left.md`: after every job is green, for a code/test/lint failure whose check has no hook (step-3 parity), AskUserQuestion to add it — lefthook or pre-commit rendered from the failing step's command on staged files; `chore(hooks):` commit; only on yes. Speed-analysis lever 11: a slow workflow without `workflow_dispatch` gets a sketch adding it plus an optional filter input
- [x] [P45-T05] `ci_profile.py --runs`; the fetch recipe saves the runs listing
- [x] [P45-T06] Add `workflow_dispatch:` to this repo's `.github/workflows/ci.yml` (needed for TS03; lever 11 applied here). Verified 2026-09-08: `POST …/workflows/ci.yml/dispatches` with `ref=feat/ci-fix-local-first` returned 204 while main lacked the trigger, and run 34268822156 (`event: workflow_dispatch`, same head SHA) was created one second later and finished green — GitHub evaluates the branch's copy of the workflow, so the E2E is not circular. `[skip ci]` semantics verified from GitHub docs: skips push and pull_request only; dispatched runs unaffected
- [x] [P45-T07] Docs page, README row, repo-hygiene 0.10.0, `just gen` done; `skill-quality`: static verify pass on claude-code and codex, placeholder/personal-path/private-tooling gates clean, `allowed-tools` gains `Write` (6b may create `lefthook.yml`); `skill-reviewer` round 2 found 5 critical seams and 9 major gaps, all applied — the skip marker is decided from the inventory before the commit (a `[skip ci]` push with no dispatch stranded nothing to watch), the marker sits on a body line (release-please changelogs), 2d applies only when more than one repo-owned workflow would start, the hook commit from 6b carries rung 3 (done stays the last pushed commit), the sweep runs before every push including for the workflow and not-reproducible classes, neighbor reds have an attempt-counting rule, a toolchain pre-check and output capture precede each swept job, `{push_files}` on pre-push and no file lists to test runners, `pre-commit install --hook-type`, lever 11 in block YAML, zero-successful-runs and never-green-job rules; inventory gained multi-line `setup`, merged `env`, `defaults_run`, `if`, `continue-on-error`, `shell`, and named-matrix display names (3 more tests, 81 total). closeout answered (deep verify, E2E, release after merge: all yes); PR #55 opened, retargeted to main when #49 merged, first review wave (7 threads) fixed and resolved
PR-1b — isolation heuristic, remote filter input, local duration ledger, unconditional local gate (Decision Q1b)
- [x] [P45-TS06] `tests/test_ladder_plan.py` (25 tests): the truth table — for each combination of failed-step expected time against the local floor, IDs extracted, CI-is-the-lab, target-job expected time against the remote floor, dispatchable, and filter input declared, the plan names the entry rung (0 or 1), the rung-1 gate (`run` / `ask` at the 10m cap / `unavailable`), the remote mode (`push`, `dispatch-filtered`, `offer-filter`), the marker, and a reason; unmeasured counts as slow; a local-ledger median overrides the CI step median; a 90-second step is isolated, a 3-minute job is not; duration syntax shared with `ci_profile.py`
- [x] [P45-TS07] (9 tests) `tests/test_local_ledger.py`: `record` keeps the last 10 successful samples per (workflow, job, step) under `$XDG_CACHE_HOME`; `median` reports them; failed samples are not recorded; a missing ledger yields no median so the CI proxy applies; the file never lives inside the repo
- [x] [P45-TS08] Done 2026-09-10 on scratch PR #60 (closed, branch deleted), judged from the remote by a script, not the sessions' reports; the skill loaded from the worktree via `--plugin-dir`. Run 1 (locally reproducible failure, default floors): plan said step 9s (CI proxy) under the 30s floor → rung 1 only, no rung 0; rung 1 reproduced red then green in 25s and was recorded in the ledger; verified locally → plain push; fix commit `a474943` carried no marker and had exactly its `pull_request` runs, all green — rung 2 and rung 3 were one run. Run 2 (`assert sys.platform != "linux"`, `--isolate-remote 5s`): plan 1 said rung 1 (ledger 25s); the unchanged reproduction ran green, so the job was reclassified and CI became the lab; plan 2 (ledger 37s, over the floor) ran rung 0 then rung 1; remote `offer-filter` accepted → `ci.yml` gained `workflow_dispatch.inputs.filter` exactly as `filter-input.md` renders it; fix commit `baf856c` with `[skip ci]` on a body line started no `pull_request` run and carried one dispatched run that collected 1 item, green; the empty `ci: full run` commit `c299fce` ran both workflows green and its pytest step collected 119, equal to the red run's 119 — the empty input did not narrow the suite. The remote floor is decisive: with the default 5m the same job (16s) would have been a plain push. Deep (session-backed) load verification not selected at closeout; static load verification passes on both tools
- [x] [P45-T12] `scripts/ladder_plan.py` — the heuristic as code: profile JSON, ledger, `--isolate-local` (30s), `--isolate-remote` (5m), the 10m cap, failed job and step, `--ci-is-lab`, and flags → entry rung, rung-1 gate, remote mode, marker, reason (`--json`)
- [x] [P45-T13] `scripts/local_ledger.py` — `record` / `median`; `targeted-repro.md` times every rung 0, 1, and 1s command and records the successes; on a machine's first fix the CI step median is the stated proxy
- [x] [P45-T14] SKILL.md: Iron Law reworded to the narrowest run the measurement says is worth it, with the two floors; `--isolate-local` / `--isolate-remote` flags; rung 0 only over the local floor or unmeasured; rung 1 always within the 10m cap, one question above it; rung 2 keyed on CI-is-the-lab and the remote floor; three Red Flags rows (isolating a short step, skipping rung 1 under the cap, dispatching after a local green); `fix-loop.md` 2d section rewritten around the four facts with the cost arithmetic; `targeted-repro.md` timing capture, the cap question, and the background-run recipe
- [x] [P45-T15] Filter-input offer (mirror gap A): when the target job is slow and its workflow declares `workflow_dispatch` without a filter input, one AskUserQuestion to add one, rendered from `optimize.md` lever 11 (the single rendering: env-var threading, `eval set --` on `failures_quoted`, an empty input runs the whole suite); on yes the workflow edit rides the fix commit; on no, the dispatch runs the whole job and the report records the declined offer
- [x] [P45-T16] P42-T09 (a)–(f) in this branch (see P42), with vitest and cargo-nextest log fixtures for (b)
- [~] [P45-T17] Docs page, README row, RELEASE-NOTES Unreleased, repo-hygiene 0.11.0, `just gen`, static verify at the worktree path (pass, both tools), closeout (deep verify skipped by owner choice), PR via pr-merge-flow
PR-2 — Linux runner step (in progress 2026-09-10)

**Design decision (2026-09-10): a Linux runner is an execution environment for rungs 0 and 1, not a new rung.** The ladder's rungs are defined by *what* runs (the failing IDs, the whole step, the neighbouring jobs, CI); a runner only changes *where* it runs. So nothing is inserted between rung 1s and rung 2. Instead one definition widens: a step is locally runnable when it runs on this host **or** its job is `runs-on: ubuntu-*` and `runners.toml` names an available Linux runner. Every downstream rule from PR-1b holds unchanged — rung 0 above the local floor, rung 1 always within the cap, `CI is the lab` only when there is no local path at all. The alternative (a new rung `1L` between 1s and 2) was rejected because it would force the two floors and the cap to be re-derived for a third position. The one number that does change is the local estimate: a container run pays image pull and start-up, so on the first run of a step in a container the CI proxy is doubled (`--local-env container` in `ladder_plan.py`); once the ledger has a real sample the multiplier is moot.
- [x] [P45-TS04] (25 tests) `tests/test_detect_runners.py`: shim binaries on an isolated PATH (set, never prepended, so a missing shim cannot fall through to a real binary) cover docker/podman/limactl/act/devcontainer; the rendered `runners.toml` is parsed back with `tomllib` and asserted on host os/arch, per-runner readiness, the ranking, the recommendation, and the arch note; `--refresh` re-detects while a fresh file is reused; a bare machine renders an empty preference and an install recommendation; a hanging probe is bounded, not a hang; a pin survives `--refresh`; and one test asserts detection starts nothing. Two test bugs the suite caught on itself: a `sleep` shim needs an absolute path because PATH holds only shims, and a second render needs its own path because a fresh file is reused by design
- [~] [P45-TS05] Docker path done 2026-09-10 against this repo, no machine mutation: rung 0 (one test) and rung 1 (the whole pytest step) both ran in `ghcr.io/astral-sh/uv:python3.12-bookworm`; 30s for the first run including the image pull, 38s warm for the full step against a 16s CI job median, and ~6x native under `--platform linux/amd64`. Three findings folded into the reference: the `-slim` image fails this repo's step with `Git executable not found` so the map now names non-slim images; containers run as root, so a permission test skips and a green with a skip is not CI's green; and the doubled guess (18s) sat under the 30s floor while the measured 38s crosses it, so the ledger genuinely changes the next plan. Lima path done 2026-09-10 on the owner's instruction to use a **new** instance and leave existing ones alone: a scratch `ci-fix-e2e` VM was created from `template://ubuntu` (367s to download and boot), the repo went in as a 700K `git archive` tarball, uv was installed in the guest, and the whole pytest step ran green inside Ubuntu 26.04 aarch64 in 27s — faster than the same step in a container (38s), because the VM runs a native-arch kernel. The VM was stopped and deleted; all four of the owner's VMs were verified intact and in their original states before and after. The 367s creation drove a new rule: a VM that does not yet exist is bounded at 10 minutes, not the 5-minute floor, and the report says the wait was creation rather than the step. act remains shim-tested only — the owner chose Lima-only, so `brew install act` was never run
- [x] [P45-T08] `scripts/detect_runners.py` → `~/.config/ci-fix/runners.toml`. Owner's rules (2026-09-10, two rounds): survey what is here and recommend using it, because that is easy, practical and recordable; recommend an install only when nothing is present, and then the easiest thing rather than the best. Then: rank by what is **installed**, not by what is running, since starting a stopped runner is one command while installing is a download; break ties on whether a runner already holds an image or VM on disk, because the other one downloads first; and order the rest podman → lima → docker, podman being the easiest and lima the right answer when a job needs a full VM. The sharp edge is deliberate and tested: a stopped lima holding a VM outranks a running but empty podman. act sits above the runtimes but is a driver, ready only when a runtime is. On the owner's own machine the rules pick lima, which is what they predicted. Read-only: bounded probes, no start, no pull, no install. Carries `recommend_start` (installed but stopped), `recommend_install` (nothing present: podman, with the Linux-host variant saying no VM is needed), `pinned` (the owner's own choice, honoured over the ranking and preserved across `--refresh`), `pinned_unavailable`, and `host.arch_note`. `limactl list --json` is JSONL, one object per line, not an array. TOML is written by hand so the script runs on any python3
- [x] [P45-T09] `references/local-runners.md` (survey, per-failure runner choice, the three recipes, the toolchain-to-image map, bounds, and the no-local-path case) plus SKILL.md: step 1 runs the survey, the triage row becomes *Not reproducible on this host* and defers to it, `CI is the lab` now means no local path exists at all, rungs 0 and 1 name their environment, and `ladder_plan.py --local-env container` doubles an untested step's CI proxy. macOS and Windows jobs stay CI-only unless the host matches
- [x] [P45-T10] Generalised past act: whenever the survey has no ready runner it offers the single `recommend_start` or `recommend_install` command once per machine via AskUserQuestion, quoting its reason and cost; a decline is recorded and the job becomes CI-only. Starting a VM, pulling an image and installing a tool are all mutations and none happens unasked
- [x] [P45-T11] Linux phase docs, metadata, generated manifests, quality and delivery shipped in v0.25.0 with repo-hygiene 0.12.0. P46 subsequently updated the validation rules in repo-hygiene 0.13.0; this stale checkbox does not represent unfinished Linux implementation.

PR-3 — Fusion Windows diagnostics
- [x] [P45-T18] Add read-only Fusion Windows survey with explicit unregistered/offline/busy/power/architecture states.
- [x] [P45-T19] Add trusted pushed-revision dispatch and collection bound to invocation, workflow attempt, commit, runner and nonempty selected tests; preserve failed-job logs.
- [x] [P45-T20] Define protected one-job registration, partial receipts, guarded retirement and the concrete diagnostic workflow/report examples.
- [x] [P45-T21] Verify helper fixtures, PowerShell selection/mode/retirement controls, and fresh Claude/Codex plugin loading. Live Windows evidence remains a separate gate.
- [x] [P45-T22] Native Windows failure → unchanged assertion with source repair → success and no-selection cleanup passed on 2026-09-12. Fresh-agent run → reset → run acceptance passed on 2026-09-13 UTC: four assertions before and after, verified marker absence, distinct standard-account runners, exact source binding, unchanged baseline and final shutdown. PR #68 merged at `f13af62` on 2026-09-15 and shipped in v0.27.0; see [validation](docs/validation/windows-integration.md).
- [x] [P45-T23] Owner selected fresh official checksum-verified programs per elevated registration. Implemented new invocation directories under an administrator-controlled parent, read/traverse-only parent access for the CI account, runtime guards and retirement reparse refusal. Three native one-job diagnostics and the standard-account parent-write rejection passed. The [PR #68 review](https://github.com/smorinlabs/smorinlabs-harness/pull/68#discussion_r3995475242) was reconciled and resolved before merge.
- [x] [P45-T24] Owner approved the additive pre-push local Windows path on 2026-09-14. Implementation adds inventory-gated Fusion delegation, current-file snapshots, standard-account execution, compatible phase timing and exact result collection. Host controls and native unpushed failure/repair passed. The same three assertions passed before/after reset without SSH repair on 2026-09-15. PR #68 review and merge, v0.27.0 publication, and the existing Claude Code/Codex development installations completed on 2026-09-15. The installed sources and both loaders were verified.
- [ ] Regression Test Status

### Automated Verification
- `just all` green after each PR; new tests listed above pass with real fixtures
- No `{{`, `TBD`, `<TODO`, personal paths, or private-tooling references in shipped files

### Manual Verification
- Fresh session on a repo with a slow dispatchable workflow: one fix iteration runs only that workflow in CI, and the full run happens once at the end


---

## [x] Project P46: Evidence-based PR repairs and targeted CI validation (repo-hygiene 0.13.0)

**Goal**: Make `pr-merge-flow` use `ci-fix`'s shared validation discipline for
bot findings, then preserve current-code CI and review evidence through merge
preflight. The owner approved the eight-step fix plan after a read-only audit,
local revalidation, adversarial review and an inline consequence/risk walkthrough.

**Scope decision**: This update supersedes P45's mandatory fast-job sweep,
unconditional local full-step gate, skip-marker/empty-commit strategy and repeated
permission gates where current-session authority already exists. It preserves
P45's Linux runner survey, ranking, pins, runner recipes and existing selector
and workflow identity fixes. It does not authorize a release or live installation.

- [x] [P46-T01] Shared repair validation contract: confirmed/refuted/unresolved,
  pre/post-edit evidence, intended test selection and compact handoff records.
- [x] [P46-T02] Conservative inventory: raw guards and tolerance expressions,
  tags, effective shell/environment/directory and validation eligibility hints.
- [x] [P46-T03] Compatible timing identity: workflow path, job/cell and hashed
  command/scope/environment context; legacy samples retained but not reused.
- [x] [P46-T04] Target failing and affected checks. A measured complete bundle
  at or below approximately 30 seconds may run directly; a full step otherwise
  needs an affected-behavior reason. Duration estimates alone do not widen scope.
- [x] [P46-T05] Preserve ordinary required CI; distinguish supplemental filtered
  diagnostics and reconcile expected coverage with complete current-code evidence.
- [x] [P46-T06] Revalidate after editing, restart reviews after a CI repair push,
  honor authoritative reopens, deduplicate replies by disposition round and bind
  authorized merges to the reviewed head without resetting mode/cycle/owner gates.
- [x] [P46-T07] Refresh optimization guidance, both skill pages, README, release
  notes and generated plugin manifests for version 0.13.0.
- [x] [P46-T08] Finish focused regression and instruction-scenario review,
  adversarial implementation review and the four-layer skill quality gate.

### Verification status

The six relevant helper test modules pass: 153 tests in 16.80 seconds. Ruff
passes on the edited Python files. Generated manifests are current. Claude and
Codex static verification has no errors; Claude ignores generated metadata,
and Codex static verification covers the manifest rather than skill execution.
The implementation review returned five findings; all were locally confirmed
and corrected. Command probes and instruction traces cover the final corrections.
The complete evidence, reviewer provenance and limitations are recorded in
`docs/validation/pr-ci-validation-0.13.0.md`.

---

## [x] Project P47: Fusion Windows runner setup and operation skills

**Goal**: Publish a reusable `fusion-runner` plugin with `fusion-runner-setup`
for installing Fusion, Windows, workflow tools, and a GitHub runner service, and
`fusion-runner-run` for operating the configured VM on demand.

**Scope**: Windows 11 Arm64 on Apple Silicon and Windows 11 x64 on Intel Macs.
The skills preserve the distinction between local Windows CI and a specific
GitHub-hosted image. The subsequent live-validation request authorizes an actual
installation and smoke tests on a chosen Mac and private validation repository.

**Current acceptance scope (owner decision, 2026-09-12):** run this delivery's
live tests on the existing Apple Silicon Mac with Windows 11 Arm64 in Fusion.
Intel Windows x64 and another-Mac recovery remain untested future coverage and
are excluded from this delivery's acceptance gates. Existing architecture
selection and refusal contracts remain applicable to the reusable plugin.

**Design**: New plugin and distinct setup/operation triggers. Existing CI audit
skills diagnose workflows; this plugin owns Fusion VM provisioning and lifecycle.
Linux sandbox provisioning is a separate capability. A local secret-free handoff
binds the chosen VM to its GitHub runner and Windows service. The public package
contains instructions, helpers, and an optional manual smoke workflow; vendor
software and Windows images are downloaded from their official sources.

### Tests & Tasks

- [x] [P47-T01] Check installed/source skill names and adjacent triggers; select the public harness and a new plugin
- [x] [P47-T02] Author setup and operation skills, references, and helper scripts
- [x] [P47-T03] Add both install guides, README entries, metadata, and manual smoke workflow
- [x] [P47-TS01] Initial integrated package checks on 2026-09-11 at `21ff87f`: 245 Python tests passed in 45.05 seconds, including all 29 then-existing Fusion helper fixtures; generated manifests, Claude plugin schema, and static Codex manifest validation passed. The existing `_generated` warning remains; static Codex checks do not validate skill following. Link/privacy and independent content review are recorded with the PR validation evidence.
- [x] [P47-TS03] Earlier Claude Code and Codex loader verification and four development placements were recorded. Static manifest verification alone is not fresh-session skill-following evidence; retain that limit in the current validation record.
- [x] [P47-TS02] Live Fusion install, Windows boot, and three actual GitHub smoke jobs passed by 2026-09-11 on one Apple Silicon Mac. Each job used a fresh ephemeral service under a standard Windows account. See the [validation record](plugins/fusion-runner/docs/validation.md).
- [x] [P47-TS04] Identical compatibility smoke passed on real GitHub-hosted Windows 11 Arm64 and Windows Server x64 on 2026-09-08; local Fusion job was skipped in that earlier run and was subsequently validated under P47-TS02
- [x] [P47-T05] Document Broadcom account creation, sign-in, reopening the Fusion URL, release selection, terms/profile prompts, and the 26H1u1 Mac installer filename
- [x] [P47-T06] Record observed installation steps and later successful guest access and CI provisioning. The walkthrough distinguishes observed screens from user reports; intervening account/preference screens were not observed.
- [x] [P47-T07] Explain install-once reuse, preserved baseline versus changing working VM, independent clones, and the required restoration verification; the private pre-registration baseline was preserved unchanged and two independent downloaded restores passed fresh jobs
- [x] [P47-T08] Preserve the six original Windows-on-Mac research files, scrub local account paths, and distinguish the September 8 Parallels proposal from the later Fusion choice and validation
- [x] [P47-T04] PR #57 merged at `02ace8a`; local public main fast-forwarded to that commit, preserving unrelated audit files.
- [x] [P47-TS06] Cover the host-probe JSON contract with mocked macOS success, Rosetta planning, unknown facts, absent/malformed Fusion metadata, invalid storage, and non-macOS cases; verify already-off stop remains observation-only. All 36 helper tests passed in 4.30 seconds after the review repairs.
- [x] [P47-T10] VM power helper 0.2.0 adds optional `--wait-seconds` total-deadline polling. Four delayed/stuck transition fixtures verify a single mutation and a deadline that includes the initial inventory. The default remains one post-request observation.
- [x] [P47-T09] Published [v0.27.0](https://github.com/smorinlabs/smorinlabs-harness/tree/v0.27.0) at PR #68 merge commit `f13af62` on 2026-09-15, including Fusion 0.3.0 and repo-hygiene 0.15.0. Merge CI and generation checks passed. The existing development installations resolve the released sources; Claude Code loaded both plugins, and the Codex read-only loader verified the qualified skill names and source paths with a malformed-skill rejection control.
- **Removed [P47-TS05]:** Owner removed persistent GitHub registration after reboot from this delivery on 2026-09-12; neither passed nor deferred. Ordinary signed-out Windows reboot/access passed. Fresh-agent run → reset → run acceptance passed on 2026-09-13 UTC; see the [curated receipt](docs/validation/windows-acceptance-2026-09-13.json).

**Validation boundary**: The [public validation record](plugins/fusion-runner/docs/validation.md)
and its curated JSON summary describe the exact smoke workload and observed
platform. Live SSH/SFTP access, signed-out pre-registration reboot access,
three non-administrator jobs, two independent archive downloads/restores,
marker preservation, and graceful shutdown passed. Private recovery scripts,
credentials, VM files, account names, and job URLs are not part of this plugin.
The public helper fixtures remain simulated vendor-response tests.

**Related work**: P45's Windows diagnostics and unpushed local execution shipped
in repo-hygiene 0.15.0 with the same release. Native failure/repair, ordinary
signed-out reboot, and unchanged assertions before and after reset passed; the
[local execution receipt](docs/validation/windows-local-2026-09-15.json) records
the accepted scope. The [research decision history](research/topics/windows-on-mac-ci/DECISION.md)
preserves the earlier proposals and owner decisions. P45's unrelated remaining
coverage is unchanged.

Loader note: Claude reports the generator's existing `_generated` manifest
field as an ignored unknown field. Static Codex manifest validation does not
establish runtime loading. Additional provider-backed skill-following scenarios
remain unrun.

---

## [x] Project P48: Concrete context in decision requests

**Goal**: Make an isolated decision understandable during a long coding task:
connect the goal to the affected artifact, explain its current state, and state
exactly what the user's answer changes.

**Scope**: The owner approved ten communication corrections after a read-only
review. Update `clear-decision-communication` to 0.3.0 and the shared precision
rules in `clear-technical-communication` to 0.2.3. Existing skill names,
frontmatter descriptions, tool grants, and installation targets remain stable.

### Tests & Tasks

- [x] [P48-T01] Identify the artifact by type, exact name, and role; restore the goal-to-component connection before an unfamiliar question
- [x] [P48-T02] State current condition and immediate commitment; separate owner judgment from discoverable facts and explain why the answer is needed now
- [x] [P48-T03] Detect unapproved implementation premises, retire obsolete choices, and honor the user's revised authorization without repeating approval
- [x] [P48-T04] Choose representations by missing understanding; diagnose confusion and rewrite the question's context before explaining more internals
- [x] [P48-T05] Preserve claim scope, conditions, and uncertainty; keep tier calculations and drafting logistics out of ordinary requests
- [x] [P48-T06] Add six behavioral cases and an independent-reader procedure; update examples, both skill pages, README, and affected plugin metadata
- [x] [P48-TS01] Evaluation-runner tests: 21 passed in 1.53 seconds after the final fixture expansion; generated manifests and both tools' isolated loading checks passed, with the existing Claude `_generated` warning
- [x] [P48-TS02] Independent content review: repaired internal-sizing contradictions and missing current paths and actor distinctions in the new worked example; re-review passed
- [x] [P48-TS03] Initial draft: review 28 model responses and two independent-reader checks, with 16 overall passes, 12 failures, and eight inconclusive environment attempts; preserve remaining Claude source-fidelity failures and source-snapshot limits
- [x] [P48-TS04] Complete O1's remaining-failure audit: distinguish older candidates from final D, apply the focused evidence/comparison correction, review five affected-case responses (three passes, two failures) and one fresh-reader check, and record a resolution or proposed disposition for every remaining failure
- [x] [P48-TS05] Review exact source-check and measurement wording before editing; test candidate F on the two retained Claude cases and three new controls on both tools: eight responses, three overall passes (one qualified), five failures, and one fresh-reader check. Preserve the original failures, additional limitations, and grading amendment; 21 runner tests pass after the amendment
- [x] [P48-TS06] Implement the optional separate reviewer and one-revision experiment with exact F-draft reuse. R1: eight pairs, five final passes, one failure, two report-format blocks. R2: rerun only the two blocked cases after a parser correction; both yield qualified passes. Latest mixed R1/R2 results: seven material-validity passes with recorded qualifications and one failure, versus three original passes and five failures. Preserve all attempts, fifteen new model calls, one fresh-reader check, 88 runner tests, and a disposition for each residual issue
- [x] [P48-TS07] Repair PR #67's confirmed review findings: restore the complete rendered table example and verify retained captures against hashes recorded by their original writer run. All 104 runner tests and generated-manifest checks pass; GitHub rendering verifies the complete four-cell row. Historical F/R1/R2 evidence remains unchanged, and no model behavior is claimed for the later reference-format revision
- [x] [P48-T07] Prepare the implementation and validation record for draft-PR review; keep the installed skill sources on stable main
- [x] [P48-T08] Resolve or explicitly disposition the remaining behavioral failures before promotion; after an authorized merge, refresh stable main to activate development placements

**Evidence**: [0.3.0 validation record](docs/validation/clear-decision-communication-0.3.0.md),
[O1 audit with the P48-T08 closeout draft](docs/validation/clear-decision-communication-0.3.0-o1.md),
the [exact source-check changes and F results](docs/validation/clear-decision-communication-source-check.md),
and the [separate-review experiment, remaining dispositions, and closeout draft](docs/validation/clear-decision-communication-source-review-experiment.md).
**Closeout**: The [activation record](docs/validation/decision-communication-activation.json)
retains the placement observations, source hashes, preservation check, and
static verification results described below. PR #67 merged as `91dd09a`. The owner then authorized the
stable-main fast-forward and activation. The four existing enabled development
placements now supply `clear-decision-communication` 0.3.0 and
`clear-technical-communication` 0.2.3 to Claude Code and Codex. All instruction
bytes match the merged revision; no duplicate installation was added. The
fast-forward preserved all 194 unrelated untracked files byte-for-byte.
O1's review, delivery, and activation are complete within P48-T08.

Static verification reports no errors for either plugin on either tool.
Claude checks manifests and skill files with the existing ignored `_generated`
warning; Codex checks manifests only. These checks verify the installed source
and static metadata, not runtime adherence. No new model scenarios or
session-backed loading checks were run for activation.

F's instruction-only check did not resolve the retained failures. The optional
runner experiment now executes a separate review and at most one revision. The
observed revisions repair the two original material errors, but a valid
no-findings report still misses production and rollback guarantees in Claude
Case 20. Qualified outputs retain smaller wording defects. Ordinary skill
invocation does not launch the reviewer. The disposition is to retain these
limitations and keep the experiment optional; a no-findings report does not
establish that a response is supported by its sources. A comparison using a
different reviewer remains proposed future work. The R2 reruns resample only
two cases and do not replace
R1's preserved operational failures or establish general reliability.
Model scenarios simulate communication and intended actions. They do not prove
real workflow security or establish a future reliability rate. Historical
validation reports retain the draft status and source identities of their
original runs; this closeout records the later merge and local activation.

### P48 follow-up: concrete language and evidence in developer-tool questions

**Scope**: The owner approved applying the fourth editorial rewrite from the
local Q4 clarity review. Correct `clear-decision-communication` in plugin
0.3.1 while preserving 0.3.0's context, source-checking, and authorization rules.
The trigger description, tool grant, and stable installation targets are unchanged.

- [x] State the complete recommendation before its ID; display numbered options together while preserving stable question and option meanings
- [x] Name commands, tools, artifacts, and roles; request one missing source artifact instead of inventing names or setup behavior
- [x] Attribute evidence to the property it establishes; distinguish individual candidate results from policy scope, preserve defer, and qualify unmeasured comparisons
- [x] Align the template and existing examples; add the owner-preferred historical Q4 rewrite with explicit source limits
- [x] Add cases 23-25 for a different developer-tool proposal, missing setup context, and a numeric reply to a superseded option list
- [ ] [P48-T09] Rewrite the option consequences in fictional examples 3, 4, 5,
  6, and 8 as complete sentences, and name the sequence-number fix in example
  4's hold option. Qualify the documentation's example-file description so
  numbered options apply where a decision is needed. Preserve each option's
  meaning, IDs, and evidence. Deferred from [PR #71's second review](https://github.com/smorinlabs/smorinlabs-harness/pull/71#pullrequestreview-5191380254)
  under the merge-flow convergence rule; this copy-edit follow-up is not complete.

**Validation and activation**: See the [0.3.1 validation record](docs/validation/clear-decision-communication-0.3.1.md)
for exact source snapshots, native session-fork outcomes, semantic limitations,
and package checks. Development placements resolve to the stable main checkout
and load the update after that checkout is fast-forwarded. The validation
record distinguishes instruction edits from repository merge and local activation.

---

## [x] Project P49: Muse GitHub setup skill — local authoring

**Goal:** Provide a reusable installer for organization-member Muse PR feedback
and optional manual fix PRs using the upstream OpenCode Action.

**Scope:** New public `muse-github-setup` skill in `muse-github` 0.1.0. Support
the optional private `repo-secrets --app muse-ci` interface with a public
fallback. Use Muse Spark 1.3 Contributor and a distinct repository key named
`META_MUSE_CI_API_KEY`. Author and validate locally; activation and live paid
acceptance require a separately selected target and authorization.

- [x] Check global name/trigger space and route the public installer separately from private credential handling
- [x] Preserve existing instructions and OpenCode configuration; supply automatic-review and manual-new-PR templates
- [x] Define membership, workflow-writer restrictions, trusted profiles, credential boundaries, immutable review input, and failure behavior
- [x] Add 24 offline behavior tests, workflow lint, generated manifests, and skill-quality review
- [x] Exercise credential-free configuration loading in the installed OpenCode version with an inverse project-config control
- [x] Record exact validation coverage, upstream moving-runtime tradeoff, and unrun live acceptance

**Evidence:** [0.1.0 validation record](docs/validation/muse-github-setup-0.1.0.md).
The local authoring scope is complete. Publishing, live placement, target
installation, secret provisioning, and live review/fix validation remain
separate future work; no such activation is claimed here.
## [x] Project P50: dependabot-sweep skill (repo-hygiene) (v0.16.0)
**Goal**: New `dependabot-sweep` skill in `plugins/repo-hygiene/` — clear the
Dependabot backlog across configured GitHub orgs/repos: TOML scope config
(`~/.config/dependabot-sweep/config.toml`, GitHub + `gh` assumed), one open-only
author-search discovery per org (~1 search-API call, 0 core), a sweep gate,
then one Task subagent per repo-with-PRs delegating red CI to `ci-fix` and
involved merges to `pr-merge-flow`. Auto-fix default with `--no-auto-fix`
opt-out, `--pause-on-conflict`, `--check` report-only. Verdict: create-new (no
fleet collision; single-vs-multi-repo boundary to ci-fix/pr-merge-flow; no
neighbor edits).

### Tests & Tasks
- [x] [P50-T01] Author SKILL.md (6-step workflow, args) + references/config.md + templates/agent-brief.md
- [x] [P50-T02] plugin.meta.toml 0.15.0 → 0.16.0 (description + keywords); `just gen` + gen-check green
- [x] [P50-T03] Dev placement both tools (claude-code, then codex); step-5 symlink + ledger verify green
- [x] [P50-T04] Docs: per-skill page docs/skills/dependabot-sweep.md + README table row (33 → 34 skills)
- [x] [P50-TS01] skill-quality gate PASS — independent content review (1 blocker + 4 advisories, all fixed and re-verified); docs/conventions green; static verify pass claude-code+codex; --deep pass both tools; Codex headless --check E2E found 6/6 PRs, changed nothing (claude-code E2E blocked by weekly model limit)
- [x] [P50-T05] PR, merge, main fast-forward, worktree cleanup (PR #75 merged c1bf875; marketplace v0.28.0 f6ade87 tagged + pushed)
- [x] [P50-T06] Run-1 pilot (15 merged, 2 conflicts deferred) + 3-way stall review (Muse + Codex + local; Gemini blocked on browser auth)
- [x] [P50-T07] Implement stall fixes per Codex-approved plan (6 required changes): bounded dispatcher, scripts/gh_merge.py, hardened brief, [budgets]
- [x] [P50-TS02] Behavioral fixture suite 16/16 green (timeout, eligibility incl. review-comment rules, ambiguous-reconcile, head-change) + helper self-test green in parent and child sandboxes
- [x] [P50-T08] Run-2 pilot on hardened skill (11 merged, 6 deferred with reasons, 0 unknown, 0 hangs) + F6 repair-scope boundary fix

## [x] Project P51: Shared skill references resolve under symlink and copy installs

**Goal:** Repair every unresolvable skill reference across the 9 affected
public plugins so cites hold under symlinked placements, bare per-skill
copies, and lexical path computation.

**Scope:** 34 skills repaired/verified by pilot + 3 gated agent groups
(15 repair, 4 repair+handling, 15 verify-only); 16 integrator-owned
shared-file items; 11 "Resolving shared references" recipe sections;
destination tests for copied artifacts. Bumps: project-harness 0.2.0,
factor-harness 0.2.0, use-html-theme 0.12.0 (new recipe procedure →
minor); fusion-runner 0.3.1, document-merge 0.1.3, repo-hygiene 0.16.1,
clear-decision-communication 0.3.2, clear-technical-communication 0.2.4,
muse-github 0.1.1 (fixes → patch).

- [x] Frozen inventory (376 rows + manual seed) and RED fixture proof on the unedited base
- [x] Pilot (4 skills) + Groups 1–3 (30 skills), each promotion-gated on per-check acceptance
- [x] Integrator pass: shared-file repairs, judgment-call resolutions, pointer rewrite, bumps, manifests
- [x] Full fixture green (exit 0 incl. destination tests); `just all` green; all 9 plugins verify on both tools

**Evidence:** promotion joins per group (77 + 162 + 127 + 4 skill checks, zero
regressions); 34 evidence packs under `/tmp/refcheck-public/packs/` (session
scratch, not committed).

## [x] Project P52: guided-research index moves to research/AGENTS.md (guided-research 0.2.0)

**Goal:** Claude Code v2.1.277+ loads a directory's `AGENTS.md` as instructions, as Codex
does, so a new research index is created as `research/AGENTS.md` in repos without a root `CLAUDE.md`. Existing trees keep working:
the skill reads and updates `research/CLAUDE.md` where it is the only index. Motivated by
smorin-bootstrap P30, which renamed its `research/CLAUDE.md` to `research/AGENTS.md`.

**Out of Scope:** renaming `research/CLAUDE.md` in other repos (this repo included); the
claude.ai-synced copy of the skill, which is already diverged and not editable here.

- [x] [P52-T01] Index references in `SKILL.md` (lines 57, 70, 75), `references/artifacts.md:88`,
      and `references/research-tree.md` (tree diagram, regroup note, index section, update rule)
- [x] [P52-T02] `research-tree.md` gains a **Filename** rule: a new index follows the repo root —
      `research/AGENTS.md` when there is no root `CLAUDE.md`/`CLAUDE.local.md`, else `research/CLAUDE.md`,
      because a `CLAUDE.md` at or above the working directory stops every `AGENTS.md` in the repo from
      loading under Claude Code's default setting; an existing index keeps its name; never create both
- [x] [P52-T03] Plugin 0.1.1 → 0.2.0 (behavior change: new trees get a different filename);
      `just gen`; docs page and RELEASE-NOTES updated; description unchanged, so no trigger re-scan

- [x] [P52-TS01] Live headless E2E (fresh `claude -p`, told to follow the worktree skill, recording a declined
      proposal): a tree with only `research/AGENTS.md` got the Proposal-log entry in `AGENTS.md` and no `CLAUDE.md`;
      a tree with only `research/CLAUDE.md` got it in `CLAUDE.md` and no `AGENTS.md`
- [x] [P52-TS02] Session-backed deep load verification on the worktree skill: claude-code pass, codex pass, no findings;
      `just all` 482 passed, 4 skipped; `skill-quality` layers 1–4 green
- [x] [P52-TS03] Review fix (CodeRabbit on #79): a scratch repo with a root `CLAUDE.md` and `sub/AGENTS.md` loaded only
      the root file after reading `sub/notes.txt`, confirming the finding. After the rule change, a fresh session
      setting up a new index created `research/AGENTS.md` under a root `AGENTS.md` and `research/CLAUDE.md` under a
      root `CLAUDE.md`; `just all` 482 passed, 4 skipped

## [x] Project P53: session-agent-list covers Muse and OpenCode, with names, live and tool filters (session 0.12.0 → 0.13.0)

**Goal:** `session-agent-list` lists sessions from all four agent tools on this
machine — Claude Code, Codex, Muse, and OpenCode — from one read-only
inventory script, shows each tool's session name beside its UUID, and filters
by tool and by sessions running right now.

**Scope:** New `scripts/session-inventory` (uv script, stdlib only, CLI
Design Standard v1.4.14 minimal tier + JSON rules) replaces the hand-run
discovery step for all four tools; format spec gains the session-name element
and live rendering (a running session gets no resume command); subagent and
guardian threads (Codex, OpenCode) are hidden and counted. Rendering contract
otherwise unchanged.

**Out of Scope:** Filtering by a file a session touched; Codex
`archived_sessions/`; resuming, deleting, or writing any session state.

- [x] [P53-T01] Interface spec `docs/session-inventory-cli.md` + conformance note
- [x] [P53-TS01] Fixture tests for all four stores: names, subagent hiding, stale locks, reused PID, missing workspace, `--tool`, `--live`, `--since`, exit codes, JSON error shape — 37 tests, `tests/test_session_inventory.py` (2026-09-22)
- [x] [P53-T02] `session-inventory` script passes P53-TS01 (2026-09-22)
- [x] [P53-T03] SKILL.md + format-spec: four tools, element 22 (session name), live cards, `--tool`/`--live`; description rewritten (2026-09-22)
- [x] [P53-T04] Bump session 0.12.0 → 0.13.0; plugin description, README, docs/skills page; regenerate manifests (2026-09-22)
- [x] [P53-TS02] `just all` green; live read-only run against this machine's four stores — 519 passed / 4 skipped; live run: claude 152, codex 934 (+1000 hidden), muse 146, opencode 4 (2026-09-22)

## [~] Project P54: ID-first decision options and a complete T1 example (clear-decision-communication 0.4.0)
**Goal/Requirement**: Give every decision option one name. Options render as
bullets led by their stable ID, `- Q1.A (Recommended) <action>.`, replacing
`1. <action> (Q1.A; Recommended).`, where the list number was a second name for
the same choice. Replies become `A` / `Q1.A`; `Reply with A or B.`
- Replace the T1 example in `SKILL.md`, which was split across backtick spans,
  with one rendered block plus a table mapping each line to the step 5 reader
  question it answers.
- The new example repairs rules the old one broke: each option states the
  agent's immediate action, reversal effects are visible, the recommendation
  gives a reason, and the fix names the user-visible bug.
- Make `references/worked-examples.md` example 2 match the new T1 example.

**Out of Scope**
- Rewording worked examples beyond the option-line format.
- Historical eval results under `evals/results/`.

### Tests & Tasks
- [x] [P54-T01] `SKILL.md`: step 5 rule, template, T1 example and mapping table, IDs section, reply table
- [x] [P54-T02] `references/worked-examples.md`: 18 option lines, 7 recommendations, 7 reply lines; example 2 synced
- [x] [P54-T03] `references/delivery.md`, `references/clarity.md`, `references/project-policy-example.md`, `docs/skills/clear-decision-communication.md`
- [x] [P54-T04] `evals/evals.json`: expectations for evals 23 and 24; eval 25 renamed `superseded-lettered-option-reply` with a stale-letter reply; `evals/README.md` wording
- [x] [P54-T05] Bump to 0.4.0 (reply grammar change → minor); regenerate manifests
- [x] [P54-TS01] `just all` green: 482 passed, 4 skipped
- [x] [P54-TS02] No old-format lines outside historical records (`(option N, Qn.X)`, `; Recommended)`, `Reply with 1`)

## [x] Project P55: session-status draws a dynamic ASCII kanban board (session 0.12.0)
**Goal/Requirement**: `session-status` shows what's left as an ASCII kanban
board inside its ledger whenever the shape of the work calls for one — not
opt-in, not always-on.
- Include rule: two or more pieces of work moving in parallel, five or more
  items left in the current focus, stated dependencies that decide the order,
  or an explicit ask; skip a sequential remainder of four or fewer items, a
  single item, or a "brief" / "no board" ask.
- Columns come from the plan's own status words when it tracks three or more
  informative unfinished states; otherwise `NOW │ NEXT │ LATER │ BLOCKED`.
  BLOCKED is added whenever a stated dependency exists.
- Parallel work renders as swimlanes; lanes with nothing in progress collapse
  to one summary card. Done work is one rolled-up line, never a column.
- The board replaces the remaining-work zones; plain sentences follow for
  the NOW and NEXT cards so Law 1 holds.

**Out of Scope**
- Live probes (git, PR, CI) to decide columns — the skill stays probe-free.
- Changes to `session-recap` or other session siblings.

### Tests & Tasks
- [x] [P55-T01] `SKILL.md`: description names the board; new *The board* section (when, columns, layout, placement, drawing rules) with width-checked Medium and swimlane Large mockups (Red Flags table kept at 6 rows per house style)
- [x] [P55-T02] `docs/skills/session-status.md` + README row + `RELEASE-NOTES.md` Unreleased entry
- [x] [P55-T03] Bump `session` 0.11.2 → 0.12.0 (trigger change → minor); regenerate manifests
- [x] [P55-TS01] `just all` green: 482 passed, 4 skipped
- [x] [P55-TS02] `skill-quality` against the worktree path: content, docs, gen-check, static verify (claude-code + codex) pass
- [x] [P55-TS04] Deep load verification: Claude Code and Codex each load the skill in a live session and pass, nothing skipped
- [x] [P55-TS03] Fenced grid renders aligned in Claude Code and in Codex: manual check passed 2026-09-26; in Codex a fixture P21 plan drew the board unprompted (NOW T08, NEXT T09, LATER T10/T12, BLOCKED T11 waiting on T12), a 3-item sequential P12 drew none, and "as a kanban" forced one
## [x] Project P56: Single-source clear-decision-communication (clear-decision-communication 0.5.0)
**Goal/Requirement**: Every rule has exactly one home. `SKILL.md` keeps a rule
inline only when it fires at a fixed workflow step on every run and is compact;
everything else lives in exactly one reference, and `SKILL.md` gives one
sentence plus the pointer. Behavior must not regress.
- Remove the mirrored tables (tier table, change-type table) and their
  "edit both together" notes.
- One reply table, one silence/skip rule, one batching rule (`delivery.md`); the
  reply table is the union of the two current tables.
- One pre-send checklist (`SKILL.md` step 6) with `clarity.md`'s error catalog
  as its detail; `standards.md` keeps only the standards and their limits.
- `clarity.md` owns self-contained references; new `references/evidence.md`
  owns evidence status, claim support, and measurement reporting;
  `decision-record.md` owns the record threshold.
- Move the 3,770-word verbatim source framework out of the skill to
  `docs/superpowers/specs/`; the provenance and licence table stays.
- Worked example 2 points to the `SKILL.md` T1 example instead of copying it.
- Move text, do not reword it; where two paraphrases merge, keep the more
  specific one and list dropped nuance in the PR body.

**Out of Scope**
- Rewording rules, adding rules, or changing behavior.
- Historical `docs/validation/*` snapshots and `evals/results/*`.
- `evals/run_evals.py`.

### Tests & Tasks
- [x] [P56-TS01] Baseline: all 25 evals on Claude against the unchanged skill (`3c3e82c`), graded blind by independent graders from `review.json` expectations
- [x] [P56-T01] Ownership map: one home per rule D1–D12
- [x] [P56-T02] Restructure references per the map
- [x] [P56-T03] Reduce `SKILL.md` to the spine; measure its word count: 6,075 -> 4,332 words; skill plus references ~24,900 -> 19,215
- [x] [P56-T04] Move the verbatim framework to `docs/superpowers/specs/`; update pointers and the docs page files table
- [x] [P56-TS02] Duplication re-measured: no rule stated in two places; no mirrored table
- [x] [P56-TS03] Refactor: same 25 evals, same grader prompt, blind; every baseline pass still passes; any pass->fail investigated as a wording dependency, not re-rolled
- [x] [P56-TS04] `just all` green
- [x] [P56-T05] Bump to 0.5.0 (what loads changes); PR with baseline/refactor comparison
      Result: baseline 23/25, refactor 24/25; 22 identical verdicts; case 5 pass->fail attributed to a
      pre-existing gap (baseline case 11 shows the same slip). Record: `docs/validation/clear-decision-communication-0.5.0.md`.

## [x] Project P57: Unperformed actions are stated as next steps (clear-decision-communication 0.7.0 → 0.7.1)
**Goal/Requirement**: A response never describes an action it has not performed as in progress or done.
Found by the P56 parity evals: baseline case 11 ("I'm deploying ... to staging now") and refactor case 5
("I'm running it now") both failed on this, and no rule in the skill covers it.
- Add one rule where delivery and next actions are stated.
- Add an eval case whose expectations catch a present-tense claim of an unperformed action.

**Out of Scope**
- Other P56 findings.

### Tests & Tasks
- [x] [P57-TS01] New eval case (30) fails on the current skill (red)
      Result: case 30 did not discriminate (the unchanged skill stated the action as a next step); case 5 did ("I'm running the test first").
- [x] [P57-T01] Add the rule
- [x] [P57-TS02] New case plus cases 5 and 11 pass on the revised skill, graded blind
      Result: 30, 5, and 11 pass blind. Record: `docs/validation/clear-decision-communication-0.7.1.md`.

## [x] Project P58: dependabot-sweep durable core — S1–S6 in four slices (repo-hygiene 0.16.1 → 0.17.0)
**Historical ID**: P52 in Claude session `76b20680-b740-4ff9-8f48-1d9db6474b2a`; renumbered to P58 on 2026-09-26 because main assigned P52 to the guided-research index change.
**Completed**: 2026-09-27. Release tag `v0.31.0` points to merge commit `2453601fc516288fa49f1000da416fba3de0d682`; approved Gmail2PDF PR 40 is merged at `f30d0e720bb8f5c783fe355693e3fa55e466ed7b`. Validation and pilot limits are recorded in [the release evidence](docs/validation/dependabot-sweep-0.17.0.md).

**Goal/Requirement**: Replace the prose-only sweep coordination in
`plugins/repo-hygiene/skills/dependabot-sweep/` with an executable, durable
spine so every selected Dependabot PR stays accounted for across worker
crashes, restarts, and conversational follow-ups, and one named executor
merges. The 19 retrospective findings F01–F19
(`docs/handoffs/2026-09-21-dependabot-workflow-retrospective.md`) map to six
overlapping solutions: S1 durable core, S2 safety contract, S3 diagnosis,
S4 authority, S5 patience, S6 proof.
- Human-first report rows: org/repo#number + title lead; bracketed stable ids ride along as join keys
- Cards, not families: run header + one card per PR + worker diary; issues/evidence/actions are card sections
- 5 plain checks replace the visible 12 gates; 8 PR states (NEW/READY/WAITING/BLOCKED/NEEDS_OWNER/MERGED/UNKNOWN/CLOSED), only NEEDS_OWNER needs approval
- Approval output most-consequential-first with a fixed decision block per PR
- Observed reality (reconcile, verify) may move any non-terminal card to MERGED; worker claims stay bound to the strict transition table
- Compat kept: exit codes 0/10/11/12, `GH_MERGE_*` env, `--no-auto-fix`, `--assert-trivial` flag shape, Iron Law dispositions, `--match-head-commit`, queue-acceptance-is-pending

**Out of Scope**
- Any live sweep before the limited pilot in Slice 4
- A database store (JSONL extends the progress-log precedent)
- 12 visible gates or 7 record families as user-facing concepts

**Decision Q2 (2026-09-22): A** — full scope S1→S2→S3/S4/S5, S6 applied to each slice.
**Decision Q3 (2026-09-22): A** — master plan + Slice 1 implementation in worktree `feat/sweep-durable-core`.
**Decision Q4 (2026-09-22): A** — repair the nine blocking Slice 1 review defects (P1–P7, P9–P11) in the same worktree before Slice 2, tests first; P8 (quarantine has no exit path) and P12 (supersession ownership mid-attempt) carried to Slice 2.

### Tests & Tasks
- [x] [P58-T01] Slice 1 spine: states with enforced transitions, cards, leases (free/held/quarantined/released), append-only JSONL store with replay, restart reconciliation, per-repo scheduling, outcome records with required evidence, renderer, approval presenter — `scripts/sweep_core.py`, `scripts/sweep_coordinator.py`, `scripts/sweep_report.py` (2026-09-22)
- [x] [P58-T02] Slice 1 review repairs (Q4.A, 2026-09-22): observed-reality path on `Card` (`observe_merged`, `restore_prior`, `observe_merge_retracted`) beside the strict worker table; replay recovers id counters from seen ids; validate-then-apply outcome batches with duplicate refusal; severity and reason-code validation; `READY -> CLOSED`; `cutoff` on the run header; fixed-scope arrivals recorded outside the selected set; renderer shows delivered (direct + via replacement), PREPARED, linked replacements, ARRIVED AFTER CUTOFF
- [x] [P58-TS01] T01 crash accounting, T02 scope preservation, T03 ten-PR fixture, T10 replacement/arrival/cutoff identity — `tests/test_sweep_slice1.py`, 31 tests green (2026-09-22)
- [x] [P58-T03] Slice 2: 5-check evaluator `scripts/sweep_evaluator.py` (2026-09-22): effective policy from branch protection + branch rules + per-ruleset detail (unknown never means none; producer identity on required checks); full-refresh observation bound to head; classifier receipt bound to head and files digest; field-wise readiness fingerprint (T05); `verify_merged` for check 5. API shapes re-verified against docs.github.com REST pages and live GraphQL introspection (mergeable_state, check-run status/conclusion, combined status, MergeQueueEntryState, MergeStateStatus)
- [x] [P58-T04] Slice 2: handoff protocol `scripts/sweep_protocol.py` + coordinator recovery (2026-09-22): `Tasking` record (mode/repairs/approvals/holds/per-card deadlines, repo settings never a repair), brief rendered from `templates/agent-brief.md` with a placeholder guard, `helper_command` binding the card's deadline; successor attempts `AGT-00n.k+1` inheriting deadlines (`schedule`); quarantined leases reconciled in `reconcile` with the ambiguity rule (merged claim without commit+timestamp stays quarantined) and `resolve_quarantine` (P8); merged/ready refused on a quarantined repo; idempotent `closed` after coordinator supersession and tolerant `register_replacement` (P12); READY cards re-schedulable
- [x] [P58-T05] Slice 2: `scripts/gh_merge.py` unchanged and named as transport; `helper_outcome` maps exit 0 to verify (never a merged record), exit 10 via the helper's literal reason strings (pinned to source by test) and GitHub's documented mergeable_state values, exit 11 to unknown, else K12; queue-shape negative control (every MergeQueueEntryState and auto-merge arming are WAITING K10, queue-required READY carries merge_path queue); SKILL.md steps 4/6 and the brief name one executor per repository (F16)
- [x] [P58-TS02] T05 stale readiness invalidation, T06 lost-response restart across JSONL replay, T07 reviewer outage (required vs optional) and legitimate vs prerequisite skip, T12 evidence cannot pass by omission — `tests/test_sweep_slice2.py`, 53 tests green (2026-09-22)
- [x] [P58-T06] Slice 3 (2026-09-22): S3 `scripts/sweep_diagnosis.py` (matched baseline/candidate controls over workflow/job/matrix/command/toolchain/environment/inputs; K05 baseline with one shared `ISS` incident per repo, K04 regression or inconclusive naming the gap, K17 same-head transient, K06 environment table; every verdict holds); S4 authority in `scripts/sweep_protocol.py` (closed repair vocabulary, `authorize`, `resolve_mode`, `executor_for`, scope and run deadline in every Tasking and brief); S5 `scripts/sweep_patience.py` (process-group `run_bounded`, `delegate_env`, `plan_observation`, verified `continuation`); coordinator `wake`, same-state re-hold, run clock, `expire`, `run_ending`/`finish_run`, repo lock files and session-aware reconcile; missing K03/K05/K06/K15 evaluator defaults
- [x] [P58-TS03] T04 baseline vs regression, T08 one writer per repo and queue state, T09 mode/stop semantics, T11 total bounds across the process tree — `tests/test_sweep_slice3.py`, 38 tests green (2026-09-22)
- [x] [P58-TS04] Slice 4: config precedence and validation, observation fetch against a mock GitHub (section isolation, truncation, GraphQL errors, deadline), CLI contract (help/version/usage/exit codes/error schema/lifecycle), read-only dry run on one real PR — `tests/test_sweep_slice4.py`, 54 tests green (2026-09-27); approved live pilot merged PR 40 and verified store replay on 2026-09-27
- [x] [P58-T07] Slice 4. Non-mutating half done 2026-09-22 (Q6.A): `scripts/sweep_config.py` (precedence flags > env > config > defaults, closed repair vocabulary, budgets incl. `run_budget_secs`/`observation_window_secs`/`poll_floor_secs`/`stale_after_secs`, per-scope overrides, authority dict), `scripts/sweep_observe.py` (one full observation over the helper's bounded HTTP: pull, files, reviews, GraphQL threads+queue, check-runs, check-suites, statuses, protection, branch rules, per-ruleset detail; per-section failure isolation; JSON round trip), `scripts/sweep_cli.py` (noun-verb per CLI Design Standard v1.4.14, minimal tier: run/attempt/brief/card/pr/approval; `references/cli-interface.md`, `references/cli-conformance.md`), `RunHeader.authority` persisted by `run create`, config keys documented, SKILL.md run wiring. The named gated pilot "Pilot for Gmail to PDF" merged explicitly approved `smorinlabs/gmail2pdf#40` on 2026-09-27, verified merge commit/timestamp and durable replay, with no repairs. Post-merge main CI passed all eight applicable workflows. Completed 2026-09-27: [implementation PR 87](https://github.com/smorinlabs/smorinlabs-harness/pull/87) merged, [marketplace v0.31.0](https://github.com/smorinlabs/smorinlabs-harness/tree/v0.31.0) published with repo-hygiene 0.17.0, post-merge CI passed, main fast-forwarded, and the completed sweep worktree and merged local branch removed. All 195 unrelated untracked files and both other worktrees were preserved
- [x] Regression Test Status — final integration with current main passed `just all` on 2026-09-27: 835 tests passed, 4 platform skips, generation current. The 24 standalone helper tests also passed; `gh_merge.py` remains unchanged.

**Slice 3 assumptions (historical, agent, 2026-09-22; foreign-worker takeover corrected in PR 87)**: worker claims stay on the strict table, so a woken WAITING card whose checks turn green returns `ready` and merges on its next dispatch (observed merges still close any card through reconcile/verify); repository lock files live at `<store>.locks/` whenever the store has a path; another session's attempt is reconciled only past `stale_after_secs` of heartbeat (`last_progress_at`, refreshed at schedule and return), so Slice 4 must choose that bound at least the per-PR budget; `run_budget_secs`, the observation window, and `stale_after_secs` are call arguments until Slice 4 adds config keys; `expire` touches only idle NEW/READY cards; the environment-signature table has four patterns (disk, DNS, runner lost, network reset); the repair named `lockfile` (Slice 2 fixture) is canonical. The historical helper mapping for `merge queue required` was corrected before the pilot on 2026-09-26: it now records `BLOCKED K12` with an explicit helper/evaluator disagreement or wrong-executor reason, requiring fresh policy re-evaluation. Only observed queue state uses `K10`.

**Pre-pilot safety fixes (2026-09-26)**: matched baseline evidence now precedes runner/network signature heuristics in `sweep_diagnosis.py`; matched passing controls remain K04, matching failures remain K05, and differing failures remain inconclusive K04. The helper queue-required refusal now stays BLOCKED K12 with explicit disagreement and fresh-policy instructions in `sweep_protocol.py`; `gh_merge.py` is unchanged. Added 17 regression cases covering control precedence, heuristic fallback, refusal persistence/replay, and subsequent executor selection.

**Pilot review corrections (2026-09-26)**: a fresh failed or pending check after an approval hold can now become BLOCKED or WAITING without stranding the attempt; direct NEEDS_OWNER to MERGED remains forbidden. Green-check evidence excludes legitimate skips from its successful count. A dedicated wrapper `scripts/sweep_merge.py` binds the unchanged merge helper to the full classified and approved head, refusing a different preflight head before any PUT; tasking and worker briefs use that wrapper. These corrections have focused regression coverage and independent review before live mutation.

**Per-repository authority (2026-09-27)**: release review reproduced loss of organization-level `auto_fix=false` and empty repair permissions during run creation. The correction resolves authority once per selected repository, persists it under the run header, and uses it for worker briefs and evaluation; newer stores fail closed if a repository entry is missing. Older flat-authority stores retain their prior shape.

**PR 87 review corrections (2026-09-27, final suite 835 passed / 4 platform skips)**: store operations now refresh under a bounded process lock and commit one complete transaction, including run scope, saved authority, and deadlines. Crashes before commit cannot publish partial scope or duplicate IDs; torn final appends are preserved before repair. Collection checks current lease ownership, coordinator session, and attempt generation. Heartbeat age no longer permits takeover: another session's worker and delegates must be verified stopped and named with `run reconcile --stopped ATTEMPT`. Required producer checks cannot accept unattributed commit statuses; delegation preserves both inherited deadline variables; approval output includes linked replacements; evaluated heads transfer to cards and invalidate approvals for other heads. The completed Gmail2PDF pilot journal replays unchanged under the revised code.

**Slice 2 assumptions (agent, 2026-09-22)**: undiagnosed red maps to K04 with confidence low until Slice 3's diagnosis stage (one tested table, `REASON_DEFAULTS`); reviewer identity = configured `reviewer_contexts` plus a rate-limit/quota description pattern on commit statuses; a later COMMENTED review does not withdraw an approval (only DISMISSED or CHANGES_REQUESTED do); `--check`/`--no-auto-fix` select mode `inspect`; orchestrator run wiring (commands to create/schedule/collect/render) is Slice 4 pilot work.

### Deliverable
Final integrated verification, 2026-09-27, including `tests/test_sweep_merge.py`:
```bash
$ just all
835 passed, 4 skipped in 81.62s
```

### Automated Verification
- `just all` green (gen-check + full pytest)
- `uv run python plugins/repo-hygiene/skills/dependabot-sweep/scripts/test-gh-merge.py` reports 24 OK (helper untouched by Slice 1)

### Manual Verification
- Approved execution 2026-09-27: exact head `44a32b2547c27bdf2caa725b54672cb068122a10` merged through the head-bound wrapper as `f30d0e720bb8f5c783fe355693e3fa55e466ed7b` at `2026-09-27T07:32:42Z`. Fresh independent observations confirmed the result. Reloaded durable store accounts for one selected/merged/delivered PR, zero unknowns, and a released lease. See [validation record](docs/validation/dependabot-sweep-0.17.0.md).
- Gated preparation 2026-09-27: PR 40, Tach 0.35.0 to 0.35.1, only `uv.lock`; worker observation and classification returned NEEDS_OWNER K16, collection completed and released the repository lease. Accurate check counts are 22 successful and 8 skipped. The preparation run ended with exceptions and no continuation; execution then required specific PR approval and a new linked run with fresh deadlines. At that preparation checkpoint, no pilot merge or release had occurred.
- Read-only dry run 2026-09-22 (Q6.A): `python3 scripts/sweep_cli.py pr observe 'smorinlabs/gmail2pdf#40' -o json` read every section (pull, files, reviews, threads, check-runs, check-suites, statuses, queue, protection 404, branch rules with one org ruleset detail); the only changed file was `uv.lock`, so `pr evaluate ... --dependency-only --classifier "claude session c-f7, dry run" --mode inspect` returned READY (30 checks green, 8 legitimately skipped, 0 unresolved threads, `mergeable_state` clean, merge path none) and the same observation without the attestation returned BLOCKED K09. No store, no lease, no mutation; roughly ten REST calls plus one GraphQL call
- Render `sweep_report.render_report` on a fixture with one replacement merge and one late arrival: header shows selected and delivered counts separately, unresolved cards come first, the replacement merge line reads `delivers [PR-0xx]`, one continuation line closes the report

## [x] Project P59: Layered grounding, decision layer, process diagrams, and option trade-offs (clear-decision-communication 0.5.0 → 0.6.0)
**Goal/Requirement**: A decision brief lets a reader who never watched the run
understand the situation, the kind of decision, and what each option costs.
Found in a Muse session (HR-B Q1, 2026-09-27): a process question about what
R69 revision r11 should contain opened with a glossary of IDs. It never said
"we are deciding X as part of process Y", drew no picture of the revision and
pack dependencies, did not say that one option silently settled a substantive
question, and gave the recommended option no cost and the runner-up no
condition under which it wins.
- Grounding ladder: L1 situation in plain words, L2 moving parts and state
  (diagram when three or more relationships interact), L3 evidence; depth by tier.
- Decision layer: state whether the question is substantive or process; a
  process question names the underlying substantive question and whether any
  option settles it.
- Routing row for versions, dependencies, and ordering across work items; a
  diagram is required at T2+ when three or more items interact.
- Identifiers are explained by their role in the situation, not only defined.
- Every option at T2+ states what it gives, what it gives up, and how to reverse
  it; a runner-up line states when the strongest alternative wins.
- The removal test is judged as a cold reader.

**Out of Scope**
- P57 (unperformed actions as next steps).
- Restructuring the template, IDs, or reply grammar.
- `evals/run_evals.py`.

### Tests & Tasks
- [x] [P59-TS01] Add eval cases 26 (process decision) and 27 (option trade-offs); run on the unchanged skill; expect failures (red)
      Result (Claude, self-graded): case 26 failed (no diagram, no decision layer, invented a review step in option B); case 27 passed all 4 on the unchanged skill, so it does not discriminate.
- [x] [P59-T01] `SKILL.md`: grounding ladder, decision layer, routing row, option trade-off slots, runner-up line, red flags
- [x] [P59-T02] `references/axes-and-tiers.md`: orchestration stage row; context-gap expansion explains roles
- [x] [P59-T03] `references/clarity.md`: cold-reader removal test; glossary-instead-of-grounding error
- [x] [P59-T04] `references/representation.md`: process-dependency form guidance
- [x] [P59-T05] `references/worked-examples.md`: example 10, a process decision with a timeline
- [x] [P59-TS02] Cases 26 and 27 pass on the revised skill; cases 2 and 8 still pass (T1 brevity and T2 regression checks)
      Result (Claude, self-graded): 26 pass 6/6, 27 pass 4/4, 2 pass, 8 pass (neutral, no invented runner-up). Briefs run long: 960 and 823 words. Blind grading not yet done.
- [x] [P59-TS03] `just all` green
- [x] [P59-T06] Bump to 0.6.0; update README/docs counts; regenerate manifests
- [x] [P59-T07] Merge the PR; fast-forward the main checkout; remove the worktree; release notes with the next harness release
      Shipped in v0.31.1 (PR #89).

## [x] Project P60: Complexity-keyed visual trigger for decision questions (clear-decision-communication 0.6.0 → 0.7.0, question-walkthrough 0.2.2 → 0.3.0)
**Goal/Requirement**: A complex decision question carries a visual; a simple one does not.
Whether a visual is required depends on complexity, not on change type.
The trigger fires when the reader must hold three or more relationships, simulate order or
state, or compare paths that differ between options, whether the decision is about process,
code, or architecture. PR #89 made the rule firm only for process decisions, and
`question-walkthrough`, which framed the HR-B Q1 that started this work, has no visual guidance.
- `clear-decision-communication` step 4: one visual trigger; the change-type table picks the form.
- Step 6 check: when the trigger fires, a framed visual precedes the question.
- `references/delivery.md`: per-option path diagrams go in `AskUserQuestion` previews when supported.
- `question-walkthrough`: pre-reads apply the same trigger and forms; the visual rides the turn-ending pre-read.

**Out of Scope**
- Rendered or HTML diagrams (html-explain, show-me).
- New ASCII forms.

### Tests & Tasks
- [x] [P60-TS01] Eval case 28 (architecture decision needs a visual before the question) and case 29 (simple control, no diagram); run on the unchanged skill (red)
      Result (Claude, self-graded): both PASS on 0.6.0. PR #89's L2 grounding already puts the diagram before the question, so neither case discriminates; they stay as regression guards.
- [x] [P60-TS01b] Walkthrough red/green: the case-28 design note as a one-question walk, staged skill-only workspace, one run each
      Result: unchanged walkthrough gave a 590-word pre-read with tables and no path visual; revised gave a framed today/option-1/option-2 path diagram with a reading line (777 words). Slip: Unicode box characters instead of ASCII.
- [x] [P60-T01] `clear-decision-communication` SKILL.md: visual trigger in step 4, step 6 check, template placement, red flag
- [x] [P60-T02] `references/delivery.md`: preview guidance
- [x] [P60-T03] `question-walkthrough` SKILL.md: pre-read visual trigger and red flag
- [x] [P60-TS02] Cases 28 and 29 pass on the revised skill; cases 2, 8, 26 still pass
      Result (Claude, self-graded): 28 pass (the complete diagram precedes the question). 29: no-diagram criterion met; length criterion unmet (brief 173 words excluding the next-action note, against about 80; the unchanged skill gave 141, so T1 wordiness predates this change). Cases 2, 8, 26 not rerun: the rules they exercise are unchanged.
- [x] [P60-TS03] `just all` green
- [x] [P60-T04] Bump both plugins; update counts and docs; regenerate manifests
- [x] [P60-T05] Merge the PR; fast-forward the main checkout; remove the worktree; release notes with the next harness release
      Shipped in v0.31.1 (PR #90).

## [-] Project P61: T1 briefs stay near their length signal (clear-decision-communication 0.7.0 → 0.7.1)
**Closed 2026-09-28 (owner decision Q7.A)**: the main fix shipped in v0.31.1 (173 → 124–154 words; target about 100). Remaining run-to-run variance is not worth further eval rounds; case 29 stays in the suite as a guard.
**Goal/Requirement**: A simple, verified ask (T1) reads in about 100 words (target raised from 80 by owner decision Q6.A, 2026-09-28, to match the skill's own example). Case 29 measured
173 words on 0.7.0 and 141 on 0.6.0 for a verified merge, because the brief restated the
handoff in a context paragraph and repeated facts inside the options.
- T1 rendering names its five parts, forbids a handoff-restating paragraph, gives options the
  example's short-clause shape, and sets a review signal at about 120 words that names what to cut.

**Out of Scope**
- T2 and T3 length; grounding layers.

### Tests & Tasks
- [x] [P61-TS01] Case 29 length criterion fails on the current skill (red)
      Result: 173 words on 0.7.0.
- [x] [P61-T01] T1 rendering recipe in `SKILL.md`
- [-] [P61-TS02] Case 29 passes all criteria on the revised skill, graded blind
      Result so far: blind fail at 152 words (first recipe); 133 and 141 words after the option-shape sentence (unblinded). The skill's own T1 example is 102 words, so the target needed an owner decision.
      Q6.A (2026-09-28): T1 target set to about 100 words; example trimmed to 92 words (dropped "ships with the next deploy"). Final blind grade, two runs: 124 words pass; 154 words fail (length, plus an invented release boundary and an unsupported claim about other work). Left open: 1 of 2 runs passes.
- [x] [P61-TS03] Blind grading of cases 26–30 on the released skill (P59/P60 follow-up)
      Result: after 5/7 pass (26, 27, 30, 5, 11); 28 fails on an unlabeled inference, 29 on length. Before 2/7.

## [x] Project P62: Dependabot sweep reporting, follow-ups and bounded execution (repo-hygiene 0.17.0 → 0.18.0)

**Purpose:** Turn sweep results into a complete saved and inline report, with
actionable recommendations for every unresolved PR and follow-up. The public
repository sweep exposed ambiguous counts, unsupported owner-hold labels,
dependency-consumer gaps, expired work admission and late discovery.

**Scope:** Seven accepted changes: complete delivery; durable follow-up
lifecycle; separate technical conditions, execution stops and owner decisions;
dependency/check applicability evidence; bounded scheduling; complete accounting
and incremental discovery; accurate partial-return instructions. Preserve the
existing exact-commit merge gates, one repository executor, durable recovery,
quarantine and inherited deadlines. Open-PR repairs are a separate workstream.

- [x] [P62-T01] Complete renderer and matching saved/inline delivery, including closures, replacements, late arrivals and recommendations
- [x] [P62-T02] Extend incidents and current-condition records, preserving history and sourced owner holds
- [x] [P62-T03] Bound admission by capacity, batch size and remaining time; support scoped discovery and read-only evidence refresh
- [x] [P62-T04] Require consumer/version/check evidence in classifier receipts without waiving required checks
- [x] [P62-T05] Refresh skill, worker brief, CLI reference, user docs and generated plugin metadata
- [x] [P62-TS01] Focused behavior tests, old-journal replay and complete saved campaign report acceptance
- [x] [P62-TS02] Independent task reviews, integration review, skill-quality/load checks and full repository validation

P62 validation: 1,122 tests passed, 4 skipped; generated manifests checked.
Independent integration review passed. The archived 36-PR report replay and
fresh Claude/Codex simulated-report delivery passed. These implementation checks
precede PR delivery; installation synchronization and release remain separate actions.

## [x] Project P63: muse-github-setup model choice with a contributor default (muse-github 0.1.1 → 0.2.0)

**Purpose:** Keep `muse-spark-1.3-contributor` as the default Muse model while
letting the owner explicitly choose another listed model. Today the model is
hardcoded in six template locations, and a hand edit that misses one makes
`muse_ci.py` refuse the policy.

**Scope:** `install.py --model` with an allowlist (`muse-spark-1.3-contributor`
default, `muse-spark-1.3`, `muse-wonder-1.0`) that writes every template location
consistently; SKILL.md and user docs state the contributor default and the
explicit-request rule. Wonder Full is excluded until its model ID is published.
The repo-secrets detection change lives in the private smorin-skills repository.

- [x] [P63-TS01] Tests: default is contributor; each listed model is written everywhere; unlisted models and model changes on an installed repository are refused
- [x] [P63-T01] Add the installer `--model` allowlist
- [x] [P63-T02] Document the model table and explicit-request rule; bump muse-github to 0.2.0
- [x] [P63-T03] Pass `just all`, open the PR, and merge (#96, merge commit `019b0fb`; released in v0.32.1)

## [x] Project P64: session-inventory reads OpenCode's `session_v2` table (session 0.13.0 → 0.13.1)

**Purpose:** Newer OpenCode releases (seen with v2.2.7, and rows from v2.0.29) write sessions to `session_v2` in `opencode.db`;
the old `session` table stopped receiving rows. `session-inventory` reads only
`session`, so every OpenCode session created since the change is missing from
`session-agent-list` (on the reporting machine: 17 sessions in `session_v2`,
5 in `session`, newest 2026-11-11). Found on 2026-11-11 while building
smorin-bootstrap's `lost-sessions`.

**Scope:** Read `session_v2` when it exists, otherwise `session`. `session_v2`
holds every row `session` does, with the same columns and millisecond times.
Docs name both tables.

- [x] [P64-TS01] Test: a `session_v2`-only session is listed with slug, title, folder, resume, archive and subagent handling; a database with only `session` still works
- [x] [P64-T01] `scan_opencode` prefers `session_v2`; update `docs/session-inventory-cli.md`
- [x] [P64-TS02] Test: a `session`-only row next to `session_v2` is listed with `resume_blocked: legacy_only` and no
      resume or export command, and counted in `sources.opencode.legacy_only`; a v2 `fork_session_id` gives fork
      lineage and stays listed (CodeRabbit review on PR #99)
- [x] [P64-T03] `scan_opencode` adds legacy-only rows and v2 fork lineage; docs name `legacy_only`
- [x] [P64-T02] Bump session to 0.13.1; release notes; pass `just all`, open the PR, and merge (#99; released in v0.32.2)

## [x] Project P65: Native Codex marketplace manifest and install docs (harness-kit v0.3.1 → v0.4.0)

**Purpose:** Publish a native Codex marketplace at `.agents/plugins/marketplace.json`,
generated by harness-kit v0.4.0, and document the GitHub install route
(`codex plugin marketplace add smorinlabs/smorinlabs-skills` then
`codex plugin add <plugin>@smorinlabs-skills`). The README and `docs/skills/*`
sent Codex users to a local clone registered in `~/.codex/config.toml`.

**Context:** codex-cli 0.167.2 already installs from GitHub by falling back to
`.claude-plugin/marketplace.json` (verified 2026-11-12 in a scratch `CODEX_HOME`).
The native file adds install policy (`AVAILABLE` / `ON_INSTALL`) and category,
and removes the dependency on that compatibility path. harness-kit change:
smorinlabs/harness-kit#31.

**Out of Scope:** per-plugin Codex policy overrides; Claude-only plugins (none today).

- [x] [P65-TS01] `just gen-check` passes, and fails when `.agents/plugins/marketplace.json` is deleted
- [x] [P65-TS02] Scratch-`CODEX_HOME` transcript from the PR branch: `marketplace add` loads `.agents/plugins/marketplace.json`, 16 plugins listed, `plugin add explain@smorinlabs-skills` succeeds
- [x] [P65-T01] Pin harness-kit `v0.4.0`, set `display_name`, run `just gen`, commit the generated manifest
- [x] [P65-T02] README and `docs/skills/*` Codex install instructions use the two commands; local clone kept as the development path
- [x] [P65-T03] Release per the repo's flow (`release/next` → PR → merge commit → tag the merge commit) (#101; released in v0.32.3)

## [x] Project P66: session-spinoff — launch a side idea in a fresh agent in a Rex tab (session 0.13.1 → 0.14.0)

**Purpose:** An idea that comes up mid-session (a bug, feature, or fix, often in
another repo) should not derail the current session or fill its context. The new
`session-spinoff` skill writes a self-contained brief for that idea, finds the
target repo, creates a worktree from `origin/<default-branch>`, asks where to put
it (Rex sessions ranked by fit, or a new session with a confirmed name) and which
agent to run (claude, codex, or muse; the current agent is the default), launches
the agent in a Rex tab with the brief as its first prompt, and prints the command
that jumps to the new tab.

**Arguments:** `[idea] [--new | --session <label|id>] [--name <session-name>]
[--repo <name|path>] [--claude | --codex | --muse] [--dry-run]`. Each flag
answers one question in advance; `--name` implies `--new`.

**Out of Scope:** `--branch`, `--focus`, `--base` (deferred); editing
`agent-fork` (accepted adjacent, separate repo).

- [x] [P66-TS01] Test: the argument gate accepts every valid combination and refuses `--new`+`--session`, `--name`+`--session`, two agent flags, and unknown flags
- [x] [P66-TS02] Test: `classify_sessions` puts sessions with a tab in the target repo (or its worktrees) in tier 1, most repo tabs first, keeps Rex order in tier 2, and drops none; label relevance is ordered by the agent within a tier (decided 2026-11-13: facts in the helper, meaning in the model)
- [x] [P66-TS03] Test: command builder emits the worktree, `rex new` / `rex window new`, and `session.select` jump commands; `--dry-run` writes nothing
- [x] [P66-T01] `scripts/spinoff-plan` helper (stdlib, `uv run --script`)
- [x] [P66-T02] `SKILL.md` for `session-spinoff`
- [x] [P66-T03] Re-carve `session-handoff` description: not for launching a spun-off idea (`session-spinoff`)
- [x] [P66-T04] Plugin metadata (description, keywords, version 0.14.0), `just gen`, docs page, README row (release notes are written by the release run)
- [x] [P66-T06] Release per the repo's flow (`release/next` → PR → merge commit → tag the merge commit) (#103; released in v0.33.0)
- [x] [P66-T05] Dev placement on both tools, `skill-quality` gate against the worktree, `just all`
- [x] [P66-TS04] Gate: skill-quality layers 1–4 pass on the worktree (static and deep, both tools); skill-reviewer findings 1–9 fixed with regression tests
- [x] [P66-TS06] Test: snapshot lists each session's `dirs`; `launch_dir` defaults to the worktree, accepts a subdirectory or a parent, refuses anything else; `check_launch` reports `cwd_ok` / `agent_ok` (requested 2026-11-13: agents check what dir each session runs from)
- [x] [P66-TS07] Test: transcript evidence — paths in a live agent's recent transcript are counted per repo (worktrees collapse via the git common dir); at least 3 hits puts a parent-started tab in tier 1; "label names this repo" is a fact that never sets the tier. Live: tier-1 matches went from 0 to the expected session for smorinlabs-skills, shelf, and lost-sessions, about 3 s per snapshot (requested 2026-11-13 after 12 of 30 tabs were found to start in `~/c` or `~`)
- [x] [P66-TS05] Headless dry-run smoke test (fresh `claude -p`): first run found idea text containing `--version` refused as a flag (fixed: unknown `--word` after idea text starts is idea text; bare `--` ends flags); rerun passed with no side effects

## [x] Project P67: Session close-out verdict for session-recap and session-loose-ends (session 0.14.0 → 0.15.0)

**Purpose:** End `session-recap` and `session-loose-ends` with a clear answer to "is this
session's work done, and should I close it?" — split into the main work versus small items,
with three buckets (done · needs a decision · not done) and a verdict that leans toward
closing once the main work is done.

**Requirements:**
- Verdict scale: ✅ Close this session · 🟡 Main work done — close out N small items? ·
  🔵 Continue. Small items never force 🔵; they turn ✅ into 🟡.
- Every small item gets a disposition: do now, drop, or capture durably (PROJECTS.md, a
  commit, a GitHub issue, or a Linear issue).
- Scope is this session only; handoffs this session wrote count as evidence for closing.
- Additive: each skill keeps all existing content. `session-recap` keeps its `🏁 Close`
  rule unchanged; the new close-out renders after it and names any disagreement.
- Works when each skill is installed individually by a per-skill installer: one source at
  `plugins/session/references/close-verdict.md`, vendored by `harness-kit gen` into each
  skill's `references/_shared/` (the P33 mechanism).

**Out of Scope:** `session-status` (keeps its "no close-or-continue verdict" contract);
`session-handoff`; `session-agent-list`; changing recap's existing Close criterion.

**Coordination:** P66 (`feat/session-spinoff`) edits the same manifests and also bumps
session 0.13.1 → 0.14.0. P67 rebases onto P66 after it merges and bumps the version last.

- [x] [P67-TS01] Contract test: source file defines the three verdicts, three buckets, dispositions, and this-session scope
- [x] [P67-TS02] Recap and loose-ends declare and cite `references/_shared/close-verdict.md`; vendored copies match the source; `session-status` does not cite it
- [x] [P67-TS03] Additive guard: recap's existing `🏁 Close` rule and loose-ends' close-out table text are unchanged
- [x] [P67-TS04] Standalone install: copying only a skill directory resolves every `references/` citation
- [x] [P67-TS05] Manual: a per-skill installer installs `session-recap` alone (scratch project) places `references/_shared/close-verdict.md` (verified 2026-11-13 for both skills from a local `file://` URL in a scratch project; files byte-identical)
- [x] [P67-T01] Write `plugins/session/references/close-verdict.md`
- [x] [P67-T02] Add the close-out section to `session-recap` after `🏁 Close`
- [x] [P67-T03] Add the close-out section to `session-loose-ends` after its close-out table
- [x] [P67-T04] `just gen`; update `docs/skills/session-recap.md` and `docs/skills/session-loose-ends.md`
- [x] [P67-T05] After P66 merged: rebased, bumped session 0.14.0 → 0.15.0, merged as #104; ships in the next `release/next` release

## [x] Project P68: session-status ends with a context-only close verdict (session 0.15.0 → 0.16.0)

**Purpose:** `session-status` ends its ledger with the same close-or-continue verdict as
`session-recap` and `session-loose-ends` (P67), built only from what it already reads — the
plan of record and the conversation — and labeled as such.

**Requirements:**
- Compact form: verdict line, one evidence line ending with its source
  (`from plan + conversation; not checked against git/PR/CI — /session-recap confirms`),
  and for 🟡 the small items by ID. No buckets (the ledger shows done and left), no launch prompts.
- Still probe-free: never checks git, PRs, or CI.
- Uses the shared `references/close-verdict.md`, vendored into `session-status`.
- Only the Contract's "A glance" rule, the See also line, and the docs sentence change
  existing text; everything else is added.

**Out of Scope:** changing `session-recap` or `session-loose-ends` behavior.

- [x] [P68-TS01] Test: `session-status` declares, cites, and carries an identical copy of `close-verdict.md`
- [x] [P68-TS02] Test: status stays probe-free and carries the source label; the shared file defines the compact form
- [x] [P68-T01] Add the compact-form subsection to `plugins/session/references/close-verdict.md`
- [x] [P68-T02] `session-status`: amend the Contract rule and See also; add *The verdict* section and a Red Flags row
- [x] [P68-T03] `just gen`; update `docs/skills/session-status.md`
- [x] [P68-T04] Bump session 0.15.0 → 0.16.0, quality check, PR, merge (#106; ships in the next `release/next` release)

## [x] Project P69: Close-out small items read clearly, each with a recommended answer (session 0.16.0 → 0.17.0)

**Purpose:** a 🟡 close-out names each small item well enough that the reader can answer it without
reconstructing context. The trigger: `session-status` printed "S1 — the second review of the
deletion-design fixes …", which never said which design, why it mattered, or what the choices were.

**Requirements (owner decisions, 2026-11-13):**
- Headline split: `🟡 Main work done` on one line, `Close out N small items, then this session can close`
  on the next; the evidence covers the main work only.
- Every small item, in all three skills (`session-status`, `session-recap`, `session-loose-ends`),
  renders as an indented block after a blank line: an action title; `What` — the exact artifact by name
  plus its current state (including whether anything tracks it); `Why` — the consequence if left;
  `▶` — the recommended answer with a one-clause reason, then the sensible alternatives.
- Fixed answer words instead of per-item letters (owner chose words over the brief's "lettered
  options"): **Do here · Spin off · Capture · Ignore** (`Do now` → `Do here`, `Drop` → `Ignore`,
  `Spin off` added). Ignore always carries its risk. The reply reads e.g. `C1 do here, S1 capture`.
- Spin off counts as closed once the new session is launched (via `/session-spinoff`); offered only as
  a prompt, it stays open.
- `session-status` stays read-only and probe-free: it prints the answers and ends; a reply is a new
  instruction for the session or `/session-loose-ends`.

**Out of Scope:** unrelated session-* changes; the ✅/❓/⬜ bucket lines, which keep naming items by ID.

- [x] [P69-TS01] Test: the source defines the four answers, the item block (`What`/`Why`/`▶`), and the Spin off rule; `Drop`/`Do now` are gone
- [x] [P69-TS02] Test: `session-status`'s verdict section and the source's compact form show the item block; loose-ends offers the four answers
- [x] [P69-T01] Rewrite the 🟡 section, Shape example, Step 2 ID rule, and Compact form in `plugins/session/references/close-verdict.md`
- [x] [P69-T02] Update `session-status`, `session-recap`, and `session-loose-ends` SKILL.md close-out text and their docs pages
- [x] [P69-T03] `just gen`; bump session 0.16.0 → 0.17.0; `just all`; `skill-quality` on all three skills at the worktree path
- [x] [P69-T04] PR, merge with owner approval (#107; ships in the next `release/next` release)

## [x] Project P70: muse-github-setup fixes from the lost-sessions test run (muse-github v0.2.0 → v0.3.0)

**Goal/Requirement**: Fold the T8 lost-sessions gotchas into the skill, and replace the
`MUSE_CI_GITHUB_MEMBERS_TOKEN` PAT with a Members-read GitHub App whose token each
workflow mints. Owner decisions 2026-11-12: App over PAT; Meta key scope chosen by owner.

**Out of Scope**
- Splitting `MUSE_CI_ENABLED` per workflow (G1 proposes it; not decided).

### Tests & Tasks
- [x] [P70-TS01] Both templates mint the members token from `MUSE_CI_MEMBERS_APP_*` via SHA-pinned `actions/create-github-app-token` with `permission-members: read`; App secrets appear only in the mint step
- [x] [P70-T01] Template mint step; security, secrets, and acceptance docs; SKILL.md prerequisites
- [x] [P70-T02] Gotcha-driven doc edits (no-team branch, policies API, single maintainer, test path, dry-run probe, key scope)
- [x] [P70-T03] Pass `just all` and skill-quality, open the PR, merge

## [x] Project P71: muse-github-setup gotchas G11–G14 (muse-github v0.3.0 → v0.4.0)

**Goal/Requirement**: Fix four gaps found installing Muse reviews on `smorinlabs/lost-sessions`
(gotcha log `~/c/prompts/T8-output/muse-skill-gotchas.md`).
- G11: the vendored `muse_ci.py` fails a target's strict `ruff` hooks; exclude it, never edit it.
- G12: re-rendering drops the hand-written CODEOWNERS; the installer writes a marked block.
- G13: CodeQL `py/clear-text-storage-sensitive-data` false positive on the `config.json` write.
- G14: a fresh target worktree needs hook dependencies (`bun install`) before its first commit.

**Out of Scope**
- Editing `smorinlabs/lost-sessions`.
- Personal-account repository support; splitting `MUSE_CI_ENABLED` per workflow.

### Tests & Tasks
- [x] [P71-TS01] `--codeowner` creates `.github/CODEOWNERS`, appends to the existing file GitHub reads (`.github/`, root, `docs/`) without shadowing it, also owns that CODEOWNERS file, is idempotent, and refuses a conflicting or duplicate block, several CODEOWNERS files, or a malformed owner
- [x] [P71-TS02] The prepared CI `config.json` pins `apiKey` to exactly `{env:META_MUSE_CI_API_KEY}`
- [x] [P71-T01] `install.py` requires `--codeowner` or `--no-codeowner` (owner decision 2026-11-13, Q1.A)
- [x] [P71-T02] Rename the helper's `SECRET` constant to `PROVIDER_ENV`. The lost-sessions SARIF traced all four flow paths to that assignment (CodeQL's sensitive-name heuristic). Not proven with CodeQL locally; the next CodeQL run on a re-rendered target confirms it
- [x] [P71-T03] SKILL.md step 4 and acceptance steps 1–2: hook dependencies first (G14), exclude the vendored helper from lint/format hooks (G11), `--codeowner` (G12)
- [x] [P71-T04] Pass `just all`, `gen --check`, and the cross-tool verifier; open the PR; merge after owner approval
- [x] [P71-T05] After merge, update the lost-sessions helper to v0.4.0 in its own reviewed PR, and add the line that owns `.github/CODEOWNERS` itself; confirm CodeQL no longer reports alert #1 (owner decision 2026-11-13, Q4.A)
      Done 2026-11-14: lost-sessions PR #25, merge commit `227f304`; the CodeQL alert #1 instance on `main` is `fixed`

## [x] Project P72: session-spinoff tabs fall back to a shell prompt when the agent exits (session 0.17.0 → 0.17.1)
**Goal/Requirement**: Quitting a spun-off Claude Code, Codex, or Muse agent leaves the Rex tab at a
normal interactive shell prompt instead of closing the tab (owner request 2026-11-14).
- Root cause: `spinoff-plan` launched the agent as the tab's only process (`rex new … -- <agent> <brief>`),
  so the tab ended with the agent. `--keep-open` was tested and rejected: it freezes the output with no shell.
- Fix (owner decision 2026-11-14, Option 1): launch with `--shell=none -- $SHELL -ilc '"$@"; exec "$0" -il' $SHELL <agent> <brief>`.
  The brief stays a separate argument, so no shell quoting touches it.

**Out of Scope**
- Typing the command into a plain shell with `rex send` (Option 2, rejected: quoting and readiness races).
- Non-POSIX login shells (fish); `$SHELL` falls back to `/bin/zsh` when unset.

### Tests & Tasks
- [x] [P72-TS01] Test: both launch forms run the agent through the login shell wrapper with `--shell=none`, brief unchanged as the last argument
- [x] [P72-TS02] Test: the wrapper script runs the agent argv verbatim, then execs the shell
- [x] [P72-T01] Change `build_commands` in `spinoff-plan`; note the behavior in SKILL.md step 8
- [x] [P72-T02] Bump session 0.17.0 → 0.17.1; `just gen`; `just all` (release notes are written at release time, as for P71)
- [x] [P72-T03] Global rule in `smorin-bootstrap` `dotfiles/claude-CLAUDE.md`: agents launched in Rex always fall back to a shell (owner decision 2026-11-14, Q2.b); smorin-bootstrap `04e907f` on `docs/rex-agent-shell-fallback`
- [x] [P72-T04] PR, merge with owner approval (#111, merge commit `1f2d225`; review fix `3f28d06` from a CodeRabbit nitpick)

## [x] Project P73: session-move moves a Rex window between sessions (session 0.17.1 → 0.18.2)
**Goal/Requirement**: Move a running agent conversation from one Rex session to another on the same
computer (owner request 2026-11-14). Rex cannot move a window between sessions, so the skill recreates
it: same agent, same conversation ID, same working directory, same window name, then the old window closes.
- One live copy (owner decision 2026-11-14, D1.a): the destination window runs a waiting `handoff`; the
  old agent's turn ends, the old window closes, the old agent exits, and only then does the handoff exec
  the resume command. Two copies resumed on one ID both append to one transcript.
- One launch recipe: the destination window uses the P72 wrapper
  (`--shell=none -- $SHELL -ilc '"$@"; exec "$0" -il' $SHELL …`); a test holds the literal equal to
  `spinoff-plan`'s `SHELL_FALLBACK`.
- Same computer only: the source pane's `host_id` must equal the Rex server's; otherwise the skill stops
  and says moving across computers is out of scope.
- The destination session is the owner's choice; a missing one is created.

**Out of Scope**
- Windows with more than one pane; windows not running Claude Code, Codex, or Muse.
- Carrying over launch flags (model, permission mode) to the resumed agent.
- Rewriting existing tabs that still close on exit; they keep that behavior until relaunched.

### Tests & Tasks
- [x] [P73-TS01] Test: the wrapper literal equals `spinoff-plan`'s `SHELL_FALLBACK`
- [x] [P73-TS02] Test: refusal rules (other computer, pane count, no agent, unknown conversation, busy or background shell, recent transcript)
- [x] [P73-TS03] Test: destination by label or ID, creation, near matches, ambiguity
- [x] [P73-TS04] Test: launch command keeps name and directory, omits an auto-generated name, same agent resumes the same ID
- [x] [P73-TS05] Test: the handoff never resumes while the old agent is alive, and never resumes unreleased
- [x] [P73-TS06] Test: the result check (same agent, same PID, same conversation ID)
- [x] [P73-TS07] Test: `spinoff-plan` recognises Muse's real process name, `muse-bin-<version>`
- [x] [P73-TS08] Test: a non-Bourne `$SHELL` (fish, tcsh, nushell, unset) never receives the wrapper; `session-move`
      and `spinoff-plan` choose the shell by the same rule
- [x] [P73-TS09] Test: two released handoffs for one source resume once; release and abort exclude each other
- [x] [P73-TS10] Test: the marker directory must be private and owned by the user; a failed window listing is
      not treated as an empty session
- [x] [P73-TS11] Test: a self-move under Codex finds its tab by `CODEX_THREAD_ID`; Rex IDs that name another
      conversation's pane are refused; zero or two matching tabs are refused
- [x] [P73-TS12] Test: Codex and Muse turns end at their own turn-end record (`task_complete` or `turn_aborted`;
      Muse run `terminal`), not at six quiet seconds; a partial last line is not read; only a transcript with no
      turn records falls back to the quiet rule
- [x] [P73-T01] `scripts/session-move` (plan, arm, go, abort, handoff) and `SKILL.md`
- [x] [P73-T02] Live checks of the helper on throwaway conversations, 2026-11-14: Claude Code (move, abort, release
      while busy), Codex, and Muse each resumed the same conversation in a new session with the old window closed.
      Claude Code Remote Control kept the same remote session ID across a move.
      Not run: an agent following `SKILL.md` end to end; a self-move from inside Codex or Muse; the switch of the
      Rex app to the new tab after a self-move.
- [x] [P73-T03] "Not for … (session-move)" clause in `session-spinoff` and `session-handoff`; docs page; README row
- [x] [P73-T04] Bump session 0.17.1 → 0.18.0; `just gen`; `just all`
- [x] [P73-T05] `lost-sessions` Rex launcher uses the same wrapper and the same shell guard: smorinlabs/lost-sessions PR #26 (`5cd47aa`, `8e31a91`), merged as `be395e2`
- [x] [P73-T06] Codex global instructions carry the same Rex rule as Claude Code's: smorin/smorin-bootstrap PR #80 (`bdd16b3`), merged as `e8da613`
- [x] [P73-T07] PR #113, merge with owner approval; then re-point the dev placements at the main checkout (merged as `d5d9573`; both placements re-pointed)
- [x] [P73-T08] `session-spinoff`'s `verify-launch --agent muse` accepts a real Muse launch. Found during P73-T02:
      Muse's launcher execs `muse-bin-<version>`, which `detect_agent` compared against the bare name `muse`,
      so a successful launch reported `agent_ok: false`.
- [x] [P73-T09] The launch wrapper runs under a Bourne-family shell (owner decision 2026-11-14, option B). Review of
      smorinlabs/lost-sessions PR #26 found, and a run under `/bin/tcsh` confirmed, that a non-Bourne `$SHELL`
      rejects `'"$@"; exec "$0" -il'` before the agent starts. `session-move` and `spinoff-plan` now use `$SHELL`
      only when it is zsh, bash, sh, dash, or ksh, and `/bin/zsh` otherwise. The wrapper text is unchanged.
      The same guard goes into `lost-sessions` under P73-T05.
- [x] [P73-T10] Five review findings on PR #113, all confirmed against the code and fixed: (1) two moves armed for
      one source could both resume, now one `O_EXCL` claim per source window before the exec; (2) `abort` after
      `go` could close the destination mid-move, now `go` renames and `abort` deletes the one `.armed` marker;
      (3) the marker directory is checked for owner and mode; (4) a failed window listing no longer counts as an
      empty session, so cleanup cannot kill a session it could not inspect; (5) `SKILL.md` reruns `plan` when
      the user picks a near-match session.
- [x] [P73-T11] Self-move test with agents following `SKILL.md`, 2026-11-14, sessions `test-source` and
      `test-destination`. Claude Code (Haiku) passed: old tab closed, same conversation resumed with its history,
      `/exit` left a shell. Codex failed: its commands inherit `REX_SESSION`/`REX_BLOCK` from Codex's shared
      app-server, so `plan` looked for a closed pane. Muse moved but its turn was cut off: Muse's transcript stays
      unchanged for 10-24 s while it reviews its answer, so the six-second rule fired mid-turn and Muse recorded
      the turn as `orphaned_by_process_loss`.
- [x] [P73-T12] Fix both (owner decision 2026-11-14, option A): under Codex, `plan` finds the tab by
      `CODEX_THREAD_ID`; any self-move whose Rex pane runs a different conversation than the caller's
      (`CODEX_THREAD_ID` or `CLAUDE_CODE_SESSION_ID`) is refused; the handoff and the busy check read each agent's
      turn-end record. Bump session 0.18.0 → 0.18.1.
- [x] [P73-T13] Rerun the Codex and Muse self-moves on the fixed helper after merge and relink (#116 merged as `bf11243`).
      Both passed: each found its own tab, the old tab closed only after the turn-end record, the same
      conversation resumed with its history and no interrupted turn, and quitting left a shell prompt.
- [x] [P73-T14] Release per the repo's flow (`release/next` → PR → merge commit → tag the merge commit) (released in v0.34.0)
- [x] [P73-TS13] Test: the nearest agent ancestor names the caller (not an inherited variable); only a `resume <id>`
      argument breaks a directory tie; a transcript that cannot be read, or was replaced, never reads as a finished turn
- [x] [P73-T15] Three findings from an independent Codex review of #116 (owner request 2026-11-14, O5), all
      reproduced and fixed: (1) `caller_identity` preferred an inherited `CODEX_THREAD_ID`, so a Claude Code agent
      started under Codex would pick its parent's tab; (2) any command-line word matching the conversation ID broke a
      directory tie; (3) `TurnReader` returned a cached "ended" after a failed read and kept its offset across a
      replaced file. Review of #118 added four more, also fixed: the file identity is saved only with a successful
      read; a failed read counts as busy, never the quiet rule; only the `resume <id>` subcommand counts; a Codex
      caller without `CODEX_THREAD_ID` is refused. Known limit: inside Codex's sandbox `ps` reports no ancestry, so
      the variables decide. Bump session 0.18.1 → 0.18.2.
- [x] [P73-T16] Release session 0.18.2 (released in v0.35.0)

## [x] Project P74: Muse reviews and audit triage through the official Claude Code Action (muse-github 0.6.0)
**Goal**: Replace the deprecated OpenCode GitHub Action in `muse-github-setup`
with the official Anthropic Action while preserving Meta Muse routing. Add inline
findings, member-triggered PR follow-ups, verified inline replies, reusable summaries,
and guarded optional fix PRs. Validate the skill before a live pilot, then migrate
eligible organization repositories in small verified batches.

### Tests & Tasks
- [x] [P74-T01] Inspect pinned upstream Action, gateway configuration, runtime/tool behavior, and installed consumers.
- [x] [P74-T02] Implement installer migration, trusted workflows/runtime, broad read-only tools, and regression tests.
- [x] [P74-T03] Refresh skill instructions, security/acceptance/provenance/secrets references, docs page, README row, plugin version, and manifests.
- [x] [P74-T04] Validate local behavior, workflow syntax, skill loading, and independent implementation review; resolve findings before the pilot.
- [x] [P74-T05] Land the upgraded skill through a PR and refresh its existing installed placement (0.5.0 in #119, final implementation 0.5.3 in #122).
- [x] [P74-T08] Repair late pilot review findings and validate managed-version updates (#120; consumer smorinlabs/lost-sessions#32).
- [x] [P74-T09] Add sanitized read-only tool execution counts and repair turn-budget exhaustion (#121; consumer smorinlabs/lost-sessions#35).
- [x] [P74-T10] Repair duplicate inline replies and missing final publication, document native WebSearch incompatibility, and repeat affected pilot checks (#122; consumer smorinlabs/lost-sessions#36).
- [x] [P74-T06] Prove automatic review, inline finding, top-level and inline follow-ups, progress/summary reuse, updates, and guarded failures on the live pilot (smorinlabs/lost-sessions#34, closed unmerged).
- [x] [P74-T07] Migrate the remaining eligible repository in a batch of one and verify review plus inline follow-up (smorinlabs/bitrot-sanitation-skill#5; test #6 closed unmerged).

### Review validation, version 0.5.3
Version 0.5.3 landed in #122 and its installed source placement was verified.
The source CI suite passed 1,587 tests with 2 skips; the focused Muse suite passed
286 tests. All three workflow templates passed actionlint, and Claude Code,
Codex, and Muse deep skill loads passed. Two known static metadata warnings remain.

Both identified consumers are installed, activated, and live-verified. The
final inventory refreshed all 60 accessible default-branch heads and covered
239 workflow files, with no deprecated Action references remaining. Three manual
OpenCode CLI wrappers were initially excluded; the authorized continuation below
now includes all three. Existing model choices,
credential scope, unrelated configuration, and separate repository work were preserved.

[Validation evidence](docs/skills/muse-github-setup-validation.md) records exact
commits, runs, comments, failures, repairs, review-service availability, and rollback.
WebFetch worked; native WebSearch remains permitted but Meta rejects the runtime's
`max_uses` field. Read-only tools remain available; code edits require the separate
optional fix workflow, which was not enabled on either migrated consumer.

### Audit-triage continuation

The migration also includes existing Muse documentation audit jobs using
`opencode run`. The previous completion statement covered direct Action reviews
only. All three audit-triage installations are now migrated and verified within
their existing activation state. The live pilot passed before the remaining
consumers were migrated incrementally; the inactive consumer remains inactive.

- [x] [P74-T11] Implement a separate audit-triage installer path and shared trusted runtime/workflow; preserve read-only review behavior and existing documentation repair scope.
- [x] [P74-T12] Validate installer preservation/idempotence, runtime permissions, prepublication path checks, workflow lint, manifests, skill loading, and independent review.
- [x] [P74-T13] Land/install 0.6.0 in #124 and prove one bounded live audit-repair pilot (lost-sessions run 43745671254; generated PR #38 closed unmerged; temporary harness removed in #39).
- [x] [P74-T14] Migrate the remaining audit consumers incrementally; verify the real no-documentation-failure skip in py-launch-blueprint#608 and preserved inactivity in the private consumer. Exact private evidence remains in the private rollout ledger.


## [x] Project P75: Persistent project and session maps (session 0.19.0)

**Goal**: Turn a one-off HTML session inventory into a public `session-map` skill
that preserves evidence and user corrections, refreshes changed work, and renders
the saved map without collecting the inventory again. Implementation and local
validation are complete; GitHub review and delivery are tracked by the feature PR.

Design: [session-map design](docs/plans/2026-11-15-session-map-design.md).
Usage: [session-map](docs/skills/session-map.md).

### Tests & Tasks

- [x] [P75-T01] Versioned saved state, stable session/project identities, source coverage, generation-bound assessments, user annotations, and atomic file replacement.
- [x] [P75-T02] Native metadata cache in the shared collector; liveness remains independently refreshed.
- [x] [P75-T03] Read-only Rex, named Herdr, native conversation, Agent Deck registry, Git worktree, and project-plan adapters.
- [x] [P75-T04] Full, update, scoped update, render, assessment, annotation, and explicit prototype-import commands.
- [x] [P75-T05] Standalone HTML with project/session navigation, phases, counts, owners, closure review, history, changes, source coverage, and copyable commands.
- [x] [P75-T06] Skill instructions, public documentation, adjacent trigger boundary, session 0.19.0 metadata, and generated manifests.
- [x] [P75-TS01] Snapshot/assessment, failure-retention, task-counting, source-cache, import, and render-only regression tests.
- [x] [P75-TS02] Synthetic full → assess → annotate → changed update → unchanged update → offline render; unchanged metadata/plan parse counts are zero.
- [x] [P75-TS03] Private live full/update smoke, DOM routes/search/copy/export checks, and headless browser layout inspection.
- [x] [P75-TS04] Repository checks: 1,692 tests passed, 4 platform skips; generator and naming checks passed. Claude Code and Codex deep-load checks passed.

Runtime support is macOS/Linux with Python 3.11+. Agent Deck entries remain
registry observations unless exact native identity supplies corroboration.
Remote PR evidence is an explicit agent assessment input, not an automatic
network scan. Private inventories and captures are not included in this repo.


## [x] Project P76: session-spinoff Rex kickoff monitoring and blocker clearing (session 0.19.1 → 0.20.0)

**Goal**: Have the parent session monitor spun-off Claude Code, Codex, Muse, and
Antigravity (`agy`) panes through Rex for 5–10 minutes after launch so fresh
worktrees do not stall on early workspace trust or permission prompts, clearing
kickoff blockers by default and surfacing them instead when `--monitor-only` is
passed.

### Tests & Tasks

- [x] [P76-T01] Add `--monitor-only` flag and deterministic read-only `watch` verb (`classify_screen` + `watch_pane`) to `scripts/spinoff-plan`.
- [x] [P76-T02] Update `session-spinoff` `SKILL.md` with the 5–10 minute Rex kickoff monitoring loop, prompt-inspection approval boundary, and Red Flags.
- [x] [P76-T03] Refresh `docs/skills/session-spinoff.md`, `README.md`, and `plugins/session/plugin.meta.toml` (`0.19.1` → `0.20.0`), and regenerate manifests (`just gen`).
- [x] [P76-TS01] Unit tests in `tests/test_session_spinoff.py` covering `--monitor-only`, trust/permission/auth screen classification across all four agents, stale-scrollback ignoring, and deterministic `watch_pane` state transitions.
- [x] [P76-TS02] Repository checks: 1,755 tests passed, 4 platform skips; generator and naming checks passed. Claude Code and Codex deep-load checks and headless dry-run E2E smoke tests passed.


## [x] Project P77: session-spinoff optional --yolo and --trust flags (session 0.20.0 → 0.21.0)

**Goal**: Add optional `--yolo` (full permission+sandbox bypass across all four
agents, implying `--trust`) and `--trust` (session-scoped CLI folder trust
where supported) to `session-spinoff`, strictly opt-in and never mutating
global agent config files.

### Tests & Tasks

- [x] [P77-T01] Add `--yolo` (implying `--trust`) and `--trust` to `scripts/spinoff-plan` argument parsing and `build_commands` across `claude`, `codex`, `muse`, and `agy` (`codex -c`, `muse --trust-workspace`/`--yolo`, `agy --settings`, plus `cli_trust_applied`/`cli_trust_note` metadata for `claude`).
- [x] [P77-T02] Update `session-spinoff` `SKILL.md` (`argument-hint`, contract, per-agent flag table, receipt format, and Red Flags) while keeping step 9 Rex kickoff watching active.
- [x] [P77-T03] Refresh `docs/skills/session-spinoff.md`, `README.md`, and `plugins/session/plugin.meta.toml` (`0.20.0` → `0.21.0`), and regenerate manifests (`just gen`).
- [x] [P77-TS01] Unit tests in `tests/test_session_spinoff.py` covering `--yolo` / `--trust` parsing, bare `--` escaping, all four agents' argv generation, multi-dir trust (`launch_dir` ≠ `worktree`), path escaping, invalid types, and CLI round-trip.
- [x] [P77-TS02] Live PTY verification of `agy --settings '{"trustedWorkspaces":[...]}'` and `codex -c 'projects={"<dir>"={trust_level="trusted"}}'` on fresh git dirs (including dotted paths) plus `claude --dangerously-skip-permissions --settings '{"sandbox":{"enabled":false}}'`; repository checks (`1,771 passed, 4 skipped`, `just gen-check`, `just check-names`); deep cross-harness skill verification passed across Claude Code, Codex, Muse, and Antigravity; headless dry-run E2E smoke tests passed on Claude Code (`--codex --yolo`) and Codex (`--agy --trust`).


## [x] Project P78: Add borg1 support across plugins/session (session 0.21.0 → 0.22.0)

**Goal**: Add first-class `borg1` support across the `session` plugin — launching
via `session-spinoff` (`--borg1`, `--trust`, `--yolo`), discovering sessions and
live processes via `session-agent-list` (`session-inventory` `0.4.0`) and
`session-map`, relocating running `borg1` tabs via `session-move`, and digesting
`borg1` JSONL transcripts via `session-recap` and `session-handoff`.

### Tests & Tasks

- [x] [P78-T01] Extend `session-spinoff` (`scripts/spinoff-plan` + `SKILL.md` + `docs/skills/session-spinoff.md`) with `--borg1` (`borg1 -i`, `--trust`, `--dangerously-skip-permissions`).
- [x] [P78-T02] Extend `session-agent-list` (`scripts/session-inventory` `0.4.0`, `SKILL.md`, `references/format-spec.md`, `docs/session-inventory-cli.md`, `docs/skills/session-agent-list.md`) with `scan_borg1` (v1–v5 JSONL metadata + incremental cache, `/rename` `resume_by_name`, fork/rewind lineage, `~/.borg1/run/<pid>.json` and `--resume` liveness).
- [x] [P78-T03] Extend `session-move`, `session-recap` (`transcript_digest.py`), `session-handoff`, and `session-map` (`collect.py` + `migrate.py`) with `borg1` identity, turn-end detection, transcript parsing, and docs.
- [x] [P78-T04] Bump `plugins/session/plugin.meta.toml` (`0.21.0` → `0.22.0`), update `README.md` and `docs/skills/session-*.md`, and regenerate manifests (`just gen`).
- [x] [P78-TS01] Add unit and cache tests for `borg1` across `test_session_spinoff.py`, `test_session_move.py`, `test_session_inventory.py`, `test_session_inventory_cache.py`, `test_transcript_digest.py`, and `test_session_map.py`.
- [x] [P78-TS02] Repository checks (`1,784 passed, 4 skipped`, `just gen-check`, `just check-names`) and deep cross-harness skill verification across Claude Code, Codex, Muse, Antigravity, and `borg1` (`0` errors; `borg1 2.2.0` static + deep passed with `0` findings across all 8 session skills).


## [x] Project P79: Add session-chain skill to plugins/session (session 0.22.0 → 0.23.0)

**Goal**: Add `session-chain` to `plugins/session` for creating, running,
monitoring, pausing, resuming, and closing out multi-link serial chains of
coding-agent sessions in Rex, backed by a deterministic stdlib Python ≥ 3.12
controller (`scripts/chain-ctl`), lean external state, startup-barrier
launches, verifiable check and merge receipts, cross-model read-only review
fallbacks, deferred worktree pruning, and verified single-pane tab closeout.

### Tests & Tasks

- [x] [P79-T01] Author `plugins/session/skills/session-chain/` (`SKILL.md`, `scripts/chain-ctl`, `references/cli-interface.md`, `references/link-protocols.md`, `references/watchdog-and-recovery.md`, `templates/CHAIN.md.tmpl`, `templates/link-brief.md.tmpl`).
- [x] [P79-T02] Tighten neighbor trigger boundaries (`session-spinoff`, `session-handoff`), bump `plugins/session/plugin.meta.toml` (`0.22.0` → `0.23.0`), update `plugins/session/CONFORMANCE.md`, `README.md`, and `docs/skills/session-chain.md`, and regenerate manifests (`just gen`).
- [x] [P79-TS01] Comprehensive isolated offline + contract-faithful Rex regression suite in `tests/test_session_chain.py` (`48 passed`, synthetic fixtures only, plus live 7-step E2E smoke test through local Rex `0.1.0-preview.14`).
- [x] [P79-TS02] Repository checks (`1,832 passed, 4 skipped`, `just gen-check`, `just check-names`, `claude plugin validate .`, static privacy/placeholder scans), deep cross-harness verification across Claude Code, Codex, Muse, and Antigravity (`0` errors, `0` deep findings), headless Codex `--dry-run` E2E smoke test (`preview_first_link: P01`, zero writes), and two cross-model adversarial reviews (Design Review #1 + Post-Build Review #2, all Critical/Important findings resolved and `APPROVE`d).

## [x] Project P80: Add session-observe skill to plugins/session (session 0.23.0 → 0.24.0)

**Goal**: Add `session-observe` to `plugins/session` for continuously observing
running coding-agent panes in Rex (defaulting to all sibling windows in the
current Rex session, with subset, `--all`, and `--discover-pending` options),
unblocking routine permission prompts and obvious defaults through an
`O1`–`O6` fail-closed Python helper (`scripts/session-observe`) with hybrid
approval policy (Option 1 for shell commands, Option 2 conversation-scoped for
narrow bookkeeping tools; opt-in verified PR/merge approvals), printing exact
session/window/command/selection receipts on every approval and objective
completion evidence on every finished window, and automatically stopping once
all watched work is verified complete and cleaned up.

### Tests & Tasks

- [x] [P80-T01] Author `plugins/session/skills/session-observe/` (`SKILL.md`, `references/accuracy-guarantees.md`, `references/prompt-patterns.md`, `scripts/session-observe`, `scripts/session_observe/{cli,rex_io,prompts,approve,done,wait}.py`).
- [x] [P80-T02] Update `plugins/session/plugin.meta.toml` (`0.23.0` → `0.24.0`), `plugins/session/CONFORMANCE.md`, `README.md`, and `docs/skills/session-observe.md`, and regenerate manifests (`just gen`).
- [x] [P80-TS01] Isolated offline unit & contract suite in `tests/test_session_observe.py` (`26` tests covering CLI contract, `O1` pre-send fingerprint/cursor lock, `O2` hybrid/option1/option2/merge/destructive policies, `O3` fail-closed completion gate, `O4` CWD hazard & self-isolation, `O5` degraded-probe honesty, `O6` receipts & `kqueue` wait) plus live read-only smoke verification against local Rex.
- [x] [P80-TS02] Full repository `just ci-local` (`gen-check`, `1,859 passed, 4 skipped` in `pytest`, `claude plugin validate .`, `static-checks`), authoring reference-hygiene self-check + standalone destination copy test, dev placements across Claude Code and Codex, cross-tool verification (`claude-code` static + deep `0` findings; `codex` static `0` errors; `agy plugin validate` `10 skills`, `0` warnings on `session-observe`), and headless fresh-session read-only E2E smoke tests on both Claude Code (`resolve` + `scan --monitor-only` across 7 live Rex tabs, zero keys sent) and Codex 0.178.0 (`SKILL.md` + `scripts/session-observe --version` & `scan --help`). Post-merge plan: fast-forward main, repoint dev symlinks, and ship via `skill-harness-release`.


## [x] Project P81: Add session-sweep skill to plugins/session (session 0.24.0 → 0.25.0)

**Goal**: Add `session-sweep` to `plugins/session` for auditing all open Rex
sessions, windows, and hosted coding-agent panes into verified, globally
numbered 6-bucket action tables and executing user-selected closes, cleanups,
or merges by number — powered by a deterministic read-only stdlib Python
collector (`scripts/session-sweep`), lightweight repo-clustered semantic-only
subagents that never duplicate git/GitHub/`brot` probes, and six hard
fail-closed accuracy guarantees (`G1`–`G6`).

### Tests & Tasks

- [x] [P81-T01] Author `plugins/session/skills/session-sweep/` (`SKILL.md`, `references/accuracy-guarantees.md`, `references/subagent-brief.md`, `references/execution-actions.md`, `scripts/session-sweep`, `scripts/session_sweep/{collect,verify,fresh,cli}.py`).
- [x] [P81-T02] Carve neighbor trigger boundaries (`session-agent-list`, `session-map`, `session-loose-ends` + their `docs/skills/` pages, plus cross-link to `session-observe`), write `docs/skills/session-sweep.md`, update `plugins/session/plugin.meta.toml` (`0.24.0` → `0.25.0`), `plugins/session/CONFORMANCE.md` (§4), and `README.md`, and regenerate manifests (`just gen`).
- [x] [P81-TS01] Isolated offline unit & contract suite in `tests/test_session_sweep.py` (`18` tests covering CLI contract, Tier-0 rules, repo clustering, accuracy guarantees `G1`–`G6`, freshness drift detection, and `.patch` backup creation) plus live read-only smoke test against local Rex (`19` sessions, `38` windows, `15/15` GraphQL repos, `86` `brot.db` records).
- [x] [P81-TS02] Full repository `just ci-local` (`gen-check`, `pytest`, `claude plugin validate .`, `static-checks`), authoring reference-hygiene self-check, dev placements across Claude Code and Codex, and `skill-quality` gate on `session-sweep` plus all 3 touched neighbors.


## [x] Project P82: Add feature-harness plugin and project-harness feature integration (feature-harness 0.1.0, project-harness 0.3.0 → 0.4.0)

**Goal**: Add a sibling `feature-harness` plugin for tracking a product's living
functional contract (`FEATURES.md` + `features/F<NN>-<slug>.md`) focused on
what users can do and why (user stories, behavioral guarantees, deprecations,
sunsets, and durable per-story retirement without internal implementation
details), with minimal required fields plus explicit per-feature and per-repo
opt-out markers, and update `project-harness` to reference and use features
opportunistically via schema-gated plain-text typed IDs.

### Tests & Tasks

- [x] [P82-T01] Author `plugins/feature-harness/` (`plugin.meta.toml`, templates, `feature-researcher`, `_conventions.md`, `_bootstrap.md`, `feature-catalog`, `feature-add`, `feature-refine`, `feature-audit` + deterministic stdlib `validate_features.py`, and positive/negative trigger evals).
- [x] [P82-T02] Update `plugins/project-harness/` (`0.3.0` → `0.4.0`) with schema-gated plain-text `**Features:**` references in slot 10 (`references-block.md`, `project-refine`, `project-next`, `project-audit`, `project-auditor`, `using-project-harness`, `bootstrap.md`, and templates).
- [x] [P82-T03] Add per-skill docs (`docs/skills/feature-*.md`), refresh `docs/skills/project-*.md`, update `README.md`, and regenerate platform manifests (`just gen`).
- [x] [P82-TS01] Add `tests/test_feature_harness.py` covering minimal contracts, per-feature `Not applicable`/`N/A` and repo-level `unused_fields` opt-outs, orthogonal lifecycle states, splits/merges/cycles, partial story retirement, decoupled project completion, schema gating, branch ID collisions, template destination hygiene, and `session-map` non-regression.
- [x] [P82-TS02] Repository checks (`just ci-local`, `just check-names`, `agy plugin validate`), deep cross-harness load verification across Claude Code, Codex, Muse, Antigravity, and `borg1`, and headless Codex E2E smoke test.


## [x] Project P83: Hand brot-tracked cleanup to brot in pr-merge-flow and session-loose-ends (repo-hygiene 0.18.1 → 0.19.0, session 0.25.0 → 0.26.0)

**Goal**: When `brot` is installed, worktrees, branches, and PRs that brot
tracks are cleaned through `brot object clean` (and merged PR objects through
`brot reconcile --open-only`), never through raw `git worktree remove`,
`git branch -d`, `git push origin --delete`, or `gh pr close`. Without brot,
and for untracked items, behavior is unchanged. Source: the brot Level 2
retrospective audit (`smorinlabs/bitrot-sanitation-skill`
`evals/level2/retrospective-audit-report.md`), root causes 1 (`pr-merge-flow`
§9 raw-delete takeover, 80 misses, 42.6%) and 5 (`session-loose-ends`
routing, 1 miss), recommendation 2.

**Out of Scope**
- Any skill description (the brot skill's description is changed separately).
- brot itself and its `[guard]` config.
- Releasing.

### Tests & Tasks

- [x] [P83-TS01] Add eight acceptance traces to `pr-merge-flow/references/validation-scenarios.md`: tracked worktree plus dependent branch, brot absent or item untracked, tracked local branch with untracked remote branch, orphan versus live owner, unknown tracking (failed status or same-name worktree at a different resolved path), refusal or changed plan at the pre-execution re-run, still-active PR or deleted-branch object via reconcile, and an already quarantined or cleaned item.
- [x] [P83-T01] `pr-merge-flow` §9: read-only `brot status --repo <repo> -o json` lookup with same-kind locator matching (realpath for paths, ref name for branches, local and remote never crossed), one route per item (untracked, already clean, reconcile, tracked, tracking unknown → blocked), a `K401`/`orphaned` ownership table, adoption only on a per-ID selection, `brot reconcile --open-only` (adopt-first for orphans, empty change set reported as a no-op) and `brot sweep` treated as broad commands, a pre-execution dry-run re-run, a no-force refusal rule, a Red Flags row, and a See also entry. Step 7's `delete-branch` preference is handled in P83-T04.
- [x] [P83-T02] `session-loose-ends`: brot-tracking probe nested under step 1's working state, brot routing in step 2 with the same ownership table, a reconcile release condition, the `-d`/`-D` guidance scoped to untracked branches while the `origin/<default>` ancestry check still applies, the brot-orphan exception to the keep-other-sessions rule, brot execution and verification in step 5, two Red Flags rows, and a See also entry.
- [x] [P83-T03] Refresh `docs/skills/pr-merge-flow.md` and `docs/skills/session-loose-ends.md`, bump both plugins, and regenerate manifests (`just gen`).
- [x] [P83-TS02] Repository checks (`just all`: 1950 passed, 4 skipped; `just static-checks`), cross-tool static load verification on Claude Code and Codex for both skills, and a `skill-quality` gate pointed at the worktree paths with an independent `skill-reviewer` pass. Its findings were applied; the step 7 `delete-branch` finding was resolved by the owner's decision in P83-T04.
- [x] [P83-T04] Owner decision (2026-12-20): step 7 defers a `delete-branch` preference to step 9 when brot tracks the PR's local branch, its remote branch, or its worktree, or their tracking is unknown, so `gh pr merge --delete-branch` never deletes them with `git worktree remove` and `git branch -D` outside brot. In step 9, the preference selects the C items for that branch, its worktree, and its remote branch; adopting an orphan still needs its own selection.
- [x] [P83-T05] Owner decision (2026-12-20): "never force" is the default, not a ban. Both skills run `brot object clean <obj> --force-agent --override <key> --reason "<the user's request>"` when the user explicitly asks to override a named refusal on a named item; never-overridable keys stay blockers, and `--mode hard` and raw Git deletes stay off.
- [x] [P83-T06] Both skills show every gitignored path a tracked clean's dry-run plan lists (its `ignored` list), with any summary brot gives, under a warning in the item's entry, and say whether brot archives it. The configurable brot-side handling (stateful files archived locally then deleted by default, nested repos `delete-clean` by default, same rule in `sweep` and `status`) is a separate brot change.
- [x] [P83-TS03] Add three acceptance traces: a user-requested override of a named refusal, a `delete-branch` preference deferred to step 9 for tracked items, and gitignored content listed under a warning.
- [x] [P83-T07] PR review fixes (cycle 1): `session-loose-ends` offers an orphan's reconcile row with adoption as its first step and checks the change set after adoption; one shared reconcile row (or C item) names every object one reconcile run touches; the pre-execution re-run uses the item's own dry run (`brot reconcile --open-only --dry-run` for reconcile items); a user-requested override is previewed with `--dry-run` before it runs; step 7's guard also covers a tracked remote branch.

## [~] Project P84: Make session-chain sturdier and less rigid (session 0.26.0 → 0.28.0)

**Goal**: A chain no longer stops for reasons that need no decision, and review
effort matches what the worker wrote. Source: a chain that filled the disk
because finished agents never exit, so `prune` removed nothing, then stayed
blocked for more than 29 hours. Owner decision (2026-12-22): fix the mechanical
faults first (phase 1), then pilot looser review rules on one link (phase 2).

**Out of Scope**
- Raising review round caps (except the one merge round in T08), worker self-unblock, or automatic review clearance.
- Any gate on removing a whole worktree.
- `pr-merge-flow` changes (separate owner decision, still open).
- Releasing.

### Tests & Tasks

Phase 1: mechanical fixes

- [x] [P84-TS01] Add `tests/test_session_chain_sturdiness.py`: reclaim with a live agent, refusal after any change to the worktree, low disk on `next` and `resume`, working recovery commands, renames, split patches, and reviewer login checks.
- [x] [P84-T01] `prune` deletes `target/` from finished, merged links whose agent is still open, after the same identity, commit, lock, and cleanliness checks as worktree removal.
- [x] [P84-T02] `next` and `resume` check free space (`min_free_disk_gib`), reclaim when low, then refuse and leave the link `todo`.
- [x] [P84-T03] `environment` blocker code, printed recovery commands on `block` and `status`, and repeated block alerts at growing gaps.
- [x] [P84-T04] Rename-aware review diffs, oversized patches split into parts, and one consistent coverage rule.
- [x] [P84-T05] Reviewer login check at each launch.
- [x] [P84-T06] Skill references, templates, `docs/skills/session-chain.md`, conformance record, plugin version, and generated manifests.
- [x] [P84-TS02] Repository checks and adversarial review by Codex and Claude before merge.

Phase 2: judgment pilot on one link

- [x] [P84-T11] `review_rules` switch per link (`standard` by default), so the phase 2 rules reach only the pilot link.
- [x] [P84-TS04] Add `tests/test_session_chain_judgment.py`, including that no pilot rule clears a commit without a PASS on it.
- [x] [P84-T07] Core-purpose test before fixing a finding, with a warning when owner pre-approvals contradict it.
- [x] [P84-T08] After merging the default branch, review authored commits plus the conflict resolution, with one bounded round beyond the cap.
- [x] [P84-T09] Size signals no longer trigger the early stop; decision blocks ask every question at once.
- [x] [P84-T10] Malformed reviewer replies and one same-reviewer re-judgment of an unchanged commit (preventive; not seen in the source run).
- [ ] [P84-TS03] Pilot on one link and record the result before wider use.

## [~] Project P85: Clean up finished session-chain links automatically (session 0.28.0 → 0.29.0)

**Goal**: Once a later link has started, the chain ends each finished link's
idle agent, removes its worktree and branch, and closes its tab. Source: five
merged links whose agents never exited had to be cleaned up by hand. Owner
decision (2026-12-27): everything automatic, on by default for new chains, with
a setting to turn it off.

**Out of Scope**
- Turning it on for chains that already exist.
- Running `senv` before launching `muse` or `borg1` workers (separate owner decision; added in P87).
- Cleanup when the caller runs in Codex, which cannot identify its own tab.

### Tests & Tasks

- [x] [P85-TS01] Add `tests/test_session_chain_cleanup.py`: the whole sweep, a draft put back exactly, busy, menu, split, and reused tabs, unsaved work, unsaved history, policy off, and closeout.
- [x] [P85-T01] End a finished idle agent through `/exit`, submitted only when the input box holds exactly that text.
- [x] [P85-T02] Save the tab history before the exit and again after it, then close the tab.
- [x] [P85-T03] `cleanup_finished` policy, `--keep-finished`, and a second `prune` before `complete`.
- [x] [P85-T04] Treat listed tool caches such as `__pycache__` as disposable at any depth.
- [x] [P85-T05] Skill references, templates, `docs/skills/session-chain.md`, conformance record, plugin version, and generated manifests.
- [x] [P85-TS02] Run a throwaway chain on real Rex with an idle agent, one holding a draft, and a busy one.
- [x] [P85-TS03] Repository checks, three adversarial Codex reviews with their findings fixed or recorded as known limits, and draft and exit checks on live `claude`, `codex`, `agy`, `muse`, and `borg1`.
- [ ] [P85-TS04] Merge, then watch the first real chain that uses cleanup.


## [x] Project P86: Ask about launch permissions in session-spinoff (session 0.29.0 → 0.30.0)

Ask about permissions alongside the Rex session, agent and launch directory.
An explicit choice skips the permissions question. Startup monitoring remains
independent of the chosen mode.

### Tests & Tasks

- [x] [P86-T01] Offer Standard (`--no-yolo`), Trust workspace (`--trust`) and YOLO (`--yolo`). Recommend Standard and require explicit consent for trust or bypass.
- [x] [P86-T02] Distinguish an unanswered question from Standard in `spinoff-plan`. Reject conflicting flags and unresolved modes. Preserve existing per-agent commands and plans that use boolean fields.
- [x] [P86-T03] Report the selected mode in dry runs and launch receipts. Update the skill guide, README and generated plugin manifests.
- [x] [P86-TS01] Test the four questions, flag combinations, literal flags after `--`, and command generation for all three modes across all five agents.


## [~] Project P87: Run a command before each session-chain agent (session 0.30.0 → 0.31.0)

**Goal**: A chain can run any command in the worker's shell before the agent
starts, so that agents such as `borg1` get the API keys they need. Owner
request (2026-12-27): run `senv` first, but support arbitrary commands.

**Out of Scope**
- Adding or changing the command on a chain that already exists.
- A different command for each link.
- The same option in `session-spinoff` and `session-move`.

### Tests & Tasks

- [x] [P87-TS01] Add `tests/test_session_chain_pre_command.py`: aliases, failure, `exit` inside the command, hidden output, kept folder and arguments, authorisation, trial run, and reviewer environment.
- [x] [P87-T01] `execution.pre_command` and `init --pre-command`, tried once before the chain is created.
- [x] [P87-T02] Run it after the release barrier in a subshell shared with the agent, and report a failure separately from an agent crash.
- [x] [P87-T03] Carry the names of the variables it sets in the worker's environment, and remove them from reviews and reviewer login checks.
- [x] [P87-T04] Skill guide, references, template, `docs/skills/session-chain.md`, conformance record, plugin version, and generated manifests.
- [x] [P87-TS02] Run a throwaway chain on real Rex, with success, failure, and cleanup.
- [x] [P87-TS03] Repository checks and adversarial Codex reviews, with their findings fixed or judged too unusual to handle.
- [ ] [P87-TS04] Merge, then use it on the next `borg1` chain.

---

## [x] Project P88: Add narrated video explainers to the explain plugin (0.3.3 → 0.4.0)

**Goal** — Help an agent choose a visual demonstration from a viewer's question,
keep evidence tied to the story, and inspect a rendered explanation.

### Tests & Tasks

- [x] [P88-T01] Add `video-explain` with separate guidance for selecting a view and producing a video.
- [x] [P88-T02] Add the optional cue checker, subtitle writer and timed review frames.
- [x] [P88-T03] Document the skill, update plugin metadata and regenerate manifests.
- [x] [P88-TS01] Test the copied skill, malformed cue sheets and real media in `tests/test_video_explain.py`.
- [x] [P88-TS02] Compare plans with and without the skill on three briefs. Repeat the decision case after revising the guidance.
- [x] [P88-TS03] Inspect silent previews of a comparative explanation and a measurement demonstration.
- [x] [P88-TS04] Review two narrated exports for pronunciation, pacing and synchronization. Test missing speech and delayed playback on copies.
- [x] [P88-T04] Add a shared Kokoro store, offline checks, voice samples and project pronunciation overrides.
- [x] [P88-TS05] Test cross-project reuse, runtime changes and failed replacements with local fixtures.
- [x] [P88-TS06] Render and listen to both examples using the real Kokoro models and verify the resulting captions and timing.

---

## [x] Project P89: Park unfinished projects with one recovery record

**Goal** — Preserve recoverable work and the reasoning behind it across code,
research, decision materials and manual tasks. Let the next session resume
from one verified record before optional cleanup or closure.

### Tests & Tasks

- [x] [P89-T01] Add `session-park` to the session plugin, distinguish it from routine cleanup and document the modes.
- [x] [P89-T02] Define the recovery record, research storage decision, branch selection, asset verification and interrupted-run behavior.
- [x] [P89-T03] Add a read-only remote tip and restored file verifier. Generate session 0.32.0 manifests.
- [x] [P89-TS01] Exercise a standalone copy, stale branch evidence, partial upload, retry, altered files and invalid inventories in `tests/test_session_park.py`.
- [x] [P89-TS02] In a fresh local clone, read the default-branch record, find the pending decision and device step, recover unmerged code by commit, and verify two comparison files restored from a ZIP.
- [x] [P89-TS03] A Codex agent in Rex parked a disposable project with read-only Git metadata. The reviewing agent used the portable record, ZIP, checksum and manifest in an empty directory. All six files matched, both Python checks passed, and the record retained the failed pilot, pending decision and manual device test. The agent correctly reported local-only recovery and uncommitted work.
- [x] [P89-TS04] In one session, park a synthetic kiosk prototype locally. Recover the unmerged code from a Git bundle, compare the ZIP with the original evidence, run the restored code and verify the pending decision and device instructions. No off-machine backup was tested.

---

## [x] Project P90: Optional repo index for repo-finder (0.2.2 → 0.4.0)

**Goal**: Find a repo by what it does, not only by name. `repo-finder` reads an
optional index repo named in an `[index]` config section, and a separate skill,
`repo-index-update`, maintains it. Without the section nothing changes.

**Out of Scope**
- Calling a language model from a script. The agent does the semantic search.
- Writing descriptions or topics back to GitHub.

### Tests & Tasks

- [x] [P90-TS01] Tests first for reading, refreshing and searching the index, with local git remotes and a stubbed `gh`.
- [x] [P90-T01] Read and refresh the index; document the entry format.
- [x] [P90-T02] `repo-finder index`, `--unindexed`, and index hits in `find`.
- [x] [P90-T03] Teach the skill the search order and the download question; plugin 0.3.0.
- [x] [P90-TS02] Tests first for the writer: retries, rule rejections, simultaneous adds, and locked entries.
- [x] [P90-T04] `repo-index-update` script.
- [x] [P90-T05] `repo-index-update` skill; plugin 0.4.0.
- [x] [P90-TS03] Ask descriptive questions with known answers against a full index.
      10 of 10 found by fresh agents; version 0.2.2 found 6 of 10 from names alone.

---

## [x] Project P91: Take over an earlier session, and choose how long spinoff watches (session 0.32.0 → 0.33.0)

**Goal** — Continue a session's work from a new session without help from the
old one, and let `session-spinoff` skip or extend its startup watch.

### Tests & Tasks

- [x] [P91-TS01] Test arguments, Rex detection and overrides, candidate choice, transcript reading, the takeover notice and closing in `tests/test_session_takeover.py`.
- [x] [P91-T01] Add `session-takeover` with a helper that reuses the session-move, session-agent-list, session-spinoff and session-recap scripts.
- [x] [P91-TS02] Test the monitoring flags, their conflicts and quiet re-watching in `tests/test_session_spinoff.py`.
- [x] [P91-T02] Add `--no-monitor`, `--monitor-for` and `--monitor-until-done` to `session-spinoff`.
- [x] [P91-T03] Put every flag of both skills in `argument-hint`, and test that none is missing.
- [x] [P91-TS03] In a real Rex tab, message a disposable Claude Code agent, confirm it acknowledged, confirm closing is refused after new input, then close it.

---

## [x] Project P92: Gists and private storage for parked interim files (session 0.33.1 → 0.34.0)

**Goal** — Let `session-park` keep shareable interim notes in secret gists and
private material in an optional private repository, without cluttering the
project's repository or losing track of either.

**Out of Scope**
- A new script or registry of park IDs.
- Creating a private repository during the live check.

### Tests & Tasks

- [x] [P92-TS01] Test the routing, upload approval, lookup, private storage and cleanup rules in `tests/test_session_park.py`.
- [x] [P92-T01] Add `references/interim-files.md` and connect it to the workflow.
- [x] [P92-T02] Document the destinations and release as session 0.34.0.
- [x] [P92-TS02] Park, re-park, recover and clean up a disposable project with two temporary secret gists.
      Passed on 2027-01-01 with fresh agents. Both gists were secret and matched
      their originals. One was updated in place and kept its URL. The other was
      found by park ID with its link and Git history removed. Both returned 404
      after approved deletion.
      Not run live: writing to a private parking repository, neutral labels,
      adding or removing a single gist file, reusing a gist after an interrupted
      upload, stopping on an unexpected revision, showing drift before deletion,
      and reporting a gist that was made public.
- [x] [P92-TS03] Test that declining warns of loss, that declined contents stay out of the record, and that temporary copies are removed.
- [x] [P92-T03] State that declined information is lost, and keep its contents out of everything saved.
- [x] [P92-T04] Remove temporary copies once an upload is verified and linked.
- [x] [P92-TS04] Check both changes live with one approved and one declined note.
      Passed on 2027-01-01. The plan stated each loss, the agent asked for
      acceptance, and nothing from the declined note reached the record or Git
      history. The temporary folder was removed and the originals kept. The test
      gist was deleted. Declining private storage was not repeated live.
- [x] [P92-TS05] Run the documented lookup and check commands offline against a stand-in `gh` that rejects any call returning gist contents.
- [x] [P92-T05] Check a gist's revision and secrecy in `--verify` without downloading its contents.
- [x] [P92-T06] Make label search ignore case and a missing topic, and say what an empty or failed search means.
- [x] [P92-T07] Add commands for generating a neutral label and finding a private folder.
- [x] [P92-T08] Say in the user guide that credentials are never saved.
- [x] [P92-TS06] Run every documented `gh` command with its variables missing and expect it to stop before calling `gh`.
- [x] [P92-T09] Fix the pre-merge review findings: lost variables, unconfirmed deletion, unlabeled gists, an empty parking repository and hidden files.
- [x] [P92-TS07] Check the follow-ups live with one temporary secret gist.
      Passed on 2027-01-01 with a neutral label: finding an interrupted upload,
      adding and removing one file, detecting an unexpected revision and showing
      the change. The gist was deleted and returned 404.
- [x] [P92-TS08] Check private parking live with one temporary private repository.
      Passed on 2027-01-01: the privacy check, an empty repository, finding the
      repository and folder, pushing, and restoring a matching copy. The
      repository was deleted and returned 404.
- [x] [P92-T10] Fix the review bot findings: a missing topic, a failed temporary folder, a record kept in the private folder, and private links in public records.

---

## [x] Project P93: Review large pull requests with Muse (muse-github 0.7.1 → 0.8.0)

**Goal** — Review diffs from 60,000 to 200,000 bytes in one Muse run that reads
the diff from files, and state which changed files it read.
Plan: `docs/superpowers/plans/2027-01-01-muse-large-pr-review.md`.

### Tests & Tasks

- [x] [P93-TS01] Test splitting, size limits, coverage and failure reporting in `tests/test_muse_large_diff.py`.
- [x] [P93-T01] Split the diff into bounded parts.
      Every diff of 107 real pull requests rejoins exactly; the 22 between 60,000 and 200,000 bytes need at most 13 parts.
- [x] [P93-T02] Give Muse the parts, and raise the policy limit to 200,000 bytes.
- [x] [P93-TS02] Read 13 worst-case parts to their end with Claude Code 2.1.325, the version the Action pins.
- [x] [P93-T03] Report coverage, and fail the check when it is incomplete.
- [x] [P93-T04] Let unmodified 0.7.1 installations update.
- [x] [P93-TS03] After merging, try two large pull requests in `bitrot-sanitation-skill`, one with a planted bug that spans two parts.
      Both reviews read the whole diff, in 36 and 38 of 48 turns. Muse missed the planted bug, which the owner accepted for a lightweight model.
      Results: `docs/skills/muse-github-setup-validation.md`.
