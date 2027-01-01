# Interim files: gists and private storage

Use this when saved material does not belong in the project's repository. The recovery record stays in the project's tracker and always holds the next action, each decision's outcome and its reason. Everything here is supporting detail.

## Routing

For each item ask “Would it be acceptable if this became public?”, then “Does it belong in the repository long term?”

| Acceptable if public? | Belongs in repository? | Destination |
|---|---|---|
| Yes | Yes | `PROJECTS.md`, project file or existing tracker |
| Yes | No | A secret gist for that topic |
| No, or unsure | Either | Approved private storage |
| Credential | Never | Not saved. Record how to retrieve it. |

A secret gist is unlisted, not private. Anyone with the URL can read it, and linking it from a public page publishes it. A public `PROJECTS.md` is not private either. Treat material from a private, employer or client repository as “No” unless its owner approved publication.

Gists hold standalone text notes. Keep material that depends on unfinished code, or that only repository readers may see, on a research branch. Send large or binary files to artifact storage.

## Park ID

Identify the project by where its recovery record lives.

| Recovery record | Park ID |
|---|---|
| `PROJECTS.md` | `octo-org/octo-app/P92` |
| GitHub issue | `octo-org/octo-app/issue-45` |
| Linear issue | `linear/octo-team/ENG-123` |
| Private folder `README.md` | `parked/image-comparison` |

`P92` alone is not unique, because every repository numbers its own projects. Before first use, confirm on the live default branch that no other project has that number. Look for an existing gist or private folder with the same ID and confirm it describes the same project before reusing it. Write the ID in the recovery record. Never change it, even if the project is renumbered or the repository is renamed.

If the repository or Linear workspace is private, its name must not appear in a gist. Use a neutral label there instead, made of `private-` and eight random hexadecimal characters. Save the label in the recovery record before uploading. Leave the recovery link out of that gist's notice.

## Gists

Create one gist per topic, such as a decision or an experiment. A project can have several. A new topic gets a new gist. A changed topic updates its existing gist so the link stays valid.

1. **Propose.** Review the contents for private data. Give each gist its own action ID and list its exact files, audience and topic. The list includes the [cleanup notice](#cleanup-when-finished), saved as `00-session-park.md`.
2. **Get approval.** Every upload needs approval of its file list, including updates and runs with `--save`. Copies and old revisions can outlive a deletion.
3. **Prepare.** Put only the approved files in a new private directory, `upload`. Gists have no folders, so give every file a unique name. For an update, `upload` holds every file the gist should contain afterwards, including unchanged ones, because verification reports any other file as extra.
4. **Search before creating.** An interrupted run may have uploaded already. Set `label` to the park ID or neutral label. A failed search means unknown, so do not create anything until it succeeds.

   ```sh
   escaped_id=$(printf '%s' "$label" | sed 's/[].[*^$+?(){}|\\]/\\&/g')
   gh gist list --limit 1000 --filter "\[session-park\] $escaped_id "
   ```

   If a result has this topic, do not create another. Verify it against `upload` and link it. If it has no recorded revision, show the user its live revision and files before editing it. If a result is public, it was made public after saving. Report that first.

5. **Save.** The description is always `[session-park] <park ID> <topic>`, with the neutral label in place of the park ID where required. Gists are secret by default. Never make one public.

   ```sh
   gh gist create --desc "[session-park] $label $topic" "$upload"/*
   ```

   The command prints a URL. Set `gist` to its last path segment, because the API commands need the ID alone.

   **To update**, read the live revision first. Stop if the live revision differs from the recorded one, and reconcile the other change with the user.

   ```sh
   gh api "gists/$gist" --jq '.history[0].version'
   ```

   Only when they are equal, run the one command that fits each approved change.

   | Change | Command |
   |---|---|
   | Replace a file | `gh gist edit "$gist" --filename "$name" "$upload/$name"` |
   | Add a file | `gh gist edit "$gist" --add "$upload/$name"` |
   | Remove a file | `gh gist edit "$gist" --remove "$name"` |

6. **Verify.** Download into new directories and export without `.git`. The commit from `rev-parse` must equal the live revision, and `.public` must be `false`. Then compare `restored` with a manifest of `upload` using the [artifact check](preservation.md#verification).

   ```sh
   gh gist clone "$gist" "$clone"
   mkdir "$restored"
   git -C "$clone" rev-parse HEAD
   git -C "$clone" archive HEAD | tar -x -C "$restored"
   gh api "gists/$gist" --jq '.history[0].version, .public'
   ```

   In `--verify` mode, compare only the live and recorded revisions, because that mode avoids downloads.

7. **Link.** Put the URL and exact revision beside the question, decision or experiment it supports. The item counts as preserved only after that reference is saved and read back.

If `gh` is missing or lacks the `gist` permission, report the gap and offer a research branch.

## Private parking repository

This is optional. Offer it only when an item needs private storage and no approved place exists. Suggest the name `parked-work` under the user's account and confirm the owner and name. Create it only after approval, as private, with the description `[session-park] private parking`. Employer and client material follows that organization's storage rules and never goes here without authorization.

Give each project one folder whose path is its park ID. Its `README.md` holds the cleanup notice and a link to the recovery record. Check visibility before every push. Anything other than `PRIVATE` blocks it.

```sh
gh repo view "$parking" --json visibility --jq .visibility
```

After pushing, verify the remote commit with the [branch check](preservation.md#verification). In a public recovery record say only that private context exists in the owner's private parking repository. Never name the repository or describe the contents.

When the user does not control the project's repository, or there is none, propose the folder's `README.md` as the recovery record. If the user declines private storage, keep the item local and report it as **not preserved**.

## Finding saved material

1. **Start with the recovery record.** Follow the links beside each topic.
2. **Fall back to the label.** If a link is missing, search by the park ID or neutral label, escaped as above. The opening marker and trailing space stop `P9` from matching `P92`.

   ```sh
   gh gist list --limit 1000 --filter "\[session-park\] $escaped_id "
   ```

3. **Find a private folder by path.** Locate the repository by its description, then look for the park ID.

   ```sh
   gh repo list "$owner" --limit 1000 \
     --json nameWithOwner,description,visibility \
     --jq '.[] | select(.description == "[session-park] private parking") | [.nameWithOwner, .visibility] | @tsv'
   ```

These searches include public results on purpose. If one was made public, report the exposure first and do not create a replacement or save anything more to it. Confirm that a match describes this project. In an authorized save, restore the missing link. In read-only modes report it.

## Cleanup when finished

Every gist and private folder starts with this notice. Say “folder” instead of “gist” where that applies. In a gist for a private source, write the neutral label in place of `<park ID>` and omit the `Recovery record:` line.

```text
Temporary session-park notes for <park ID>.
Recovery record: <link>
Delete this gist once the work is completed and published, and any
conclusions worth keeping are in the project's permanent docs.
```

Add a matching unchecked task to the recovery record, because whoever finishes the work may never open the gist.

When the work is finished, confirm it is merged or released, as the project defines published. Confirm lasting conclusions are in the repository. Compare each gist's live revision with the recorded revision. If they differ, show the user the change before anything is deleted. Ask the user to approve the exact gists or folders, and only then remove them. Treat abandoned work the same way once the user says it is abandoned.

```sh
gh gist delete "$gist" --yes
gh api "gists/$gist" --silent
```

The second command must fail with `Not Found (HTTP 404)`, which confirms it is gone. Then replace its link with the removal date and complete the task. A deleted private folder remains in that repository's Git history, so tell the user.
