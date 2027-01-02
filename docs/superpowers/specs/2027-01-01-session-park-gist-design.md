# Session Park: Gists for Interim Files — Design

**Date:** 2027-01-01
**Status:** Approved 2027-01-01

## Intent

Parking a project produces interim material: options compared, experiment
notes, draft plans. Committing it makes a repository noisy. Leaving it out
loses the reasoning. `session-park` should offer a GitHub gist for material
that is shareable but does not belong in the repository, and keep private
material out of both gists and public repositories.

Today the skill only warns about gists: "Use gists only for explicitly
approved, shareable material." It does not say when to choose one, or how to
save, update or verify it.

## Goals

- Keep `PROJECTS.md` short: next step, decision outcome, one-line reason, link.
- Keep the detail behind decisions recoverable from another machine.
- Never place private material in a gist or a public repository.

## Non-goals

- Replacing the recovery record. It stays in the project's existing tracker.
- Requiring a private parking repository. It is optional.
- Storing large or binary files in gists.
- Changing `park_check.py`, build cleanup or tab closure.

**What would make this a failure:** private data reaches a gist, or work can no
longer be resumed because a gist was deleted.

## Approaches

| Approach | Trade-off | Outcome |
|---|---|---|
| 1. Gist as a supporting file store | Quiet repository and one place to resume from. Adds links to maintain. | **Chosen** |
| 2. Gist as the whole recovery record | Least repository noise. Easy to lose, and cannot hold anything private. | Rejected |
| 3. Private repository for everything | Strongest privacy. Collaborators cannot open the links. | Rejected as the default |

Approach 1 was chosen with a private GitHub repository as the optional home for
private material.

## Design

### Routing

For each item ask "Would it be acceptable if this became public?", then "Does
it belong in the repository long term?"

| Acceptable if public? | Belongs in repository? | Destination |
|---|---|---|
| Yes | Yes | `PROJECTS.md`, project file or existing tracker |
| Yes | No | A secret gist for that topic |
| No, or unsure | Either | Approved private storage |
| Credential | Never | Not saved. Record how to retrieve it. |

A secret gist is unlisted, not private: anyone with the URL can read it. A
public `PROJECTS.md` is not private either. Material from a private, employer or
client repository counts as "No" unless its owner has approved publication.

The skill currently prefers an unmerged research branch for exploratory
material. That stays the choice for material that depends on the code, or that
only the repository's readers may see. Gists take standalone text notes.

### Gist steps

1. **Propose.** List the exact files, the audience and the destination as a
   numbered preservation action. Review the contents for private data first.
2. **Approve.** Every upload needs approval of its file list, including updates
   and runs with `--save`. Copies and old revisions can outlive a deletion.
3. **Save.** Create one secret gist per topic, such as a decision or an
   experiment, never `--public`. A project can have several. A new topic gets a
   new gist. If a topic that already has a gist changes, update that gist so its
   link stays valid.
4. **Verify.** Clone it to a new directory, compare the files with the approved
   originals, and compare the commit with the latest revision GitHub reports.
   `--verify` checks only the revision and that the gist is still secret, using
   metadata requests, because that mode avoids downloads.
5. **Link.** Record each gist's URL and exact revision beside the question,
   decision or experiment it supports. No separate list of gists is kept.

Gists hold a flat list of files, so names must be unique without directories.
If `gh` is missing or lacks the `gist` permission, report the gap and offer the
research branch.

### Park ID

Every parked project has an ID built from names that are already unique:

| Recovery record | Park ID |
|---|---|
| `PROJECTS.md` | `smorinlabs/smorinlabs-skills/P92` |
| GitHub issue | `smorinlabs/smorinlabs-skills/issue-45` |
| Linear issue | `linear/<workspace>/ENG-123` |

`P92` alone is not enough, because every repository numbers from `P01`. There
is no central registry. Before first use, check that the ID is free:

- fetch the default branch and confirm no other project uses the `P##`
- look for an existing private folder or gist with the same ID, and confirm it
  describes the same project before reusing it

