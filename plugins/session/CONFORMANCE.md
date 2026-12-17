# CLI Standard Conformance — `session` Plugin

This record covers the internal skill helper CLIs shipped inside
`plugins/session`:

1. **`session-inventory`** (`skills/session-agent-list/scripts/session-inventory`)
2. **`chain-ctl`** (`skills/session-chain/scripts/chain-ctl`)

*(Other helper scripts in this plugin — `spinoff-plan`, `session-move`,
`transcript_digest.py`, and `session-map` scripts — are scoped per-skill.)*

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
| **Profile** | Verb-first internal controller (19 verbs, single-noun chain domain) |
| **Tier** | minimal |
| **Owner** | Steve Morin |

### Applicability

| Axis | Applies | Details / Reason if N/A |
|---|---|---|
| Config (§5) | yes | Precedence on all verbs (including `init`): `--dir <path>` > `SESSION_CHAIN_DIR` > XDG default `${XDG_DATA_HOME:-$HOME/.local/share}/session-chain/<repo-slug>-<hash8>/<chain-slug>/`; authoritative JSON in `<chain-dir>/chain.json` |
| Networked (§10) | yes | Bounded multiplexed stdin/stdout/stderr runner with monotonic finite deadlines and full process-group `SIGTERM` → grace → `SIGKILL` on `git ls-remote`/`fetch`, `gh api`, and read-only reviewer CLIs (`claude`, `codex`); explicit exit codes (`1` runtime/preflight, `3` proof/observation) and fail-closed on truncated output |
| Destructive ops (§8) | yes | `prune` removes only verified recorded worktrees (`git worktree remove <wt>`, never global `git worktree prune`) after checking caller CWD, attempt exit marker, fail-closed CWD occupancy (`lsof -a` or Linux `/proc`), unchanged tip, untruncated `git status -z`, and unexpected ignored files; local branch deletion uses atomic `git update-ref -d <ref> <old-sha>`; `complete --delete-remote-branch` runs strictly after commit using `--force-with-lease`; `closeout --close-tabs` enforces caller identity, exit marker, fallback CWD, single-pane check, and verified post-close disappearance |
| Scripted consumers (R7.2/R7.8) | yes | `allow_abbrev=False` across all parsers; JSON default on stdout (`-o json` / `--json`), `-o text` on `status` preserved across root/subparser; structured `{"ok": false, "error": {"code", "message", "details"}}` error object including argument parse errors; terse redacted diagnostics on stderr |
| Async / long-running | yes | Bounded observational kickoff watch (`--watch-timeout`), bounded startup barrier wait inside Rex shell wrapper, and `run_bounded()` process-group termination |
| Streaming / watch | yes | Bounded poll in `next`/`resume` kickoff watch; read-only snapshot in `status`; single-registration `watchdog` metadata verb |
| Plugins (R9.11) | no | Single-file stdlib Python ≥ 3.12 helper with optional sibling import |
| Caching / offline (R5.9) | yes | Local authoritative state (`0700`/`0600`, `O_NOFOLLOW`, `st_nlink == 1`) + atomic compare-and-delete local-machine `_claims/` lock for `single_flight=repo` |
| Secrets handled (R5.5/R5.6) | yes | Never accepts secrets on CLI; unconditionally scrubs `ANTHROPIC_API_KEY` for `claude` reviewer runs; redacts URL userinfo, sensitive query parameters, token patterns, and check command tokens across persisted logs, events, and diagnostics |

### Waived SHOULDs

| Rule | Deviation | Rationale | Owner / date |
|---|---|---|---|
| R1.1 | Verb-first (`chain-ctl <verb>`) across 19 verbs instead of noun-verb | All verbs act on one domain entity (a chain); flat verbs keep agent command lines and link briefs short and unambiguous | Steve Morin / 2026-12-17 |
| R4.4 | No `-v/-q/--debug` ladder | Minimal tier internal skill helper; structured JSON carries full details and stderr stays terse | Steve Morin / 2026-12-17 |

### Audit history

| Date | Standard version | Mode | Result |
|---|---|---|---|
| 2026-12-17 | 1.4.14 | plan + review | Interface spec (`references/cli-interface.md`), two-pass adversarial design review, post-build adversarial review (all Critical/Important findings resolved), and isolated offline + contract-faithful Rex regression suite in `tests/test_session_chain.py` |
