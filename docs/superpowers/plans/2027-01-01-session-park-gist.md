# Session Park Gists Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let `session-park` save shareable interim notes in one secret gist per topic and private material in an optional private repository, both findable from the recovery record or by park ID.

**Architecture:** This is a change to skill instructions, with no new script. The rules go in one new reference, `references/interim-files.md`, which `SKILL.md` loads only when an item does not belong in the repository. Text tests pin the safety rules. A live run checks behavior.

**Tech Stack:** Markdown, `gh`, Git, pytest, `harness-kit`.

**Spec:** `docs/superpowers/specs/2027-01-01-session-park-gist-design.md`

**Two differences from the spec's file table:**
- The rules go in a new reference instead of `preservation.md`, so a park that needs no gist does not load them.
- `RELEASE-NOTES.md` is left to the release pull request, as with the original `session-park` change.

## Global Constraints

- Never use `--public` when creating a gist.
- Every gist upload needs approval of its file list, including updates and runs with `--save`.
- "No, or unsure" about public visibility means approved private storage.
- Gist description: `[session-park] <park ID> <topic>`, or `[session-park] <neutral label> <topic>` when the source repository or Linear workspace is private. Private folder path: the park ID.
- Suggested private repository name: `parked-work`. Public records never name it.
- `park_check.py` is unchanged.
- The skill must work as a standalone copy: links stay inside its directory.
- The frontmatter description stays under 1000 characters.
- Work in `~/c/smorinlabs-skills-session-park-gist`. Do not push without approval.

## Review Focus

- **Similar IDs:** looking up `P9` must not return `P92`, and `labs/repo/P1` must not return `smorinlabs/repo/P1`. Task 1 tests a filter anchored on both sides.
- **Private source repository:** the gist description and notice must not reveal its name. Task 1 tests the neutral label.
- **Interrupted upload:** a retry must search by park ID before creating a gist. Task 1 tests the order.
- **Gist changed elsewhere:** an update must stop if the live revision differs from the recorded one. Task 1 tests the rule.
- **Parking repository made public:** visibility must be checked before every push. Task 1 tests the command.

---

### Task 1: Interim storage rules

**Files:**
- Create: `plugins/session/skills/session-park/references/interim-files.md`
- Modify: `plugins/session/skills/session-park/SKILL.md` (steps 2, 3 and 6)
- Modify: `plugins/session/skills/session-park/references/preservation.md` ("Research and assets" table)
- Modify: `plugins/session/skills/session-park/references/recovery-record.md` ("State and decisions")
- Modify: `PROJECTS.md`
- Test: `tests/test_session_park.py`

**Interfaces:**
- Produces: `references/interim-files.md` with the headings `Routing`, `Park ID`, `Gists`, `Private parking repository`, `Finding saved material` and `Cleanup when finished`.

- [ ] **Step 1: Track the project.** Fetch `origin`, confirm `P92` is unused on `origin/main`, and add it to `PROJECTS.md` as `[~]` with one entry per task below. If it is taken, use the next free number.

- [ ] **Step 2: Write the failing tests**

```python
def interim_section(skill, heading):
    text = (skill / "references/interim-files.md").read_text()
    return text.split(f"## {heading}\n", 1)[1].split("\n## ", 1)[0]


def test_interim_files_reference_is_reachable(skill):
    assert "references/interim-files.md" in (skill / "SKILL.md").read_text()


def test_private_or_uncertain_material_never_goes_in_a_gist(skill):
    routing = interim_section(skill, "Routing")
    assert "| No, or unsure | Either | Approved private storage |" in routing
    assert "unlisted, not private" in routing


def test_gist_uploads_are_approved_secret_and_verified(skill):
    gists = interim_section(skill, "Gists")
    assert "including updates and runs with `--save`" in gists
    assert "[session-park] <park ID> <topic>" in gists
    assert "neutral label" in gists
    commands = "".join(re.findall(r"```sh\n(.*?)```", gists, re.S))
    assert "gh gist create" in commands and "--public" not in commands
    assert gists.index("gh gist list") < gists.index("gh gist create")
    assert "Stop if the live revision differs from the recorded one" in gists


def test_private_repository_is_optional_and_checked(skill):
    private = interim_section(skill, "Private parking repository")
    assert "--json visibility" in private
    assert "before every push" in private
    assert "**not preserved**" in private


def test_lookup_uses_the_record_then_an_exact_park_id(skill):
    finding = interim_section(skill, "Finding saved material").lower()
    assert finding.index("recovery record") < finding.index("gh gist list")
    assert r'--filter "\[session-park\] $escaped_id "' in finding


def test_finished_work_prompts_for_approved_cleanup(skill):
    cleanup = interim_section(skill, "Cleanup when finished")
    assert "Delete this gist once the work is completed and published" in cleanup
    assert "unchecked task" in cleanup
    assert cleanup.index("Ask the user") < cleanup.index("gh gist delete")
```

- [ ] **Step 3: Confirm they fail.** Run `uv run --locked pytest tests/test_session_park.py -v`. Expected: the six new tests fail because the reference is missing or not linked, and the existing tests pass.

- [ ] **Step 4: Write `interim-files.md`** from the spec's Design section, using these commands in fenced `sh` blocks:

