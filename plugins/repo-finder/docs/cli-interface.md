# repo-finder — CLI interface spec

| | |
|---|---|
| **Binary** | `repo-finder` (lowercase, kebab-case — R1.4) |
| **Profile** | Small-CLI, verb-first (Appendix A — criteria hold: 6 fixed commands, single implicit resource "repo", unlikely to grow; migration trigger: a second resource type ⇒ noun-verb in the next major) |
| **Tier** | minimal |
| **Standard** | CLI Design Standard v1.4.14 |
| **Shape** | Single-file uv-shebang Python script (argparse) |

Purpose: resolve repo names to local paths + identity facts (origin, default
branch, checkout-vs-worktree kind, tooling profile) from a config-bounded
multi-root scan, with a gh REST-first remote org tier. Primary consumer is an
LLM agent; output is token-optimized compact text by default, JSON on request.

## Command tree

| Command | Purpose | Exit on "nothing" |
|---|---|---|
| `find <query>` | Resolve a repo name (case-insensitive substring) to all local matches with orientation facts; on local miss, remote org lookup; on total miss print clone hint + close-name suggestions to stderr | `3` not found (R6.2 view-of-missing default) |
| `list` | Enumerate all repos across configured roots, one line each | `0` — empty set is success (R6.2) |
| `orgs` | Show configured GitHub orgs (owned/member) from config; no network | `0` |
| `org <name>` | List repos in one remote org (REST-first), bounded page | `3` if org unknown/empty answer from API distinguishes: unknown org `3`, empty list `0` |
| `index` | List the optional repo index, one line per entry; `--unindexed` lists repos of `auto_add_owners` that have no entry yet | `0`; no `[index]` section `3`; index unusable `1` |
| `init` | Write a starter config to the user config path and print it; refuses to overwrite without `--force` | `0`; existing config without `--force` → `5` conflict |

Depth 1 ≤ 3 (decision 11). Verbs are domain verbs (`find`, `init`) plus core
`list` (R2.1); `orgs`/`org` are read-only views, documented here (decision 23).

## Flags

Global (all commands):

| Long | Short | Type | Default | Notes |
|---|---|---|---|---|
| `--help` | `-h` | flag | — | stdout, exit 0 (R4.1) |
| `--version` | `-V` | flag | — | stdout, exit 0 (R4.1; `-v` reserved for verbose per decision 3, not used at this tier) |
| `--config` | — | path | XDG chain | explicit config file (R5.1) |
| `--output` | `-o` | enum `text\|json` | `text` | machine output (R4.2) |
| `--json` | — | flag | — | ≡ `-o json` (R4.2) |

Per command:

| Command | Long | Type | Default | Notes |
|---|---|---|---|---|
| `find` | `--no-remote` | flag | remote on | skip the remote org tier (negation form, R3.6; config key `remote.enabled`, R3.8) |
| `find` | `--root` | path, repeatable | — | extra scan root(s) for this run (R3.7) |
| `find`, `index` | `--refresh` / `--no-refresh` | flags, mutually exclusive | refresh if the last one is over 10 minutes old | update the index clone now, or read it as it is (R5.9) |
| `index` | `--owner` | name | all owners | only this owner's repos |
| `index` | `--unindexed` | flag | — | repos of `auto_add_owners` (or of `--owner`) without an entry; read-only; no owners at all is a `config_error` |
| `org` | `--limit` | int | `100` | bounded remote page (R10.3); hint on stderr when more exist |
| `init` | `--force` | flag | — | overwrite existing config (R3.4 reserved `-f` not given a short here to keep the destructive-ish path deliberate) |

`--` terminator honored; no command reads stdin, so `-` has no file role
(R3.1/R3.2 N/A noted). No secrets are accepted via argv — there are no
credential flags at all; GitHub auth is delegated to `gh` (R5.5).

## Exit codes (R6.1)

| Code | Meaning here |
|---|---|
| `0` | Success (including empty `list`) |
| `1` | Runtime error — including a **degraded `find`** (R6.3 partial failure): local scan missed AND the GitHub lookup failed for one or more orgs, so the result is local-only and may be incomplete (JSON error code `remote_lookup_failed`, failed orgs named). Also `index` with an unusable index, and a total `find` miss while the configured index is unusable, partly unreadable, or could not be refreshed (`index_unavailable`). `index` with a usable but stale clone prints it, warns, and exits `0` |
| `2` | Usage error (unknown command/flag) — argparse native |
| `3` | **Definitively** not found: every source that should have been searched actually was (`find`); unknown org (`org`); `index` without an `[index]` section |
| `4` | Auth required (remote tier needed but `gh` unauthenticated) |
| `5` | Conflict (`init` onto an existing config without `--force`) |
| `130` | SIGINT |

