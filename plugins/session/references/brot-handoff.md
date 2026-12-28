# Optional Brot session handoffs

Load only the section for the current task. Skip shell integration silently
when Brot is absent. Never require installation, a hook repair, a migration, or a
reply from another session to finish the main task.

## Status from existing context

For `session-status` use only facts already in the conversation. Run no
commands and write nothing. Attribute completion to the reporting worker
and the specific artifact it used. Match the repository and object to the
present task. For a reused name or ID, require evidence in the conversation
that `current_lifetime` and `current_registration` are both true for this
receipt on the present object. Without it, report the earlier work and
leave current completion unknown. A receipt, claim or assignment alone
never means the artifact was removed. Report pending cleanup separately,
including the responsible session and any known blocker.

## Discovery for shell-capable skills

Probe once per invocation, reusing the result across nested skills. Read
`brot --version -o json` and look for `handoff-v1` in `capabilities`. Check
the actual capability even if two binaries report the same version.

- Treat a nonzero exit, invalid JSON or a missing `capabilities` list as a
  failed discovery. Use the unavailable-registry fallback below.
- Without that capability in a valid list, use only read-only discovery and ordinary
  owner cleanup below. Include completion, actor, reason and evidence in the
  session's handoff text. Keep another live session's artifacts. Older targeted
  cleans can miss the ownership check. Never test authority by attempting one.
- If the database is locked, unavailable, behind (`BROT501`), or an answer
  fails to parse, say `⚠ couldn't check brot tracking` once. Keep uncertain
  artifacts, preserve a text handoff and continue other work. Avoid repeated
  retries. A known tracked item stays tracked even if Brot later disappears.
- In nested sessions inspect `brot session current -o json` before relying
  on the caller. `ambient_harnesses` lists competing variable names. Use
  the current worker's verified `--session <harness>:<id>` or a command-local
  `BROT_SESSION` for discovery and action. An explicit `--session` can
  make status view-only. Never copy the parent's environment or act under
  its identity. If uncertain, keep the item and record a text handoff.
- With `handoff-v1`, use `brot handoff list -o json` for my objects and
  handoffs. For an inherited object outside that list, inspect its exact ID
  with `brot handoff list <obj> -o json`. Read `ownership`, then each
  `objects[]` entry's `caller`, `owners`, `owned`, `can_delegate`, `receipts`
  and optional `candidate`. `owners` lists direct registrations and
  adoptions. `owned` includes verified continuations. A worker can report
  before its first registration.
- Read `brot status --repo <repo> --details -o json` for **each** repository
  in scope. Compare `items[]` by type and exact locator. Resolve paths with
  `realpath`. Get the Git common directory with
  `git rev-parse --path-format=absolute --git-common-dir`. Match a worktree
  by `<path>?repo=<common-dir>`, a local branch by
  `<common-dir>#refs/heads/<branch>`, a remote branch by that ref plus
  `@origin=<remote-url>`, and a PR by URL. Check the actual remote name.
  Never conflate local and remote refs. A path-name collision, missing
  evidence, or ambiguous match means 🔒 Keep. Confirm object details with
  `brot object view <obj> -o json`. A verified empty repository inventory
  allows the ordinary Git workflow for genuinely untracked artifacts.
- A missed hook does not require adopting or re-registering an existing
  object. If nothing was ever tracked, keep portable evidence. Register new
  work only when the session truly created it and tracking is authorized.

## Brief for spinoff or handoff

Discovery is read-only. Include the repository URL, full branch ref, tip
commit, PR URL if known, worktree dependency, what the worker may do, and
who should clean up. A fresh worktree created after the brief may have no
ID yet. Ask the worker to rediscover it locally. Mark any `obj_`, `act_` and
`ses_` identifiers as same-machine hints. Re-resolve from Git on a different
machine. Do not copy the database or treat a local ID as portable authority.

For shared artifacts, include this close-out instruction in the brief
itself. The worker may never invoke another skill. Adapt it to the assigned
scope and omit it when Brot is absent.

> When you finish using the artifacts, report what you finished, your
> session, the reason, evidence and any cleanup still due. At authorized
> close-out, if local Brot supports `handoff-v1`, use your own session and
> verified local IDs even if a hook or assignment was missed. For reporting
> alone, use `brot handoff complete <IDs> --reason "<why>" --evidence "<proof>"`
> and verify the receipt for each ID. If tracking is unavailable, the IDs
> are uncertain or writes are outside scope, include those facts in a
> written handoff and continue. A receipt grants no cleanup permission.

An owner who is explicitly delegating may separately record
`brot handoff assign <obj> --to <worker-session> --reason "<task>"` once
the exact worker is known. The owner can withdraw with
`brot handoff revoke <obj> --reason "<why>"`. Neither is a prerequisite
for launch. Never write during a survey, dry run, status request, or brief
composition. Never delay launch awaiting registration. For shared work,
name all remaining users and keep existing holds in place.

## Completion and retrospective responsibility

At authorized close-out, record only the exact IDs used by this worker.
The example assumes the ID and merge evidence have been verified locally.
Use short factual reasons and omit secrets.

```sh
brot handoff complete obj_12 --reason "Finished the assigned fix" \
  --evidence "PR 42 merged and tests passed" -o json
```

