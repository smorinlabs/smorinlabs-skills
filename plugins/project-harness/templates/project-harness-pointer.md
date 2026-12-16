## project-harness — project workflow skills

This repo uses the `project-harness` plugin. Project state lives
in `PROJECTS.md` (the trunk) and `projects/P<NN>-*.md` (per-project
files). When the user mentions a project, plan, milestone, or
backlog, route through one of:

- `using-project-harness` — bootstrap and orientation
- `project-next` — what's in progress / next / recently touched
- `project-add` — capture an idea (≤4 questions, atomic ID reserve)
- `project-refine` — flesh out / scope / decompose / refine
  references
- `project-audit` — verify state matches conventions; fix per
  finding

**Schema (self-describing for external tools).** Trunk rows use
the standard markdown-link format
`- [<glyph>] **P<NN>** — [<title>](projects/P<NN>-<slug>.md)`.
Every non-`[?]` per-project file has a `**References**` block at
the top whose first bullet is
`- **Trunk:** [PROJECTS.md](../PROJECTS.md)` — the back-pointer
to the trunk — followed by canonical labels (`Spec`, `Design`,
`Plan`, `Depends on`, `Successor of`, `Tracking`, `Discussion`,
`Prior art`, `Features`). When a repo also uses `feature-harness`
(`FEATURES.md` with `<!-- feature-harness:schema=1 -->`), link
intended feature impact with plain-text typed IDs
(`- **Features:** modifies F03-US04, relies on F07-US02`) rather
than local Markdown file links. Bidirectional links mean a tool that
lands on either file can navigate to the other without prior knowledge
of the conventions. See project-audit's references-block format
(project-audit skill, project-harness plugin) for the full format
and the discovery helper.