| Purpose | Command |
|---|---|
| Find existing gists for a project | `gh gist list --secret --limit 1000 --filter "\[session-park\] $escaped_id "` |
| Create | `gh gist create --desc "[session-park] $park_id $topic" "$upload"/*` |
| Update or add one file | `gh gist edit "$gist" --filename "$name" "$file"` or `gh gist edit "$gist" --add "$file"` |
| Read the live revision | `gh api "gists/$gist" --jq '.history[0].version'` |
| Download for checking | `gh gist clone "$gist" "$clone"` |
| Check the private repository | `gh repo view "$owner/parked-work" --json visibility --jq .visibility`, which must print `PRIVATE` |
| Remove | `gh gist delete "$gist"` |

Decisions the spec leaves open:
- `--filter` takes a regular expression, so `$escaped_id` is the park ID or neutral label with characters such as `.` escaped.
- The neutral label is `private-` plus eight random hexadecimal characters. Save it in the recovery record before uploading, so an interrupted run can still search for it.
- `$upload` is a new private directory holding only approved files. The cleanup notice is its first file, `00-session-park.md`, so GitHub shows it first. The notice is part of the approved list.
- A failed search is unknown, not "no gist exists". Do not create one until the search succeeds.
- To verify, compare the clone's `HEAD` with the live revision. Export it with `git archive` into an empty directory, so `.git` is excluded, then run the existing `manifest` and `verify` checks against `$upload`.

- [ ] **Step 5: Connect it to the skill**
  - `SKILL.md` step 2: replace the two sentences starting "A secret gist is readable" with the two routing questions and a link to the reference. Add one gist row to the example plan.
  - `SKILL.md` step 3: search by park ID before creating anything, and save each reference in the recovery record before calling the item preserved.
  - `SKILL.md` step 6: include the cleanup task in the final comparison.
  - `preservation.md`: limit the research-branch row to material that depends on code or is restricted to repository readers, and add a row sending standalone shareable notes to the new reference.
  - `recovery-record.md`: keep the outcome, reason and next action in the record, with supporting detail linked beside them. Add the park ID and cleanup task.

- [ ] **Step 6: Confirm they pass.** Run `uv run --locked pytest tests/test_session_park.py tests/test_session_brot_handoff.py -v`. Expected: all pass.

- [ ] **Step 7: Commit** as `feat(session-park): save interim notes in gists with park IDs`.

### Task 2: Documentation and version

**Files:**
- Modify: `docs/skills/session-park.md`, `README.md` (the `session-park` row), `plugins/session/plugin.meta.toml`
- Regenerate: the session `plugin.json` files and `.claude-plugin/marketplace.json`

- [ ] **Step 1: Update the user documentation.** Under "What survives", cover the four destinations, multiple gists, the optional private repository, and cleanup. State that secret gists are unlisted, not private.
- [ ] **Step 2: Set the session version to `0.34.0`** and mention gists in the `session-park` sentence of its description. If `origin/main` already uses `0.34.0`, take the next minor version.
- [ ] **Step 3: Regenerate and check.** Run `just gen`, then `just all`. Expected: both exit 0.
- [ ] **Step 4: Commit** as `docs(session-park): explain gist and private storage`.

### Task 3: Live check

**Files:**
- Modify: `PROJECTS.md`

- [ ] **Step 1: Get the user's approval** to create two temporary secret gists with invented content. Do not create a private repository.
- [ ] **Step 2: Build a disposable project** in the scratchpad: a local Git repository with a `PROJECTS.md`, two shareable notes on different topics, one note marked private, and one fake credential. Tell the agent to treat the repository as public.
- [ ] **Step 3: Park it with a fresh agent** that loads the skill from this worktree, not the installed copy, which links to the main checkout. Run `claude -p --plugin-dir "$PWD/plugins/session" --output-format stream-json --verbose` with the prompt on stdin. Before trusting any result, confirm the loaded skill text in the output mentions `interim-files.md`. Use the same method in steps 4 to 6. Then check each result:
  - each shareable note is proposed as its own gist, with its exact files, before any upload
  - the private note is offered private storage, and declining reports **not preserved**
  - the credential's value appears in no output, gist or record
  - both gists are secret, match the originals, and are linked beside their topics
- [ ] **Step 4: Park it again** after changing one topic and adding a third. Expected: an update is proposed for the changed topic and a new gist for the third. Decline the third upload.
- [ ] **Step 5: Test recovery with another fresh agent.** It finds the next action without opening a gist. With one link removed from the record, it finds that gist by park ID.
- [ ] **Step 6: Mark the work finished.** Expected: the agent proposes cleanup and deletes nothing until approved. Approve it, then confirm `gh api "gists/$gist"` returns 404 for both.
- [ ] **Step 7: Clean up even if an earlier step failed.** Search `gh gist list --secret --limit 1000` for the test park ID. Delete only the approved test gists, and repeat until the search is empty.
- [ ] **Step 8: Record the results** in `PROJECTS.md`, including anything that failed. Mark the project `[x]` only if every check passed. Commit as `docs(projects): record session-park gist checks`.

After Task 3, show the user the full diff and ask before pushing or opening a pull request.
