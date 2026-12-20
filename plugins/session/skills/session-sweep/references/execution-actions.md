# Phase 2 — Safe Numbered Execution & Delegation

Phase 2 runs **only after** the user selects specific window numbers (`#2, #3, #8`) or a bucket from the verified Phase 1 report.

## Step 0 — Mandatory freshness gate (`G6`)

Before any mutation, run:

```sh
"$SWEEP_CLI" check-fresh --verified "$SWEEP_DIR/verified.json" --indices "<selected>"
```

- **Exit 0 (`drifted == []`):** Proceed on `safe_to_act`.
- **Exit 1 (any window drifted):** Stop on every drifted window, report its exact `changes` list (e.g., new transcript turn, PR merged elsewhere, git HEAD moved, window already closed), and act only on the verified `safe_to_act` subset unless the user explicitly asks to re-audit the drifted window.

## Bucket 1 — Safe to close

1. Verify none of the target `window_id` values matches the current analysis window (`REX_BLOCK` / `rex whoami --json`).
2. Close each window by exact full IDs (never by label):
   ```sh
   rex window close -s "<session_id>" "<window_id>"
   ```
3. For any session whose remaining window count drops to `0` (verified via `rex window ls -s "<session_id>" --json`), kill the empty session:
   ```sh
   rex session kill "<session_id>"
   ```
4. Never delete files, worktrees, or branches when closing Bucket 1 — preserve any shared directories noted in caveats.
5. Print a final verification tally (`rex ls --json` session + window count).

## Bucket 3 — Only cleanup left

1. **Backup first (`G6`):** For any dirty worktree requiring `--force` or any `stash drop`, run:
   ```sh
   "$SWEEP_CLI" backup-dirty --out-dir "$SWEEP_DIR" --worktree "<path>"
   "$SWEEP_CLI" backup-dirty --out-dir "$SWEEP_DIR" --stash-repo "<repo>" --stash-ref "stash@{0}"
   ```
   `backup-dirty` writes unique `0600` binary `.patch` diffs (handling unborn branches via git's empty tree and `--binary --include-untracked` for stashes) plus a companion `0600` `.tar.gz` archive containing actual untracked file contents when untracked files exist. Confirm the backup artifacts exist and cover all tracked + untracked changes before proceeding.
2. **Close target Rex windows first** so no running agent holds a CWD handle on worktrees about to be removed. Kill any session that reaches `0` windows.
3. **Verify stuck child pollers exited:** If `anomalies` recorded long-running child pollers (`stuck_poller`), check `ps -p <pid>` after closing the window; only terminate reparented orphans matching the verified command.
4. **Remove worktrees and branches cleanly:**
   - Clean worktree: `git -C <repo> worktree remove <worktree>` (use `--force` only after step 1 backup and user selection).
   - Merged branch: prefer `git -C <repo> branch -d <branch>`. Use `-D` only when the branch's PR was verified `MERGED` (e.g., squash/rebase merge whose commits aren't reachable from local `main` yet), OR after verifying zero unpushed local commits exist beyond a closed/superseded PR's head (if unpushed local commits exist on a `CLOSED`/unmerged PR branch, save a backup bundle/patch and obtain explicit user confirmation before force-deleting).
   - Remote branch: delete via `git -C <repo> push origin --delete <branch>` only when the PR is verified `MERGED`.
   - Fast-forward the main checkout only when it is clean and checked out to the default branch (`git -C <repo> fetch origin --prune && git -C <repo> merge --ff-only origin/<default>`).
   - Run `git -C <repo> worktree prune` per cleaned repo.
5. **Brot reconciliation:** If `global_caveats` reported stale `brot.db` entries, offer `brot doctor --fix` once cleanup completes (do not run without user confirmation).

## Bucket 2 — Only merging left

Delegate every existing PR to `pr-merge-flow` (`mode: merge`, honoring each repository's merge settings — never `--squash` when `allow_squash_merge: false`).

1. **Isolate checkouts:** Work exclusively inside each PR's own linked worktree. Never touch a primary checkout occupied by another active session.
2. **Handle `2b` (`ONLY_MERGING_PREP`) items without a PR yet:** When `merge_prep_reasons` reports no open PR yet (local commits or uncommitted work on a feature branch), inspect the branch inside its isolated worktree, commit/push any verified ready changes, open the PR with `gh pr create` (or pause and report back to the user if commit scope or PR framing needs a decision), and only then delegate the created PR to `pr-merge-flow`.
3. **Parallelize independent PRs; serialize coupled PRs:**
   - PRs in different repositories or non-overlapping non-migration branches run safely in parallel.
   - PRs listed in `collisions.migration_collisions` (or stacked in the same repo) must merge sequentially so each subsequent PR rebases onto the updated `origin/<default>` with cumulative schema constraints and clean migration numbering.
4. **Post-merge cleanup stays gated:** Present `pr-merge-flow`'s mandatory inline C-numbered post-merge cleanup survey (including worktrees, local/remote branches, and Rex tabs) for explicit confirmation rather than silently deleting them.

## Bucket 4 — Blocked on questions

- Walk through selected items one question at a time via `question-walkthrough`, or route open pane questions into `dex-orchestrate` when the user asks to answer in Dex.

## Buckets 5 & 6 — Manual steps & Active

- Leave open by default. If Bucket 6 carries an `active_churn_alerts` warning (e.g., high commit count / long elapsed review loop), surface the pane's current state and ask before interrupting.
