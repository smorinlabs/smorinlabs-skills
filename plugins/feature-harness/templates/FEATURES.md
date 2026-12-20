<!-- feature-harness:schema=1 -->
# Features

Index of this product's living functional contract. Per-feature files live in
`features/`. Skills in the `feature-harness` plugin operate on this file plus
those.

Features record **what** users can do and **why** each capability exists (or
why it was sunset)—never internal implementation details (**how**).

## Status legend (derived from per-feature metadata)

| Section | Glyph | Meaning | File metadata |
|---|---|---|---|
| Product Catalog | `[+]` | Available | `Availability: available`, `Support: supported` |
| Product Catalog | `[~]` | Preview / Beta | `Availability: preview` |
| Product Catalog | `[!]` | Deprecated (still live) | `Availability: available` (or `preview`), `Support: deprecated` |
| Product Catalog | `[-]` | Sunset / Removed | `Availability: removed` (history preserved; never deleted) |
| Proposals | `[?]` | Proposed (nonbinding) | `Availability: proposed` |
| Proposals | `[/]` | Withdrawn (never shipped) | `Availability: withdrawn` |

When a feature is superseded, its row appends `*(→ F<MM>)*` (or multiple IDs on
a split) while preserving its current availability glyph (`[!]` if still live,
`[-]` once removed).

## Conventions

- **Stable filenames:** `features/F<NN>-<kebab-slug>.md` from creation; never
  renamed when status or display title changes.
- **Minimal contract:** Every feature needs `# F<NN> — <Title>` and lifecycle
  metadata; non-`withdrawn` features need `### Why`; `preview` and `available`
  features need at least one of `### User Stories` or
  `### Behavioral Guarantees`; `deprecated` and `removed` features need
  `### Sunset / Deprecation`. All other sections (`### What`,
  `### Non-goals & Boundaries`, `### History`, extra references) are optional.
- **Explicit opt-out:** Mark any unused field via `- **Not applicable:** <fields>`
  in header metadata or `N/A — <reason>` inside a section; audits treat opted-out
  fields as intentionally omitted, never broken.
- **Durable story retirement:** Retire individual user stories by moving them
  to `### Retired user stories` rather than deleting or silently rewriting them.

### Feature workflow skills (plugin: feature-harness)

- `feature-catalog` — read-only view of active, preview, deprecated, sunset, and proposed features
- `feature-add` — capture proposals, register shipped features, or bulk-seed a brownfield catalog
- `feature-refine` — edit contracts, retire individual user stories, deprecate, sunset, supersede, or withdraw
- `feature-audit` — validate catalog structure deterministically and run optional semantic what/why reviews

## Product Catalog

<!-- Live, preview, deprecated, and sunset product capabilities. -->

## Proposals

<!-- Nonbinding unshipped proposals and withdrawn ideas. -->
