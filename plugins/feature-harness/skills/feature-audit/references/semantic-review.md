# Advisory semantic review (`feature-audit --semantic`)

Run on explicitly requested or recently modified feature files only. Every
semantic finding is **advisory**—present quoted evidence and a concrete rewrite,
and never delete technical terminology automatically.

## 1. Two-question what-vs-how test

Inspect **every** section of the feature file (`### Why`, `### What`,
`### User Stories`, `### Behavioral Guarantees`, `### Non-goals & Boundaries`,
`### History`, `### Sunset / Deprecation`, and notes):

1. *Does a customer, developer, administrator, or other product consumer rely
   on this behavior?*
2. *Could this detail itself change internally without changing anything a
   consumer relies on?*

Keep details where (1) is yes and (2) is no (observable consumer promises).
Flag details where (2) is yes (internal implementation choices).

| Example statement | Classification | Action |
|---|---|---|
| "Users can select a profile with `--profile`." | Public CLI contract | Keep |
| "Reads config from `~/.config/app/config.toml`." | Public contract if documented for users | Keep |
| "Duplicate creation returns HTTP `409`." | Public API contract | Keep |
| "Stores profiles in a SQLite `profiles` table." | Internal implementation | Flag + suggest behavioral rewrite |
| "Uses a background coordinator service to sync settings." | Internal implementation (no code keywords needed) | Flag + suggest consumer-visible rewrite |
| "As a user, I can benefit from the new caching layer." | Disguised implementation story | Flag + ask what observable speed/offline promise the user actually gets |

## 2. Story clarity & promise hygiene

- **Concrete user capability:** Every active user story names a consumer (or
  plain "Users can…") and an observable action + purpose.
- **Hidden narrowing:** Flag edits that quietly weaken a guarantee, default,
  limit, or eligibility rule without a `### History` record and migration note.
- **Overlapping promises:** If reviewing multiple related features, flag
  contradictory guarantees or duplicate ownership of the same user action.

## Report format

For each advisory finding:
- **Feature:** `F<NN>` (`features/F<NN>-<slug>.md:line`)
- **Check:** `what-and-why-only` | `story-clarity` | `overlap`
- **Quoted line:** exact excerpt
- **Why flagged:** result of the two-question test
- **Suggested rewrite:** concrete consumer-focused phrasing (or `keep if public contract`)
