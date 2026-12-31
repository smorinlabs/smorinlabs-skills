# CLI Standard Conformance — repo-finder

| | |
|---|---|
| **Standard** | CLI Design Standard v1.4.14 |
| **Profile** | Small-CLI (Appendix A) |
| **Tier** | minimal |
| **Owner** | Steve Morin |

## Applicability

| Axis | Applies | Reason if N/A |
|---|---|---|
| Config (§5) | yes | — |
| Networked (§10) | yes (subset) | auth/TLS/retries delegated to `gh`; only R10.3 pagination + R10.7 rate-limit visibility in play |
| Destructive ops (§8), `repo-index-update` | yes (subset) | pushes entries without force, each a revertible commit; a reviewed entry needs `--override-reviewed`, else exit `5` |
| Destructive ops (§8), `repo-finder` | no | only mutation is `init` writing a new config file; overwrite gated by `--force` + exit `5` |
| Scripted consumers (R7.2/R7.8) | yes | primary consumer is an LLM agent; `-o json` + JSON error schema |
| Async / long-running | no | all operations synchronous, seconds-scale |
| Streaming / watch | no | no streams |
| Plugins (R9.11) | no | single-file tool |
| Caching / offline (R5.9) | yes | the optional repo index is a local clone; `--refresh` updates it now, `--no-refresh` reads it as it is, and a failed refresh falls back to the clone and reports its age |
| Secrets handled (R5.5/R5.6) | no | no credentials accepted or stored; GitHub auth lives in `gh` |

## Waived SHOULDs

| Rule | Deviation | Rationale | Owner / date |
|---|---|---|---|
| R4.4 | No `-v/-q/--debug` ladder | minimal tier, single-file tool; diagnostics are already terse and on stderr | Steve Morin / 2026-07-19 |
| R7.5 | Help has usage + command list but no worked example per subcommand | token-lean help; the skill body carries usage examples for the agent | Steve Morin / 2026-07-19 |
| R10.3 | `org` supports `--limit` (total cap, backend pages fetched as needed, truncation warned) but not the `--paginate`/`--page-size`/`--no-paginate` trio | bounded-by-default with an explicit cap meets the rule's intent; the full trio is oversized for a finder | Steve Morin / 2026-07-19 |
| R10.7 | Rate limits are detected authoritatively and reported on stderr, but no distinct `rate_limited` machine error code is emitted — a rate limit that ultimately defeats the lookup surfaces as `remote_lookup_failed` | the actionable distinction for a consumer is "the remote lookup did not complete", which `remote_lookup_failed` already carries; the cause is on stderr | Steve Morin / 2026-07-20 |

## Audit history

| Date | Standard version | Mode | Result |
|---|---|---|---|
| 2026-07-19 | 1.4.14 | plan | Interface spec seeded (`docs/cli-interface.md`); no code yet |
| 2026-07-19 | 1.4.14 | review | Field-feedback round (v0.2.0): degraded remote search now exits 1 per R6.3 (was silently reported as clean miss); `find` remote tier moved to server-side Search API filtering; enumeration pages to `--limit` per R10.3 with truncation warning; rate limits detected via `gh api rate_limit` per R10.7 (was stderr prose matching) |
| 2026-12-30 | 1.4.14 | review | Optional repo index (v0.3.0): `index` command, `--refresh`/`--no-refresh` (R5.9), `index_unavailable` error code; behavior without an `[index]` section unchanged |
| 2026-12-30 | 1.4.14 | review | New `repo-index-update` script (v0.4.0): six commands, exit codes `0` to `5`, JSON error schema |