`find` miss (`3`) is an expected negative: the clone hint / suggestions go to
stderr as *diagnostics*, not as an error record (R6.2, R7.6). The miss message
states what was searched ("locally or in GitHub orgs (…)" vs "in configured
roots (remote lookup skipped)") so `3` is always a trustworthy full-search
verdict; a degraded search never masquerades as `3`.

## Config & env (R5.1–R5.4)

Precedence: flags > `REPO_FINDER_*` env > project `./.repo-finder/repo-finder_config.toml`
> user `$XDG_CONFIG_HOME/repo-finder/repo-finder_config.toml` > built-in defaults
(default root: `~/c` if it exists, else `~`, depth 3).

Curated env (R5.4): `REPO_FINDER_CONFIG` (config path), `REPO_FINDER_NO_REMOTE=1`.

```toml
# repo-finder_config.toml
[[roots]]
path = "~/c"            # expanded; walked to `depth` (default 3) with a built-in
# depth = 3             # prune list (node_modules, .venv, target, …) — unknown
exclude = ["_archive"]  # group subdirs and nested copies are found automatically

[[roots]]
path = "~/wt"           # worktree root — matches link back to their main repo

[orgs]
owned  = ["example-org"]
member = ["another-org"]

[remote]
enabled = true
transport = "rest"      # "rest" (default; gh api repos/...) | "graphql" (gh repo list/view)

[index]                 # optional; without it, no command mentions an index
path = "~/c/repo-index"
repo = "https://github.com/example-org/repo-index.git"
auto_add_owners = ["example-org"]   # default []
```

`[index]` needs both `path` and `repo`; a missing or wrong value is a
`config_error`. The index is a git clone in the format of `index-format.md`.

## Output contract

Human/agent default (`text`): one compact block per match, ~5 lines, stable
field order:

```
py-launch-blueprint  ~/c/py-launch-blueprint
  origin  github.com/example-org/py-launch-blueprint  default main  clean  2d ago
  kind    checkout
  tooling uv (pyproject.toml), just
py-launch-blueprint  ~/wt/py-launch-blueprint-fix
  kind    worktree -> ~/c/py-launch-blueprint  branch fix/ci  dirty
```

`--json` (R7.2 open-by-default, additive-only): array of match objects
`{name, path, kind, worktree_of, origin, default_branch, branch, dirty,
last_commit, tooling[], source: "local"|"remote"}`. Errors under `--json` are a
single object `{"error": {"code": "...", "message": "..."}}` on stderr (R7.8);
codes are `not_found`, `auth_required`, `remote_lookup_failed`,
`config_error`, `index_unavailable`, and `conflict`. A rate limit is reported as a stderr
diagnostic and, if it ultimately defeats the lookup, surfaces as
`remote_lookup_failed` — there is no distinct `rate_limited` code (R10.7
deviation, waived in `CONFORMANCE.md`).

With an index configured, `find` matches also carry `indexed` (`true`, `false`,
or `null` when that is unknown: the index is unusable, or the repo has no GitHub origin), `auto_add` (not indexed, and its owner is
in `auto_add_owners`), `labels[]`, `summary`, and `topics[]`. Index hits have
`source: "index"`, `full_name`, `url`, `clone_url`, `languages`, and `path`, which is the best
local copy or `null`. `index --json` prints whole entries; `index --unindexed
--json` prints `{full_name, description, url}`. In text output a local match gains
one `index` line, and `index` prints
`full_name [labels] | summary | topics | languages | url`.

## Repo index (optional)

- **Refresh:** `git fetch`, limited to 5 seconds and unable to prompt, then a
  fast-forward. It never stashes, resets, rebases, or switches branches. If it
  fails, the local copy is used and its age goes to stderr.
- **No refresh for a local name match:** that path uses the network only with
  `--refresh`. It also lists an index entry of the same name from another owner.
- **Matching:** every query word must appear in the name, description, summary, or
  topics, ignoring case and treating `-`, `_`, and spaces alike. A query of the
  form `owner/name` matches the owner and name only.
- **Ordering:** exact names first. Archived, placeholder, and test repos last.
- **Never changes entries and never clones.** A refresh only fast-forwards the
  clone and records the time in its git directory. An index that is not
  downloaded is reported.
- **Unreadable entries** are skipped with a warning, and a miss is then
  incomplete (exit `1`).
- **`--unindexed` for a personal account** warns that private repos are missing,
  because GitHub's `users/<name>/repos` endpoint returns only public ones.

## Networked tier (§10, applicable subset)

- Auth: delegated entirely to `gh` — no tokens touched (R10.1 N/A beyond the
  exit-`4` mapping when `gh auth status` fails).
- `find` remote tier 1: **Search API with server-side name filtering**
  (`search/repositories?q=<query>+in:name+user:<owner>…` — multiple `user:`
  qualifiers OR together and match both user and org accounts). Pages until
  every match is collected, since a truncated first page would let a repo
  that exists be reported as a clean miss; GitHub caps search at 1000
  results, and hitting that cap warns on stderr rather than silently
  truncating.
  Tier 2 (search unavailable): per-org enumeration, failures tracked per org
  and surfaced as the degraded exit `1` — never silently swallowed.
- Enumeration (`org`, tier 2): REST page loop `per_page=100&page=N` until
  `--limit` is reached (R10.3: `--limit` caps the total; backend pages
  fetched as needed); truncation warning on stderr when more exist.
  `transport = "graphql"` opts into `gh repo list` instead.
- Rate limits (R10.7): detected **authoritatively** via `gh api rate_limit`
  (`resources.search/core/graphql.remaining == 0`) — never by matching error
  prose — reported on stderr, and trigger one cross-transport retry.
- TLS, retries, idempotency: owned by `gh` (R10.5/R10.6 N/A — no direct HTTP).

## Not-found ladder (`find`)

1. **One case-insensitive substring pass** over every repo in the configured
   roots (incl. group dirs and nested copies). A repo matches when its
   directory name contains the query; a worktree matches on that *or* on its
   **main repo's** name, since worktree directories are usually named for
   their topic or branch (`~/wt/<repo>/<topic>`) and would otherwise be
   invisible to a search for the repo itself. There is no separate exact-match
   tier: an exact name does not short-circuit, so `find difftree` returns
   `difftree`, `difftree-action`, and `difftree-action-test` together,
   deterministically ranked (kind → root order → depth).
2. No second widening pass — the configured depth (3 by default) already
   reaches group subdirectories and nested copies in the first scan, and the
   search never leaves the configured roots.
3. Repo index, when configured. An exact name match ends the search. Otherwise
   the remote search still runs, so a partial hit cannot hide another repo, and
   results are labelled by source. If GitHub cannot be searched, the index hits
   are printed with a warning and exit `0`.
4. Remote (unless `--no-remote`): one name-filtered Search API call across
   all configured owners; per-org enumeration only if search is unavailable.
5. Miss: exit `3` with a message naming what was searched; stderr prints the
   exact `git clone` command when the name resolved remotely-only, else 2–3
   bounded suggestions (other roots to add to config, `repo-finder init`
   hint). A partially-failed remote search exits `1` instead — "couldn't
   fully check" is never reported as "absent".

# repo-index-update: CLI interface spec

The second script of this plugin, installed as its own skill. It changes index
entries; `repo-finder` only reads them. Same profile, tier, config lookup, and
global flags as above. It needs an `[index]` section, except for `facts`.

| Command | Purpose |
|---|---|
| `facts <owner/name>...` | Print `[{github, readme_sha, readme_excerpt}]` as JSON; the excerpt has at most 4000 characters |
| `add <owner/name> --summary S --topics a,b --kind K` | Add one draft entry |
| `add --from FILE` | Add several in one commit, from a JSON array of `{full_name, summary, topics, kind}` |
| `edit <owner/name> [--summary S] [--topics a,b] [--kind K] [--override-reviewed]` | Change curated fields. `readme_sha` is updated only with `--summary` |
| `review <owner/name>...` | Mark entries as approved by their owner. Prints the summary, topics, and kind that it locked; with `--json`, `{"reviewed": {"<owner/name>": {"summary", "topics", "kind"}}}` |
| `check` | Print `{unindexed, renamed, outdated, inaccessible}` as JSON; change nothing |
| `refresh [<owner/name>...]` | Update GitHub facts, for all entries by default; never changes `curated` |

| Exit | Meaning | Error codes |
|---|---|---|
| `0` | Done, already indexed, or nothing to change | |
| `1` | Runtime failure; nothing was recorded unless the message says that the result is unknown | `push_rejected`, `push_conflict`, `push_failed`, `git_failed`, `private_into_public`, `index_unavailable`, `entry_conflict`, `remote_lookup_failed`, `config_error` |
| `2` | Usage error, including an invalid summary, topic, kind, or draft file | |
| `3` | Repo not on GitHub, or not in the index | `not_found` |
| `4` | `gh` is not signed in | `auth_required` |
| `5` | The entry is reviewed and locked | `entry_reviewed` |

**Publishing.** Ask the server for its default branch, fetch, create a temporary
detached worktree there, apply the change, commit only the affected files, and push without force.
If the remote branch moved, start again, at most three times. If it did not move,
stop and show git's message: `push_rejected` when the server refused the push, and
`push_failed` otherwise. The temporary worktree is
removed afterwards, with a warning if git cannot remove it, and the clone is fast-forwarded when it can be.

**Identity.** Entries match on `github.id`, so `add` is a no-op for an indexed
repo under any name, and `refresh` moves the file of a renamed one. A file whose
location does not match its `github.full_name`, or that is behind a symbolic link,
is reported and never used or changed.