The ID is fixed once used. If the project is renumbered or the repository is
renamed, keep the old ID and record it in the recovery record.

### Finding saved material later

1. **Recovery record first.** Every gist is linked from it. Nothing counts as
   preserved until its reference is saved there and read back.
2. **Park ID as the fallback.** Each gist description is
   `[session-park] <park ID> <topic>`, and each private folder path is the park
   ID. This finds an upload whose link was never saved, for example after an
   interrupted run.

Each gist and private folder also links back to the recovery record. If the
source repository is private, use a neutral label in the gist, not its name.

Use the one tracker the project already has: `PROJECTS.md`, Linear or GitHub
Issues. With none, propose a `PROJECTS.md` entry. If the user does not control
the repository, or there is no repository, propose the `README.md` in the
project's private folder as the recovery record.

### Cleanup when the work is finished

Each gist starts with this notice, and the recovery record carries a matching
unchecked task, because whoever finishes the work may never open the gist:

```text
Temporary session-park notes for <park ID>.
Recovery record: <link>
Delete this gist once the work is completed and published, and any
conclusions worth keeping are in the project's permanent docs.
```

Before deletion, confirm the work is merged or released, as the project
defines published. Confirm lasting conclusions are in the repository. Ask the
user, delete the gist, then replace its link with the date it was removed.
Abandoned work follows the same steps once the user says it is abandoned. A
private folder gets the same notice and task. Deleting it leaves its contents in
that repository's Git history.

### What goes where for a decision

```text
PROJECTS.md   Decision: use SQLite, for offline support. Details: <gist link 1>
              Experiment: sync prototype failed on conflicts. Notes: <gist link 2>
Gist 1        database-choice.md: options, trade-offs, evidence
Gist 2        sync-prototype.md: method, results, dead ends
```

The outcome, its reason and the next action always stay in the recovery record.
If a gist disappears, supporting detail is lost but work can resume.

### Optional private parking repository

- Offered only when an item needs private storage and no approved place exists.
- The suggested name is `parked-work`, under the user's own account, with one
  directory per project, named by its park ID. The user confirms the owner and name.
- Created only after approval. Private visibility is checked before every push.
- If declined, the item stays local and is reported as **not preserved**.
- A public record says only that private context exists in the owner's private
  parking repository. It does not name the repository or describe the contents.
- Employer and client material follows that organization's storage rules and
  never goes here without authorization.

## Files to change

| File | Change |
|---|---|
| `plugins/session/skills/session-park/SKILL.md` | Replace the gist warning in step 2 with the two questions and a link to the routing rules |
| `.../references/preservation.md` | Add routing, gist steps and the private repository |
| `.../references/recovery-record.md` | Split decision outcome from supporting detail |
| `docs/skills/session-park.md` | Describe the new destinations |
| `tests/test_session_park.py` | Check that the privacy rules are present in the shipped skill |
| `PROJECTS.md`, `RELEASE-NOTES.md`, plugin manifests | Tracking, version bump and regeneration |

## Acceptance checks

Run the skill against a disposable public-repository project containing two
shareable notes on different topics, one private note and one fake credential:

- the plan sends each shareable note to its own secret gist, linked beside its topic
- the private note is offered private storage, and declining reports it as not
  preserved
- the credential's value appears in no output or destination
- a second park updates the gist for a changed topic and creates one for a new topic
- a fresh agent can find the next action without opening a gist
- with a link removed from the record, the gist is still found by park ID
- two projects numbered `P01` in different repositories do not collide
- finishing the work prompts for cleanup, and nothing is deleted without approval

Creating the test gists needs the user's approval. Delete them afterwards.

## Calls made while writing this

- Approval is required for every gist upload, including with `--save`.
- The suggested private repository name is `parked-work`.
- Public records do not name the private repository.
- Research branches remain for code-dependent or reader-restricted material.
- The park ID is derived from existing names instead of a central registry.
- Cleanup of finished work always asks before deleting.
