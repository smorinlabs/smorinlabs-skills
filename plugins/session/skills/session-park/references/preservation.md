# Preservation and verification

## Repositories

Before writing, follow local repository instructions. Check fetch and push URLs privately, redact embedded credentials, use HTTPS for new GitHub remotes and respect the user's remote policy. Never print the environment. Do not change an existing remote to park work.

For each relevant checkout use read-only probes. In these examples `repo` is the absolute checkout path. Inspect the paths locally before summarizing, since names can be sensitive.

```sh
git --no-optional-locks -C "$repo" status --porcelain=v2 --branch --untracked-files=all --ignored=matching
git -C "$repo" worktree list --porcelain
git -C "$repo" for-each-ref --format='%(refname) %(objectname) %(upstream)' refs/heads
git -C "$repo" stash list --format='%gd %H'
git -C "$repo" submodule status --recursive
```

Inspect both staged and unstaged changes including deletions. Check ignored directories recursively where relevant, with sizes and rebuild sources. Check each linked worktree, nested repository, submodule and external object store separately. A submodule pointer or Git LFS pointer alone cannot prove its content is available. Check for conflicts and operations in progress. Do not disturb another session's index or switch its branch.

Check the actual hosting service for owner, access, visibility, default branch, push destination, branch policies, related pull requests and checks. Compare every relevant branch with live remote references, including local branches with no tracking configuration. A different tip can still contain the commit. Verify ancestry with available objects or the host comparison API before drawing conclusions. Mark inaccessible or ambiguous state unknown.

### Choose the destination

| Evidence | Default recommendation |
|---|---|
| Existing authorized repository under the user's control | Reuse its suitable remote. Confirm a public audience is appropriate for new material. |
| External upstream | Prefer an existing controlled fork or propose one when permitted. Keep the upstream relationship. Public forks remain public. Private forks can disappear with upstream access. Record remaining dependencies. |
| Employer, client, private upstream, or unclear ownership | Check organizational policy and permitted storage. Write access alone does not mean control or permission to copy. Never export to personal storage without authorization. |
| No Git history or no remote | Search for the existing destination first. Otherwise propose Git initialization if needed and a private repository with confirmed owner and name. Verify visibility before pushing anything. |

Review the intended file list and outgoing history for sensitive, large or unrelated data. Pause affected writes on mixed ownership, accidental deletion, credentials or unclear publication rights. Preserve the source and name the gap without exposing contents.

- **Suitable feature branch** — keep its history. Stage only reviewed paths or hunks, inspect the staged result, commit meaningful remaining changes and push the exact branch without force. Set tracking for a new branch when appropriate. Record failed or skipped tests.
- **Default branch, unpublished commits or detached HEAD** — preserve the actual local starting commit on a descriptive branch before synchronization. Preserve edits and staged intent in the authorized isolated checkout. Check they survived before changing anything in the original. Never reset the original to create a clean baseline.
- **Stashes or experiments** — inventory individually. If needed, restore each on its original base in an isolated checkout and save meaningful state on separate named branches. Leave original stashes in place. Verify each tip.
- **Already preserved** — no redundant commit, branch or issue. Draft pull requests are optional. No automatic merge, deploy, rebase, forced push or branch deletion.

## Research and assets

First decide **who may see each item**, then decide where it belongs. Check existing research indexes, decisions, issue attachments, scripts, raw observations, supporting data and external notes. Record the motivation and conclusion even when the detailed material lives elsewhere.

| Case | Action |
|---|---|
| Stable existing evidence | Verify access, summarize and link its exact version. |
| Durable findings fit maintained documentation | Propose a concise update through the normal review path. |
| Standalone notes are shareable but would clutter the repository | Use a secret gist per topic under the [interim file rules](interim-files.md). |
| Exploratory material depends on unfinished code or is limited to repository readers | Prefer an unmerged branch such as `research/cache-trials`. Link directly to its commit and files. A separate branch provides no privacy. |
| Bulky or restricted material, or research outside repository scope | Offer a reviewed ZIP archive in approved access-controlled storage or a suitable private release. ZIP alone adds no confidentiality. |
| Unclear policy, audience or destination | Ask which destination is acceptable, explaining audience, size, trade-offs and recommendation. Keep originals pending a decision. |

Approval to save code alone never settles where raw research goes. Exclude secrets, private metadata, unrelated drafts and unnecessary transcripts. Check redistribution rights. Keep the full record within the narrowest required audience. Do not leak sensitive names through pointers on a public branch.

Keep original files untouched. Compare the cost, determinism and availability of regeneration. Record exact sources, tool versions, revisions, checksums and rebuild steps for reproducible files. Back up trained models, original data, local databases and nondeterministic media as appropriate. Use consistent database exports, never a live partial copy.

Prefer approved artifact storage or an appropriate GitHub release. Check visibility, tag automation and release workflows first. Avoid unintended deployment or changing the project's latest release. Use a separate authorized destination when necessary. For releases, prepare a draft, verify all attachments, then publish only with authority. Never silently replace an existing asset. On retries compare the inventory and resume missing parts.

For archives, retain relative paths and dependencies. Record purpose, source, order and reassembly instructions for split files. Keep original-file and transport manifests separate. Verify the downloaded parts, reassemble and test extraction in an isolated location with safe archive handling. Verify the restored files against the original manifest. Also check any required permissions, metadata, links or application behavior separately.

## Verification

Use Python 3.11 or later. Resolve [park_check.py](../scripts/park_check.py) from this reference's real location, including after a standalone copy. Set `check` to its absolute path. The helper outputs JSON and never stages, uploads, deletes or writes files. Keep filenames private. Exit 0 means that specific check succeeded, 1 means a difference, and 2 means the check could not be completed.

**Branch.** Set `remote` to the authorized named remote whose fetch URL identifies the destination, `branch` to its short branch name and `commit` to the full intended commit ID. For a differently configured push URL, first identify a read route to that actual destination. This checks the live branch tip, not local edits or visibility.

```sh
python3 "$check" branch "$repo" "$remote" "$branch" "$commit"
```

**Artifacts.** Let `source` be an isolated tree of reviewed regular files. In an approved save, store the inventory at a new private path outside that tree, represented by `manifest`. Use a fresh path for each changed snapshot. Keep the trusted manifest independently of unverified uploads.

```sh
(umask 077 && set -C && python3 "$check" manifest "$source" > "$manifest")
```

Check exit status before using any output. Compare the host's actual file list, sizes and available digests with the expected upload inventory, including any manifest uploaded alongside it. Check release state separately. Given an independently restored directory `restored` containing just the payload, compare every file, including extras.

```sh
python3 "$check" verify "$manifest" "$restored"
```

Use stable, trusted directories. Empty trees, symlinks, special files, incomplete reads and malformed manifests block verification. The helper checks bytes and relative file names, excluding empty directories and file metadata. A second copy made from local originals cannot prove an upload.

- **Standard** — check live branch tips, reachable evidence, tracker contents and remote inventory. Report unproven bytes or access as gaps.
- **Thorough** — also retrieve and verify the assets against the trusted manifest. Required before any approved deletion of unique originals.
- **Full reproduction** — also use a fresh checkout, restore inputs, run the relevant build or tests and compare results. Request this when regeneration is uncertain. Record exact mismatches even if the build reports success.

If a helper or service is unavailable, use equivalent independent evidence or leave the item unverified. Never treat a successful command alone as proof that the entire project is parked.
