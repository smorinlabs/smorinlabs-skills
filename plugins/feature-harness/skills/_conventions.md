# Cross-skill conventions for `feature-harness`

Every skill in `feature-harness` follows these conventions so the four skills
and the deterministic validator operate on one shared schema.

## 1. Core separation: what & why, never how

- **Features** (`FEATURES.md` + `features/F<NN>-*.md`) own the living
  **functional contract**: what users can do, why each capability exists,
  observable guarantees, and lifecycle history (deprecation, sunset,
  replacement).
- **Projects** (`PROJECTS.md` + `projects/P<NN>-*.md`, when `project-harness`
  is installed) own **work & delivery**: scope, plans, architecture, and tasks.
- **Consumer test (what vs. how):** Ask two questions before keeping a detail
  in a feature file:
  1. *Does a customer, developer, administrator, or other product consumer rely
     on this behavior?*
  2. *Could this detail itself change internally without changing anything a
     consumer relies on?*
  Keep details that consumers rely on (where (1) is yes and (2) is no)—for
  example, public CLI flags, documented config paths users rely on, API status
  codes, limits, and behavioral guarantees. If (2) is yes, the detail is an
  internal **how** choice rather than a consumer promise—remove it from
  `features/` and keep it in project docs/plans.

## 2. Schema v1 (`<!-- feature-harness:schema=1 -->`)

### Trunk (`FEATURES.md`)

- Must contain `<!-- feature-harness:schema=1 -->` so tooling distinguishes a
  `feature-harness` catalog from unrelated docs or BDD `features/` directories.
- Splits entries into two sections:
  - `## Product Catalog` — real product promises and history (`preview`,
    `available`, `deprecated`, `removed`).
  - `## Proposals` — nonbinding unshipped ideas (`proposed`, `withdrawn`).
- Standard row format:
  `- [<glyph>] **F<NN>** — [<Title>](features/F<NN>-<slug>.md)`
  Append `*(→ F<MM>)*` (or `*(→ F<MM>, F<KK>)*` on a split) when `Superseded by`
  is set.

### Orthogonal lifecycle dimensions (authoritative in per-feature file)

The per-feature header metadata is authoritative; the trunk glyph and section
are **derived deterministically** from it:

| Metadata (`Availability` + `Support`) | Trunk section | Derived glyph |
|---|---|---|
| `available` + `supported` *(default)* | Product Catalog | `[+]` |
| `preview` + `supported` *(default)* | Product Catalog | `[~]` |
| `available` (or `preview`) + `deprecated` | Product Catalog | `[!]` |
| `removed` | Product Catalog | `[-]` |
| `proposed` | Proposals | `[?]` |
| `withdrawn` *(never shipped)* | Proposals | `[/]` |

Qualifiers in parentheses are allowed on `Availability` and `Support`, e.g.
`available (since v2.1)`, `available (documented as of 2026-12-15)`,
`preview (enterprise opt-in)`, `deprecated (removal planned 2027-Q2)`.

### Identity & stable filenames

- **Stable filenames from day 1:** `features/F<NN>-<kebab-slug>.md`. Never use
  trailing-hyphen draft names and never rename a file when its status or display
  title changes—stable paths keep inbound references valid.
- **Sequential IDs:** `F01`, `F02`, … (`max+1` locally). Allocations are
  **provisional on feature branches** and **immutable once merged to the default
  branch** (checked via `--check-branch` pre-merge). Numbering gaps are
  permitted; retired feature and story IDs are never reused.

## 3. Minimal contract & explicit opt-out ("not using a field")

Simple features stay minimal—never pad boilerplate sections just to satisfy an
audit.

- **Default required floor:**
  1. `# F<NN> — <Title>`
  2. Header metadata: `- **Trunk:** [FEATURES.md](../FEATURES.md)` and
     `- **Availability:** <value>`
  3. `### Why` *(required on non-`withdrawn` features unless opted out)*
  4. At least one of `### User Stories` or `### Behavioral Guarantees`
     *(required on `preview` and `available` features unless opted out; optional
     on `proposed`, `withdrawn`, and `removed`)*
- **Optional by default (never flagged when omitted):**
  `### What`, `### Behavioral Guarantees` (when `### User Stories` exists),
  `### Non-goals & Boundaries`, `### History`, `### Retired user stories`, and
  extra metadata/reference links (`Audience`, `Spec`, `Docs`, `Depends on`,
  `Supersedes`, `Discussion`, `Prior art`).
- **Conditional sections:**
  - `### Sunset / Deprecation` — required on `Support: deprecated` or
    `Availability: removed` with a `Why` rationale. `User alternative` may
    explicitly state `None` (never invent a fake replacement).
  - `### Retired user stories` — added whenever an individual `[F<NN>-US##]`
    story is removed from an active feature so historical references continue to
    resolve.
- **Explicit opt-out (two levels, honored by `feature-audit` and `feature-refine`):**
  1. **Per-feature:** List unused field keys in header metadata—e.g.
     `- **Not applicable:** non-goals, behavioral-guarantees (self-evident from stories)`—or
     write `N/A — <reason>` as the body of a section. Valid canonical keys:
     `why`, `what`, `user-stories`, `behavioral-guarantees`, `contract`,
     `non-goals`, `history`, `sunset-alternative`.
  2. **Per-repo:** Optional `.feature-harness/feature-harness.config.json`:
     ```json
     {
       "schema": 1,
       "unused_fields": ["what", "non-goals"],
       "required_fields": ["why", "contract"]
     }
     ```
     Per-feature `Not applicable` / `N/A` always overrides repo `required_fields`.

## 4. User stories & durable retirement

- Express user stories from the consumer's perspective (what a user can do and
  why), e.g.:
  `- [F03-US01] As a developer, I can save named settings so that I can reuse them across sessions.`
- Plain capability phrasing (`- [F03-US01] Users can ... so that ...`) and
  direct behavioral statements in `### Behavioral Guarantees` are welcome when
  the three-clause template feels awkward.
- **Never delete or silently repurpose a retired `[F<NN>-US##]` ID.** Move it to
  `### Retired user stories` with the reason, effective version/date, and user
  alternative (or `None`).

## 5. Cross-harness boundary with `project-harness`

- **Single source of truth:** Projects declare intended feature impact once in
  their `**References**` block using **plain-text typed IDs** (not clickable
  local Markdown file links, so link-crawling tools like `session-map` do not
  pull the entire feature catalog into project plans):
  `- **Features:** modifies F03-US04, relies on F07-US02`
- **No reciprocal `Projects:` list in `features/`.** Feature `### History` may
  optionally cite `P##` when an actual user-visible contract change takes effect.
- **Project completion ≠ product availability.** A completed `[x]` project may
  prompt a contract review, never require a contract mutation.
- **Schema-gated activation:** Cross-harness inspection activates only when
  `PROJECTS.md` carries `<!-- project-harness:schema=1 -->` or canonical
  markdown-link project rows (`- [<glyph>] **P<NN>** — [...](projects/P<NN>-...)`).

## 6. Interaction, commits & prose rules

- **Ask only for missing information**—accept complete input in one message; use
  one `AskUserQuestion` at a time when choices exist (recommended option first,
  always honor user notes).
- **Isolated commits:** Always commit explicit paths (`git commit -m "..." -- <files>`)
  so unrelated staged changes in the working tree are never swept in.
- **Evidence before claims:** Never use "should", "probably", or "looks fine"—re-read
  or re-run validation and report observed facts.
- **Cross-skill handoffs:** Point to sibling skills in prose with complete context;
  never auto-invoke another skill silently.