For each `objects[]` entry match `recorded` to `receipts[].id`. Verify `actor`,
`op`, reason and evidence. Check `current_lifetime` and `current_registration`
before interpreting an older receipt as applying to the present object.
Retries by the same actor for the same state reuse the receipt. A parent
can inspect it with `brot handoff list obj_12 -o json` or in `brot session
report -o json`. Verify all other users have finished and check live state
before cleanup. A worker who crashed or a missing hook proves nothing about
completion. One worker cannot release another worker's hold.

When cleanup is the agreed task, `claim` records completion **and** offers
to clean. It can follow a missed handoff. Use the following form only for a
user instruction naming the exact targets. Substitute the full verified PR
head commit for `$tip`. A merge commit is a different commit.

```sh
brot handoff claim obj_12 --reason "User assigned cleanup of this worktree" \
  --evidence "PR 42 merged at the verified head" --head "$tip" \
  --on-behalf-of user -o json
```

| Effective `clean.ownership` | Worker behavior |
| --- | --- |
| `strict` | Record `complete` and leave cleanup to the owner or an authorized successor. |
| `balanced` (default) | A sole owner can assign the worker. A specific user instruction can substitute for an assignment. |
| `permissive` | An evidence-backed claim can proceed without either. All Git and consent checks still apply. |

Omit `--on-behalf-of user` without that user instruction. It records an
assertion, never independent proof. If `recorded` is not this worker's
`candidate`, read `deferred`, report completion and leave cleanup pending.
A worker giving up a previous claim uses `complete` to release it. For an
interrupted or wrong assignment the owner or a verified continuation can
revoke or reassign. An eligible replacement can claim after the previous
worker ends. A missed end hook needs positive evidence of inactivity.
If Brot cannot establish it, record completion and leave cleanup pending.
Never use claims to resolve ambiguity about active co-owners, parallel work,
changed paths, or unrelated files.

If an authorized cleanup stalls on an outdated machine check, such as an
already merged PR, use `brot blocker evaluate --object <obj>` on that
exact Git item. Verify the result and retry the claim once if the check
passes. Never evaluate every session, release another user's hold or
validate a target to bypass a refusal. A verified continuation can release
its own hold. Otherwise leave the completion visible and continue.

## Cleanup through session-loose-ends

Preserve the skill's release conditions, evidence, and per-item confirmation.
Before consent, show a proposed claim or adoption as its own action if
needed. Group approval never includes a takeover. No tracked artifact goes
through raw Git cleanup, even on a refusal.

- Inspect `K401` in `items[].checks[]` for ordinary disposal authority.
  An ordinary owner needs a passing check. A worker's claim can authorize
  only the exact targeted Git preview and cleanup. It leaves `K401` and
  sweep scope unchanged. If a check is missing or ownership is unclear,
  keep the object.
- Compare `object.orphaned` from the object view with `workspace_orphans[]`
  from `brot session report --repo <repo> -o json`. The report includes
  current liveness checks. Verify that nobody is using the object.
  Before proposing or performing adoption for reconciliation, verify
  `merged=true` for the exact PR through the forge. If it is unmerged or
  unverifiable, keep the object and leave ownership unchanged. Obtain
  explicit per-item consent before `brot object adopt <obj>` and recheck
  ownership afterward. A human registration needs explicit user approval
  for adoption, recorded with `--on-behalf-of user`. A missing hook alone
  never establishes abandonment.
- A merged PR or absent branch/worktree still listed as active needs
  `brot reconcile --open-only --dry-run -o json`. Verify `merged=true` and
  a nonempty change set limited to the named items after any approved
  adoption. Show the entire set as one row. Only then run the approved
  `brot reconcile --open-only`. An empty set is a no-op. A worker claim
  never delegates reconciliation.
- For a present object inspect `brot skill view cleanup -o table` and
  `brot object clean <obj> --dry-run -o json`. Show the exact plan, effects,
  `clean.effective_policy`, backup, refusals, and any ignored paths that would be
  lost, including whether they are archived. Check for databases, nested
  repositories, staged changes, untracked files, active jobs and stacked PRs.
  A checked-out branch waits until the worktree is cleared. Then redo the
  branch preview and verify ancestry against the default branch.
- A claim requires a clean worktree in `archive` mode or a branch in
  `backup-ref` mode, fresh merge evidence and the reported tip. No force,
  hard deletion or overrides. Recheck the approved preview immediately
  before execution. Bind the matching `clean.plan_fingerprint` to
  `brot object clean <obj> --yes --expect-plan <fingerprint>`, with the same
  mode and identity. Follow any additional `clean.policy` consent rules.
  A new note or status refresh can invalidate the preview. Obtain a fresh
  one before retrying. Changed targets or new effects need fresh review.
  A claim never authorizes restore, purge or a deletion without backup.
  No mass sweep.
- Ordinary owner cleanup follows the installed guide's consent flags.
  After any dependency clears and immediately before execution, repeat
  `brot object clean <obj> --dry-run -o json` with the same options and
  identity. Compare the entire plan, including ignored paths, to the
  approved preview. Stop on refusal. Any change requires fresh approval.
  Use `--on-behalf-of user` for explicit approval only. Never infer a force
  flag. For an explicit owner request to override a named overridable
  refusal, preview only that target using `--force-agent --override <key>
  --reason "<user request>"`. Show all effects. Stop at a new refusal or
  unapproved loss. A non-overridable refusal always stands.
- Verify the exact Git result and the registry independently. Re-read the
  object and repository status. A matching `cleaned`, `quarantined` or
  verified `gone` state is evidence. Report failed checks, recovery
  instructions, or deferred cleanup honestly. Leave the main work free to
  finish.
