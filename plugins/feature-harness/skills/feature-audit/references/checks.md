# Deterministic structural checks (`feature-audit`)

All checks below are implemented in [validate_features.py](../scripts/validate_features.py)
and run deterministically across the catalog with zero LLM guessing.

| Check ID | Severity | Definition |
|---|---|---|
| `schema-marker` | error | `FEATURES.md` contains `<!-- feature-harness:schema=1 -->`. |
| `trunk-row-link-format` | error | Every row in `## Product Catalog` / `## Proposals` matches `- [<glyph>] **F<NN>** — [<Title>](features/F<NN>-<slug>.md)`. |
| `trunk-file-parity` | error | Every trunk row resolves to an existing in-repo file, and every `features/F<NN>-*.md` file has a trunk row. |
| `id-uniqueness` | error | No duplicate `F<NN>` in trunk or files; no duplicate `F<NN>-US##` across active + retired stories; story prefix matches file ID. |
| `derived-glyph-parity` | error / warning | Trunk section (`Product Catalog` vs `Proposals`) and glyph (`[+]`, `[~]`, `[!]`, `[-]`, `[?]`, `[/]`) match per-feature `Availability` + `Support`; warns if `Superseded by` IDs are missing from the trunk row tail. |
| `minimum-contract` | error | Validates H1 `# F<NN> — <Title>`, `Trunk`, valid `Availability` / `Support`, `### Why` (on non-`withdrawn`), and `### User Stories` or `### Behavioral Guarantees` (on `preview` / `available`). **Always honors per-feature `Not applicable:` / inline `N/A` and repo-level `unused_fields`—never flags intentionally omitted fields.** |
| `sunset-metadata` | error / warning | `deprecated` and `removed` features record why in `### Sunset / Deprecation`; `Superseded by` rejects self-references and cycles (supports multiple IDs on splits); warns if successor is `removed`/`withdrawn`. `User alternative: None` is valid. |
| `refs-resolve` | error / warning | Optional `Depends on`, `Superseded by`, `Supersedes`, and local relative `Spec` / `Docs` / `Prior art` paths resolve cleanly; warns if an active/preview feature depends on a `removed`/`withdrawn` feature or retired story. |
| `branch-collision` | error | *(With `--check-branch [ref]`)* Flags provisional `F<NN>` or `F<NN>-US##` IDs independently allocated on `<ref>` since the branch merge-base. |
| `cross-harness` | error / warning | *(Only when canonical `PROJECTS.md` is detected)* Errors on dangling `F<NN>` / `F<NN>-US##` references in `projects/P*.md`; warns if an active/planned `[ ]`/`[~]` project targets a `deprecated`/`removed`/`withdrawn` feature or retired story. |
| `cross-harness-advisory` | info | *(Only when canonical `PROJECTS.md` is detected)* Surfaces completed `[x]` projects declaring `introduces`/`modifies`/`deprecates`/`sunsets` not yet mentioned in the feature as **advisory review prompts** (exit code 0; never requires a contract change). |

## Handling `Not applicable` and `unused_fields`

Precedence (highest first):
1. **Per-feature opt-out:** `- **Not applicable:** <keys>` in header metadata or
   a section body starting with `N/A` / `Not applicable` → **always passes**,
   even when the repo lists that field in `required_fields`.
2. **Per-repo opt-out:** `unused_fields` in `.feature-harness/feature-harness.config.json` → **always passes**.
3. **Default optional sections:** `what`, `non-goals`, `history`,
   `retired-user-stories`, `behavioral-guarantees` (when `user-stories` exists),
   and extra reference links → **always optional** unless explicitly added to
   repo `required_fields`.

See `../../_conventions.md` for canonical field keys and aliases.
