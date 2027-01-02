# Session Park

Use `session-park` when a project can stay unfinished but you need to return without the original conversation. It checks what exists only on this machine, saves approved work and leaves a single recovery record. That record starts with the question, decision or manual step that needs attention next.

**Triggers include** “park this project”, “save the other tab so we can pick it up later” and “wrap this up and reclaim the build space”. For routine cleanup use [session-loose-ends](session-loose-ends.md). For just a continuation brief use [session-handoff](session-handoff.md).

## Choose what happens

| Invocation | Outcome |
|---|---|
| `/session-park` | Inspect the current project, recommend numbered actions, then wait for your selection. |
| `/session-park "model comparison" --audit` | Inspect the named project or tab without changing it. |
| `/session-park --save` | Save authorized work, update the record and verify the result. |
| `/session-park --verify` | Compare the record with current evidence without making repairs. |
| `/session-park --save --clean --close` | Also clean approved paths and close selected idle tabs after verification. |

The target can be a checkout, a project spanning several repositories, or a session or tab. You can request cleanup and closure independently. Read-only modes take precedence. The agent keeps your checkouts and unfinished branches by default. No merge is required.

The tab running Session Park stays open to finish verification and report the outcome. If you requested its closure, the recovery record lists that action as pending for another session.

## What survives

- **Code.** Reuse a suitable feature branch or propose a new branch for work on the default branch. Check ownership and visibility before uploading. Confirm the remote commit even if tests fail.
- **Context.** Use the established project file, GitHub issue or Linear issue. Link from the project index when appropriate. Record the goal, reasons, failed attempts, decisions, evidence, remaining work and exact resume instructions.
- **Research.** Decide who may see raw notes before choosing where to put them. An unmerged research branch keeps notes off the default branch but shares repository access. Use approved restricted storage for sensitive material.
- **Interim notes.** Notes that are fine to publish but would clutter the repository can go in secret gists, one per topic. You approve the exact files before every upload. Secret gists are unlisted, not private, because anyone with the link can read them.
- **Private material.** If nothing suitable exists, the agent can offer to create one private repository for parked work, with a folder per project. This is optional.
- **Credentials are never saved.** Passwords, tokens and keys do not go in the record, a gist or private storage, even if you approve the rest. The record says only how to retrieve them.
- **Anything you decline.** Declining a gist, private storage or any other destination means that information will be lost. The agent tells you what would be lost and asks you to accept it. It then saves nothing about the contents, and the record says only that one item was not saved. Your original file is not deleted, but nothing protects it. If you want a short summary in the record, you approve its exact text separately.
- **Bulk files.** Keep original inputs intact. Verify release or archive contents against a trusted inventory. Preserve local copies if upload or restoration remains uncertain.

The recovery record links to each gist beside the decision or experiment it supports. If a link is missing, a later session can search for the project's park ID, such as `octo-org/octo-app/P92`. `--verify` checks that each gist is unchanged and still secret without downloading its contents. Each gist and the record also carry a reminder to delete the temporary copy once the work is published. Nothing is deleted without your approval. Approving an upload also covers removing the temporary copies made to check it. See the [interim files guide](../../plugins/session/skills/session-park/references/interim-files.md).

The [recovery record guide](../../plugins/session/skills/session-park/references/recovery-record.md) covers open questions and partial checklists. The [preservation guide](../../plugins/session/skills/session-park/references/preservation.md) describes the optional read-only verifier, which uses Git and Python 3.11 or later. No agent history is required to use the resulting record.

## Install

| Mode | How |
|---|---|
| Claude Code plugin | After adding the marketplace, run `/plugin install session@smorinlabs-skills`. |
| Development | Clone with `git clone https://github.com/smorinlabs/smorinlabs-skills`, then link the whole skill directory with `ln -s "$(pwd)/smorinlabs-skills/plugins/session/skills/session-park" ~/.claude/skills/session-park`. |
| Direct copy | Copy the complete [session-park directory](../../plugins/session/skills/session-park/) into `~/.claude/skills/` or `~/.agents/skills/`. Include the references and scripts. |

For Codex, install the plugin from a terminal.

```sh
codex plugin marketplace add smorinlabs/smorinlabs-skills
codex plugin add session@smorinlabs-skills
```

For Antigravity, install the session plugin directly.

```sh
agy plugin install https://github.com/smorinlabs/smorinlabs-skills/tree/main/plugins/session
```

For development in Codex, Muse, OpenCode, Antigravity or borg1, use the same development link with `~/.agents/skills/session-park` as the destination.

## Example session

> Park the image comparison project. Save the research and clean the build folders. Keep the repository.

The agent finds two unpublished commits, a test report in a temporary folder and an unanswered question about which model to ship. It proposes saving the code on a branch, preserving both previews and the report in an approved private archive, and linking them from one existing issue. You approve those actions and removal of the build output.

The upload is missing one preview. The agent records the gap, retains the source and defers dependent cleanup. On retry it verifies the existing uploads, adds the missing preview and checks a restored copy. The same issue now opens with the pending choice, the comparison and the exact next test. The agent reports preservation, cleanup and tab status separately.
