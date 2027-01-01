## feature-harness — product functional contract skills

This repo tracks its living functional contract in `FEATURES.md` (marked with
`<!-- feature-harness:schema=1 -->`) and `features/F<NN>-*.md`. Features record
**what** users can do and **why** each capability exists (or why it was sunset),
expressed through user stories and observable guarantees—never internal
implementation details (**how**).

Route feature-contract work through:

- `feature-catalog` — read-only lookup of active, preview, deprecated, sunset, and proposed capabilities
- `feature-add` — capture a proposal, register a shipped feature, or bulk-seed existing features
- `feature-refine` — author/evolve contracts, retire individual user stories, deprecate, sunset, supersede, or withdraw (explicit confirmation required for any removal or narrowing of an existing user promise)
- `feature-audit` — validate catalog structure and run optional advisory what/why semantic checks

Simple features only require a title, lifecycle metadata, `### Why`, and
`### User Stories` (or `### Behavioral Guarantees`). Mark intentionally omitted
fields via `- **Not applicable:** <fields>` or `N/A — <reason>` so audits never
flag them as broken. When `PROJECTS.md` is also used, link intended work from
project files using plain-text typed IDs (`- **Features:** modifies F03-US04`).
