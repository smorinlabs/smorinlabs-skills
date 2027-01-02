# CLI Standard Conformance — `session` Plugin

This record covers the internal skill helper CLIs shipped inside
`plugins/session`:

1. **`session-inventory`** (`skills/session-agent-list/scripts/session-inventory`)
2. **`chain-ctl`** (`skills/session-chain/scripts/chain-ctl`)
3. **`session-observe`** (`skills/session-observe/scripts/session-observe`)
4. **`session-sweep`** (`skills/session-sweep/scripts/session-sweep`)

*(Other helper scripts in this plugin — `spinoff-plan`, `session-move`, `session-takeover`,
`transcript_digest.py`, `session-park`'s read-only `park_check.py`, and `session-map` scripts — are scoped per-skill.)*

---

## 1. `session-inventory` (`session-agent-list`)

| | |
|---|---|
| **Standard** | CLI Design Standard v1.4.14 |
| **Profile** | Small-CLI (Appendix A) |
| **Tier** | minimal |
| **Owner** | Steve Morin |

## Applicability

| Axis | Applies | Reason if N/A |
|---|---|---|
| Config (§5) | no | no config file; store locations come from the tools' own env vars (`HOME`, `CODEX_HOME`, `XDG_DATA_HOME`) |
| Networked (§10) | no | reads local files and SQLite only |
| Destructive ops (§8) | no | strictly read-only; SQLite opened with `mode=ro` |
| Scripted consumers (R7.2/R7.8) | yes | primary consumer is the `session-agent-list` agent; `-o json` + JSON error schema |
| Async / long-running | no | synchronous, seconds-scale |
| Streaming / watch | no | no streams |
| Plugins (R9.11) | no | single-file tool |
| Caching / offline (R5.9) | no | no cache |
| Secrets handled (R5.5/R5.6) | no | never reads `auth.json` or credential stores |

## Waived SHOULDs

| Rule | Deviation | Rationale | Owner / date |
|---|---|---|---|
| R4.4 | No `-v/-q/--debug` ladder | minimal tier, single-file tool; diagnostics are terse and on stderr | Steve Morin / 2026-09-22 |
| R7.5 | Help has usage and flags but no worked example | token-lean help; the skill body carries usage for the agent | Steve Morin / 2026-09-22 |

## Judgment calls

| Rule | Call | Rationale |
|---|---|---|
| R6.3 | A single transcript that fails to parse is listed as `unreadable` and counted, exit `0`; a whole store that fails is exit `1` | live sessions are appended to while being read, so a torn last line is routine; the skill contract already requires unreadable transcripts to be reported, never dropped |

## Audit history

| Date | Standard version | Mode | Result |
|---|---|---|---|
| 2026-09-22 | 1.4.14 | plan | Interface spec seeded (`docs/session-inventory-cli.md`); no code yet |
| 2026-09-22 | 1.4.14 | review | Implemented; 37 fixture tests cover R4.1 help/version, R6.1 exits 0/1/2, R7.1 split, R7.8 error object. Live run fixed two real-data gaps (Codex string `subagent` source; Muse versioned `muse-bin-*` binary) |

---

## 2. `chain-ctl` (`session-chain`)

Interface specification: [skills/session-chain/references/cli-interface.md](skills/session-chain/references/cli-interface.md).

| | |
|---|---|
| **Standard** | CLI Design Standard v1.4.14 |
| **Profile** | Verb-first internal controller (21 verbs, single-noun chain domain) |
| **Tier** | minimal |
| **Owner** | Steve Morin |

### Applicability

| Axis | Applies | Details / Reason if N/A |
|---|---|---|
| Config (§5) | yes | Precedence on all verbs (including `init`): `--dir <path>` > `SESSION_CHAIN_DIR` > XDG default `${XDG_DATA_HOME:-$HOME/.local/share}/session-chain/<repo-slug>-<hash8>/<chain-slug>/`; authoritative JSON in `<chain-dir>/chain.json` |
| Networked (§10) | yes | Bounded multiplexed stdin/stdout/stderr runner with monotonic finite deadlines and full process-group `SIGTERM` → grace → `SIGKILL` on `git ls-remote`/`fetch`, `gh api`, and read-only reviewer CLIs (`claude`, `codex`); explicit exit codes (`1` runtime/preflight, `3` proof/observation) and fail-closed on truncated output |
| Destructive ops (§8) | yes | `prune` removes only verified recorded worktrees (`git worktree remove <wt>`, never global `git worktree prune`) after checking caller CWD, attempt exit marker, fail-closed CWD occupancy (`lsof -a` or Linux `/proc`), unchanged tip, untruncated `git status -z`, and unexpected ignored files; local branch deletion uses atomic `git update-ref -d <ref> <old-sha>`; `complete --delete-remote-branch` runs strictly after commit using `--force-with-lease`; with `cleanup_finished` (default for new chains, `--keep-finished` opts out), `prune` and `closeout` save a finished link's tab history, then quit its idle agent through `/exit`, submitted only when the input box holds exactly that text; tab closure enforces caller identity, exit marker, fallback CWD, single-pane check, and verified post-close disappearance |
| Scripted consumers (R7.2/R7.8) | yes | `allow_abbrev=False` across all parsers; JSON default on stdout (`-o json` / `--json`), `-o text` on `status` preserved across root/subparser; structured `{"ok": false, "error": {"code", "message", "details"}}` error object including argument parse errors; terse redacted diagnostics on stderr |
| Async / long-running | yes | Bounded observational kickoff watch (`--watch-timeout`), bounded startup barrier wait inside Rex shell wrapper, and `run_bounded()` process-group termination |
| Streaming / watch | yes | Bounded poll in `next`/`resume` kickoff watch; read-only snapshot in `status`; single-registration `watchdog` metadata verb |
| Plugins (R9.11) | no | Single-file stdlib Python ≥ 3.12 helper with optional sibling import |
| Caching / offline (R5.9) | yes | Local authoritative state (`0700`/`0600`, `O_NOFOLLOW`, `st_nlink == 1`) + atomic compare-and-delete local-machine `_claims/` lock for `single_flight=repo` |
| Secrets handled (R5.5/R5.6) | yes | Never accepts secrets on CLI; unconditionally scrubs `ANTHROPIC_API_KEY` for `claude` reviewer runs; redacts URL userinfo, sensitive query parameters, token patterns, and check command tokens across persisted logs, events, and diagnostics |

### Waived SHOULDs

| Rule | Deviation | Rationale | Owner / date |
|---|---|---|---|
| R1.1 | Verb-first (`chain-ctl <verb>`) across 21 verbs instead of noun-verb | All verbs act on one domain entity (a chain); flat verbs keep agent command lines and link briefs short and unambiguous | Steve Morin / 2026-12-17 |
| R4.4 | No `-v/-q/--debug` ladder | Minimal tier internal skill helper; structured JSON carries full details and stderr stays terse | Steve Morin / 2026-12-17 |

### Audit history

| Date | Standard version | Mode | Result |
|---|---|---|---|
| 2026-12-17 | 1.4.14 | plan + review | Interface spec (`references/cli-interface.md`), two-pass adversarial design review, post-build adversarial review (all Critical/Important findings resolved), and isolated offline + contract-faithful Rex regression suite in `tests/test_session_chain.py` |
| 2026-12-22 | 1.4.14 | review | P84 phase 1: `target/` reclaim for finished links with live agents, `low_disk_space` launch refusal, `operator_recovery` commands, and rename-aware split review patches; covered by `tests/test_session_chain_sturdiness.py` |
| 2026-12-22 | 1.4.14 | review | P84 phase 2: opt-in `review_rules: "pilot"` per link and `review-budget --review-rules`; covered by `tests/test_session_chain_judgment.py` |
| 2026-12-27 | 1.4.14 | change review | Added `cleanup_finished` (on for new chains, `--keep-finished` opts out): `prune` and `closeout` end finished idle agents and close their tabs. Tests in `tests/test_session_chain_cleanup.py`, plus a throwaway chain on real Rex with an idle agent, one holding a draft, and a busy one |
| 2026-12-27 | 1.4.14 | change review | Added `pre_command` (`init --pre-command`, off by default): runs a command in the worker's shell before its agent. Refuses inline keys, discards the command's output, writes no values, and removes those variables from reviewers, except basic ones such as `PATH` and `HOME`. Tests in `tests/test_session_chain_pre_command.py`, plus a throwaway chain on real Rex |

---

## 3. `session-observe` (`session-observe`)

Accuracy contract: [skills/session-observe/references/accuracy-guarantees.md](skills/session-observe/references/accuracy-guarantees.md).

| | |
|---|---|
| **Standard** | CLI Design Standard v1.4.14 |
| **Profile** | Small-CLI (Appendix A) — 6 subcommands (`resolve`, `scan`, `approve`, `check-done`, `status`, `wait`) |
| **Tier** | minimal |
| **Owner** | Steve Morin |

### Applicability

| Axis | Applies | Details / Reason if N/A |
|---|---|---|
| Config (§5) | yes | Explicit `--state-file` path in private `0700`/`0600` scratch/state storage outside git repos; atomic temp-file replace |
| Networked (§10) | yes | Optional read-only batched `gh api graphql` PR verification with finite subprocess timeouts and degraded-probe honesty (`O5`) |
| Destructive ops (§8) | yes | Never deletes files/worktrees/branches itself; sends Rex keystrokes strictly through `approve` with pre-send fingerprint verification (`O1`), cursor-landing confirmation, caller self-block refusal (`O4`), and hard refusal of `Persist to settings.json` or destructive shell commands (`O2`) |
| Scripted consumers (R7.2/R7.8) | yes | `allow_abbrev=False` on all parsers; JSON stdout with structured `{"ok": false, "error": {"code", "message", "details"}}` error object; exits `0` ok, `1` runtime, `2` usage, `3` verification/policy refusal |
| Async / long-running | yes | Bounded event-driven `wait` (`kqueue` on macOS/BSD with portable stat-poll fallback) and bounded per-command timeouts |
| Streaming / watch | yes | Polling + bounded transcript activity wait (`wait`) |
| Plugins (R9.11) | no | Self-contained stdlib Python ≥ 3.11 package |
| Caching / offline (R5.9) | yes | Per-run state file outside repos; read-only `brot.db` opened with `mode=ro`; `--no-gh` / `--no-brot` offline flags |
| Secrets handled (R5.5/R5.6) | yes | Never accepts secrets on CLI; redacts GitHub/API/Bearer tokens and key/secret assignments across captures, prompts, receipts, and diagnostics |

### Waived SHOULDs

| Rule | Deviation | Rationale | Owner / date |
|---|---|---|---|
| R4.4 | No `-v/-q/--debug` ladder | Minimal tier internal skill helper; structured JSON carries full evidence and receipts | Steve Morin / 2026-12-19 |
| R7.5 | Help carries flags without worked examples | Token-lean help; `SKILL.md` and `references/` hold full workflow examples | Steve Morin / 2026-12-19 |

### Audit history

| Date | Standard version | Mode | Result |
|---|---|---|---|
| 2026-12-19 | 1.4.14 | review | Implemented `O1`–`O6` accuracy architecture (`scripts/session_observe/{cli,rex_io,prompts,approve,done,wait}.py`), 26 isolated offline unit & contract tests in `tests/test_session_observe.py`, and live read-only smoke verification against local Rex |

---

## 4. `session-sweep` (`session-sweep`)

| | |
|---|---|
| **Standard** | CLI Design Standard v1.4.14 |
| **Profile** | Small-CLI (Appendix A) — 6 subcommands (`collect`, `clusters`, `verify`, `render-tables`, `check-fresh`, `backup-dirty`) |
| **Tier** | minimal |
| **Owner** | Steve Morin |

### Applicability

| Axis | Applies | Details / Reason if N/A |
|---|---|---|
| Config (§5) | no | no config file; reads tool locations from standard env vars (`HOME`, `XDG_DATA_HOME`, `ANTIGRAVITY_APP_DATA_DIR`, `REX_BLOCK`) and writes only to caller-supplied `--out-dir` |
| Networked (§10) | yes | read-only `git ls-remote --heads origin` and batched `gh api graphql` with bounded timeouts; degrades explicitly (`probes.github.status = "degraded"`) without silent green |
| Destructive ops (§8) | no | `collect`, `clusters`, `verify`, `render-tables`, and `check-fresh` are strictly read-only (`--autostart=false`, `git --no-optional-locks`, `sqlite3 mode=ro`); `backup-dirty` only creates unique `0600` binary `.patch` and untracked `.tar.gz` backups in `0700` `--out-dir` |
| Scripted consumers (R7.2/R7.8) | yes | `allow_abbrev=False`; structured JSON on stdout (and `-o md\|json` on `render-tables`). Usage and runtime failures emit `{"ok": false, "error": {"code", "message"}}` on exits `2` and `1`; domain verification/drift gates (`verify --strict`, `check-fresh`) exit `1` with domain payloads (`{"ok": false, "violations": [...]}` or `{"ok": false, "safe_to_act": [...], "drifted": [...], "missing_indices": [...]}`) |
| Async / long-running | no | bounded parallel read-only collection (seconds-scale) |
| Streaming / watch | no | one-shot snapshots only |
| Plugins (R9.11) | no | self-contained stdlib Python ≥ 3.11 package |
| Caching / offline (R5.9) | yes | persists `sweep-facts.json`, `cluster_*.json`, and `verified.json` fingerprints into caller-specified `0700` scratch directory as `0600` files (`CWE-732`) |
| Secrets handled (R5.5/R5.6) | yes | never reads credential stores; redacts obvious token patterns (`gh*_`, `sk-`, `Bearer`) from captured scrollback and transcript excerpts |

### Waived SHOULDs

| Rule | Deviation | Rationale | Owner / date |
|---|---|---|---|
| R4.4 | No `-v/-q/--debug` ladder | minimal tier internal skill helper; structured JSON carries probe status and diagnostics | Steve Morin / 2026-12-19 |
| R7.5 | Help omits worked examples | token-lean help; skill body and references carry the end-to-end workflow | Steve Morin / 2026-12-19 |

### Audit history

| Date | Standard version | Mode | Result |
|---|---|---|---|
| 2026-12-19 | 1.4.14 | plan + review | Implemented stdlib Python ≥ 3.11 helper (`collect`, `clusters`, `verify`, `render-tables`, `check-fresh`, `backup-dirty`), 28 isolated offline tests in `tests/test_session_sweep.py` covering CLI contract, hardening invariants, and hard accuracy guarantees `G1`–`G6`, plus live read-only smoke test against local Rex |
