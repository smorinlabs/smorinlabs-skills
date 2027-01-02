# Interim files: gists and private storage

Use this when saved material does not belong in the project's repository. The recovery record stays in the project's tracker and holds the next action, each decision's outcome and its reason, except for anything the user [declined to save](#when-an-item-is-declined). Everything here is supporting detail.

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

If the repository or Linear workspace is private, its name must not appear in a gist. Use a neutral label there instead. Reuse a label the record already has, because a new one would hide the earlier gists. Otherwise generate one and save it in the recovery record before uploading. Leave the recovery link out of that gist's notice.

```sh
printf 'private-%s\n' "$(od -An -N4 -tx1 /dev/urandom | tr -d ' \n')"
```

## Gists

In the commands below, `${name:?}` stops the command when that variable is unset. Keep that form, because `gh` can otherwise act on a different gist or repository.

Create one gist per topic, such as a decision or an experiment. A project can have several. A new topic gets a new gist. A changed topic updates its existing gist so the link stays valid.

1. **Propose.** Review the contents for private data. Give each gist its own action ID and list its exact files, audience and topic. The list includes the [cleanup notice](#cleanup-when-finished), saved as `00-session-park.md`. Say that approval includes removing the temporary copies made for the upload.
2. **Get approval.** Every upload needs approval of its file list, including updates and runs with `--save`. Copies and old revisions can outlive a deletion.
3. **Prepare.** Keep every temporary copy from this run in one new private folder, including any checkout of a private parking repository. Note its full path, because later commands may run in a new shell.

   ```sh
   work=$(mktemp -d "${TMPDIR:-/tmp}/session-park.XXXXXX") &&
   upload="$work/upload" clone="$work/clone" restored="$work/restored" manifest="$work/manifest.json" &&
   mkdir "$upload" &&
   printf '%s\n' "$work"
   ```

   If this prints no path, stop. Nothing was prepared. Use a separate set of subfolders for each gist. Put only the approved files in `upload`. Gists have no folders, so give every file a unique name. Rename any file whose name would start with a dot, because the upload command skips those. For an update, `upload` holds every file the gist should contain afterwards, including unchanged ones, because verification reports any other file as extra.
4. **Search before creating.** An interrupted run may have uploaded already. Run the [label search](#finding-saved-material) and read its result table. Create nothing until the search succeeds under the right account.

   If a result has this topic, do not create another. Ignore case when comparing topics, and identify a result with no topic by its file names. With approval, add the missing topic using the command in step 5, because verification compares the description. Verify it against `upload` and link it. If it has no recorded revision, show the user its live revision and files before editing it. If a result is public, it was made public after saving. Report that first.

5. **Save.** The description is always `[session-park] <park ID> <topic>`, with the neutral label in place of the park ID where required. Gists are secret by default. Never make one public.

   ```sh
   gh gist create --desc "[session-park] ${label:?} ${topic:?}" "${upload:?}"/*
   ```

   The command prints a URL. Set `gist` to its last path segment, because the API commands need the ID alone.

   **To update**, read the live revision first. Stop if the live revision differs from the recorded one, and reconcile the other change with the user.

   ```sh
   gh api "gists/${gist:?}" --jq '.history[0].version'
   ```

   Only when they are equal, run the one command that fits each approved change.

   | Change | Command |
   |---|---|
   | Replace a file | `gh gist edit "${gist:?}" --filename "${name:?}" "${upload:?}/$name"` |
   | Add a file | `gh gist edit "${gist:?}" --add "${upload:?}/${name:?}"` |
   | Remove a file | `gh gist edit "${gist:?}" --remove "${name:?}"` |
   | Correct the description | `gh api -X PATCH "gists/${gist:?}" -f description="[session-park] ${label:?} ${topic:?}" --silent` |

6. **Verify.** Download into new directories and export without `.git`. The commit from `rev-parse` must equal the live revision, `.public` must be `false`, and the description must be the one from step 5. Then compare `restored` with a manifest of `upload` using the [artifact check](preservation.md#verification).

   ```sh
   gh gist clone "${gist:?}" "${clone:?}"
   mkdir "${restored:?}"
   git -C "${clone:?}" rev-parse HEAD
   git -C "${clone:?}" archive HEAD | tar -x -C "${restored:?}"
   gh api "gists/${gist:?}" --jq '.history[0].version, .public, .description'
   ```

   In `--verify` mode skip these commands, because that mode avoids downloads. Use the [check without downloading](#checking-a-gist-without-downloading-it) and report that contents were not compared.

7. **Link.** Put the URL and exact revision beside the question, decision or experiment it supports. The item counts as preserved only after that reference is saved and read back.

8. **Remove the temporary copies.** Do this only after every item in the folder is verified and its link is read back. List the folder noted in step 3 and confirm it holds only copies this run made. Then remove it by writing out its full path. Do not use a variable, because an empty one could point the command at something else. Never remove the user's original files in this step.

   ```sh
   rm -rf -- /tmp/session-park.Ab12Cd
   ```

   Confirm the folder is gone. If a check failed, or removal was not approved or was blocked, keep the folder and report its path and contents.

If `gh` is missing or lacks the `gist` permission, report the gap and offer a research branch.

## Checking a gist without downloading it

Use this in `--audit` and `--verify`. Do not use `gh gist view`, `gh gist clone` or `gh api gists/<id>` there. The last one downloads every file's contents even when `--jq` hides them. The requests below return metadata such as the live revision and the public flag, never contents.

```sh
gh api "gists/${gist:?}/commits?per_page=1" --jq '.[0].version' &&
gist="$gist" gh api --paginate 'gists?per_page=100' --jq '.[] | select(.id == env.gist) | .public'
```

| Output | Report |
|---|---|
| A revision, then `false` | Still secret. Compare the revision with the recorded one and report any difference. |
| A revision, then `true` | The gist was made public. Report the exposure first. |
| A revision only | Secrecy unknown. The gist is not in the signed-in account's list, so check the account and its `gist` permission. |
| An error | Unknown. `HTTP 404` means the gist was deleted or this account cannot see it. |

Only `false` means secret. Never infer secrecy from a missing answer or from the recovery record.

## When an item is declined

This applies to every destination: a gist, private storage, a branch, an archive, a release or the record itself. Declining means the information is lost, and the user must know that before deciding.

1. **Warn in the plan.** Beside each item write what will be lost if declined, in plain words.
2. **Confirm the loss.** When the user declines, name the item and ask once:

   > If you decline this, the information in `caching.md` will be lost. I will not save it anywhere, and the recovery record will not say what it contained. The only copy is the one on this computer, and nothing protects it. Do you accept losing it?

   Offer another suitable destination if there is one. Silence or approval of other items is not acceptance. Until the user accepts, leave the item undecided, continue with unrelated approved actions, and report preservation as incomplete.
3. **Keep it out of everything saved.** From the moment the user declines, leave out the item's topic, filename, figures, conclusions and any tasks drawn from it. Check the record, commit messages and other uploads. After acceptance the record says only: “One item was not saved, by the owner's choice. Its information is lost.”
4. **Offer a summary separately.** If a short summary in the record would help, propose it under its own action ID with the exact text and who could read it. Approval of the general record update does not cover it.

Information the user already approved for the record stays there. Accepting the loss never authorizes deleting the original.

## Private parking repository

This is optional. Offer it only when an item needs private storage and no approved place exists. Suggest the name `parked-work` under the user's account and confirm the owner and name. Create it only after approval, as private, with the description `[session-park] private parking`. Employer and client material follows that organization's storage rules and never goes here without authorization.

Give each project one folder whose path is its park ID. Its `README.md` holds the cleanup notice and a link to the recovery record. Check visibility before every push. The name printed must be the parking repository, and anything other than `PRIVATE` blocks the push.

```sh
gh repo view "${parking:?}" --json nameWithOwner,visibility --jq '.nameWithOwner, .visibility'
```

After pushing, verify the remote commit with the [branch check](preservation.md#verification). In a public recovery record say only that private context exists in the owner's private parking repository. Never name the repository or describe the contents.

When the user does not control the project's repository, or there is none, propose the folder's `README.md` as the recovery record. If the user declines private storage, follow [the rules for declined items](#when-an-item-is-declined) and report the item as **not preserved**.

## Finding saved material

1. **Start with the recovery record.** Follow the links beside each topic.
2. **Fall back to the label.** If a link is missing, set `label` to the park ID or neutral label and search. This ignores case, matches the whole label so `P9` never finds `P92`, and also finds a gist whose topic is missing. It reads descriptions, not contents, and prints each ID, whether it is public, its description and its file names.

   ```sh
   label="${label:?}" gh api --paginate 'gists?per_page=100' --jq '
     ("[session-park] " + env.label | ascii_downcase) as $want
     | .[] | (.description // "" | ascii_downcase) as $have
     | select($have == $want or ($have | startswith($want + " ")))
     | [.id, .public, .description, (.files | keys | join(","))] | @tsv'
   ```

3. **Find a private folder by path.** Set `owner` to the account that holds the parking repository and locate the repository by its description.

   ```sh
   gh repo list "${owner:?}" --limit 1000 \
     --json nameWithOwner,description,visibility \
     --jq '.[] | select(.description == "[session-park] private parking") | [.nameWithOwner, .visibility] | @tsv'
   ```

   Set `parking` to the repository name and `park_id` to the park ID, then look for the folder. This lists paths without downloading files.

   ```sh
   park_id="${park_id:?}" gh api "repos/${parking:?}/git/trees/HEAD?recursive=1" --jq '
     if .truncated then error("incomplete listing") else .tree[] end
     | select(.type == "tree" and (.path | ascii_downcase) == (env.park_id | ascii_downcase))
     | .path'
   ```

Read every search the same way.

| Result | Meaning |
|---|---|
| The command failed | Unknown. Ignore any partial output, and create nothing until it succeeds. |
| The folder lookup failed with `HTTP 409`, “Git Repository is empty” | The parking repository has no commits, so no folder exists yet. Continue. |
| It printed matches | Check that each one describes this project. |
| It succeeded and printed nothing | Nothing with that label is visible to the signed-in account. Confirm the account with `gh api user --jq .login`, and that its login has the `gist` permission. Without it, secret gists are missing from the list. |

After an empty result in a read-only mode, report that no match was found, never that nothing was saved. The material may belong to another account or repository, or have an edited description.

These searches include public results on purpose. If one was made public, report the exposure first and do not create a replacement or save anything more to it. In an authorized save, restore the missing link. In read-only modes report it.

## Cleanup when finished

This section covers the saved gists and folders. Temporary local copies are removed during the save. Every gist and private folder starts with this notice. Say “folder” instead of “gist” where that applies. In a gist for a private source, write the neutral label in place of `<park ID>` and omit the `Recovery record:` line.

```text
Temporary session-park notes for <park ID>.
Recovery record: <link>
Delete this gist once the work is completed and published, and any
conclusions worth keeping are in the project's permanent docs.
```

Add a matching unchecked task to the recovery record, because whoever finishes the work may never open the gist.

When the work is finished, confirm it is merged or released, as the project defines published. Confirm lasting conclusions are in the repository. Compare each gist's live revision with the recorded revision, using the [check without downloading](#checking-a-gist-without-downloading-it). If they differ, show the user the change before anything is deleted. Ask the user to approve the exact gists or folders, and only then remove them. If a private folder's `README.md` is the recovery record, keep it and remove only the supporting notes. Treat abandoned work the same way once the user says it is abandoned.

```sh
gh gist delete "${gist:?}" --yes &&
gh api "gists/${gist:?}" --silent
```

The second command must fail with `Not Found (HTTP 404)`. That confirms the gist is gone only if the delete printed no error. Then replace its link with the removal date and complete the task. A deleted private folder remains in that repository's Git history, so tell the user.
