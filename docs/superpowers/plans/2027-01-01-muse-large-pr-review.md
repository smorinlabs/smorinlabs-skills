# Muse Large Pull Request Review Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let one Muse run review a pull request whose diff is up to 200,000 bytes, and show publicly which files it did and did not read.

**Architecture:** `muse_ci.py prepare` keeps small diffs in the prompt, as today. For a larger diff it writes small numbered files into the log folder that the workflows already expose to Muse, and the prompt lists them. `muse_ci.py finish` checks the Action's execution record to see which files were read to the end, adds a coverage line to the review, and fails the check if any part was missed.

**Tech Stack:** Python 3 standard library (the script runs uninstalled on a GitHub runner), pytest, Git.

**Spec:** The "Design" section below. There is no separate spec file.

## Design

### Problem

`prepare` refuses any diff over 60,000 bytes. The whole diff goes into the prompt, which travels in one environment variable, and Linux limits that variable's size. Measured with the script's own diff settings (five context lines), 24 of 107 pull requests in `bitrot-sanitation-skill` and `lost-sessions` were over the limit. Of those, 22 were under 200,000 bytes: all 16 in `bitrot-sanitation-skill` and 6 of 8 in `lost-sessions`.

### Decisions

| Decision | Reason |
|---|---|
| One Muse run reads every part | Separate runs cannot see bugs that span parts, and their results would need merging |
| Diffs of 60,000 bytes or less stay in the prompt | The path that works today does not change |
| Each part is at most 20,000 bytes and 1,500 lines | See "Evidence": a longer file is silently cut |
| Each part ends with `MUSE-PART-END <random token>` | Seeing the token in a read result proves that the read reached the end |
| Parts go in a new folder inside `github-ci-logs` | The workflows already expose that folder with `--add-dir`, so no workflow file changes |
| Code first, then tests, then docs | If the run stops early, the most important files were read |
| If Muse finishes without reading everything, its review is posted, then the check fails | Findings are kept, and the gap is visible |
| If Muse runs out of turns or time, the check fails as it does today, with no summary comment | The script only publishes finished reviews. Coverage goes to the job summary when the run record exists |
| Follow-up replies use parts but have no coverage check | Answering one question does not require reading everything |
| `max_diff_bytes` in `policy.json` rises to 200,000 | Setting it back to 60,000 in one repository turns the feature off there. This is a temporary fallback: that file then matches the old version exactly, so the next installer run raises it again. Any other value makes the installer refuse the file |

### Evidence

- A 30,032-byte file of dense text was 29,189 tokens. Claude Code's `Read` tool returned only the first 21,863 characters and did **not** mark the result as an error. A success flag is therefore not proof of a full read.
- A worst-case part (19,507 bytes of random text on 1,500 lines) was read in full, including its end line. Lines were not cut at 2,000 characters. Both tests used Claude Code 2.1.358; the Action pins 2.1.325, so Task 2 repeats the check there.
- At the pinned Action commit `f3b070c88125d33dbae5653df5f143101d4ea9dc`, `src/mcp/github-actions-server.ts` creates `github-ci-logs` if needed and never clears it. `base-action/src/run-claude-sdk.ts` records every message, and `execution-file.ts` writes them without trimming.
- When a file becomes a symlink, `git diff --raw` lists it once with status `T`, but the diff has two `diff --git` sections for it.

### Not included

- Diffs over 200,000 bytes. They are still refused with a clear message.
- Skipping generated files. It would have rescued none of the 21 oversized pull requests it was tested on.
- More turns or time. The limits stay at 48 turns and 10 minutes unless the live trial shows a need.
- `lost-sessions`. Its review workflow was changed locally, so the installer refuses it. It needs a separate reconciliation.

## Global Constraints

- Work only in the worktree `~/c/smorinlabs-skills-muse-large-pr`, branch `feat/muse-large-pr-review`.
- `muse_ci.py` stays one file and uses only the standard library.
- `INLINE_DIFF_BYTES = 60_000`, `MAX_DIFF_BYTES = 200_000`, `PART_BYTES = 20_000`, `PART_LINES = 1_500`.
- Pull request content and file names are untrusted. They never become a path on disk, and never reach a comment unescaped.
- Never log diff content, file names or tokens.
- No workflow file changes.
- Commits follow Conventional Commits and end with `Claude-Session: https://claude.ai/code/session_01HuEtW5rGR1wYDYfiu1BLmR`.
- Merging, updating `bitrot-sanitation-skill`, and opening the trial pull request each need the owner's approval.

Paths below use `SKILL` for `plugins/muse-github/skills/muse-github-setup` and `CI` for `SKILL/templates/.github/scripts/muse_ci.py`.

## Review Focus

1. A single changed line longer than one part, such as minified code: it is split, nothing is lost, and the review still runs. (Task 1)
2. A file that changes into a symlink, or is renamed: every diff section is matched to the right file name. (Task 1)
3. A file name containing backticks, `@name`, or a newline: the coverage line shows it harmlessly. (Task 3)
4. Muse reads only the last lines of a part, using `offset`: that part counts as unread. (Task 3)
5. A diff under 60,000 bytes that grows past the prompt limit once encoded: it uses parts instead of being refused. (Task 2)

---

### Task 1: Split a diff into parts

**Files:**
- Modify: `CI` (constants near line 24; new functions above `prepare`)
- Create: `tests/test_muse_large_diff.py`

**Interfaces:**
- Consumes: existing `git(root, *args) -> str` and `Refusal`.
- Produces:
  - `diff_sections(root: Path, base: str, head: str) -> list[tuple[str, str]]`: `(path, section text)` in Git's order
  - `diff_group(path: str) -> int`: `0` code, `1` tests, `2` docs
  - `split_diff(sections: list[tuple[str, str]]) -> list[dict]`: each `{"files": list[str], "text": str}`
  - `write_parts(folder: Path, parts: list[dict]) -> list[dict]`: each `{"path": str, "files": list[str], "token": str}`

- [ ] **Step 1: Write the failing tests**

Load `muse_ci.py` the way `tests/test_muse_github.py` does, and build real repositories with its `git` helper pattern.

```python
def test_sections_match_names_for_rename_type_change_and_odd_names(repo):
    # Commit two: rename "a b.txt" to "moved.txt", turn "t" into a symlink, edit 'é"q.md'.
    sections = ci.diff_sections(root, base, head)
    assert [name for name, _ in sections] == ["moved.txt", "t", "t", 'é"q.md']
    assert all(text.startswith("diff --git ") for _, text in sections)

def test_content_that_looks_like_a_header_does_not_split(repo):
    # app.py gains the line "diff --git a/x b/x".
    assert [name for name, _ in ci.diff_sections(root, base, head)] == ["app.py"]

@pytest.mark.parametrize("path,group", [
    ("src/app.py", 0), (".github/workflows/ci.yml", 0), ("src/contest.py", 0),
    ("tests/test_app.py", 1), ("pkg/evals/case.json", 1), ("src/app.test.ts", 1),
    ("docs/guide.md", 2), ("README.md", 2), ("tests/README.md", 1)])
def test_diff_group(path, group):
    assert ci.diff_group(path) == group

def test_parts_are_bounded_ordered_and_lossless():
    sections = [("README.md", body("d", 30_000)), ("tests/test_a.py", body("t", 30_000)),
                ("src/a.py", body("c", 50_000))]
    parts = ci.split_diff(sections)
    assert all(len(p["text"].encode()) <= 20_000 and p["text"].count("\n") <= 1_500 for p in parts)
    assert parts[0]["files"] == ["src/a.py"] and parts[-1]["files"] == ["README.md"]
    for name, text in sections:
        assert rejoin(parts, name) == text   # rejoin drops the "# continued" lines

def test_one_line_longer_than_a_part_is_split_without_loss():
    text = "diff --git a/m.js b/m.js\n+" + "é" * 30_000
    parts = ci.split_diff([("m.js", text)])
    assert len(parts) > 1 and all(len(p["text"].encode()) <= 20_000 for p in parts)
    assert "".join(strip_notes(p) for p in parts).count("é") == 30_000

def test_written_parts_use_fixed_names_and_unique_end_tokens(tmp_path):
    written = ci.write_parts(tmp_path / "d", [{"files": ["../../evil"], "text": "x"}, {"files": ["b"], "text": "y"}])
    assert [Path(w["path"]).name for w in written] == ["part-01.diff", "part-02.diff"]
    assert len({w["token"] for w in written}) == 2
    assert Path(written[0]["path"]).read_text().splitlines()[-1] == f"MUSE-PART-END {written[0]['token']}"
```

- [ ] **Step 2: Run them and see them fail**

Run: `uv run pytest tests/test_muse_large_diff.py -q`
Expected: FAIL with `AttributeError: module ... has no attribute 'diff_sections'`

- [ ] **Step 3: Implement the four functions and the constants in `CI`**

- `diff_sections`: use the diff flags that `prepare` uses now. Split on `diff --git ` at the start of a line; changed lines always begin with a space, `+`, `-` or `\`, so content cannot match. Take names from `git diff --raw -z` with the same range: the new name for `R` and `C`, and two sections for `T`. Raise `Refusal("Diff sections do not match the changed files")` if the counts differ.
- `diff_group`: tests are a `test`, `tests` or `evals` folder, a `test_` prefix, or `.test.` / `_test.` / `.spec.` in the name. Docs are `.md`, `.rst` or `.txt`, or a `docs` folder. Tests win over docs.
- `split_diff`: sort by group, keeping Git's order within a group. Fill each part up to the limits, allowing 100 bytes for the end line. Cut an oversized section at a `@@` line if possible, then at any line, then inside a line at a character boundary. Start each continuation with `# continued: previous part ends inside this file` or `# continued: previous part ends inside this line`.
- `write_parts`: create the folder with mode `0o700` and the files with `0o600`. Use `uuid.uuid4().hex` tokens, and zero-pad the numbers to two digits.

- [ ] **Step 4: Run the tests and see them pass**

Run: `uv run pytest tests/test_muse_large_diff.py -q`
Expected: PASS

- [ ] **Step 5: Check it against the real oversized pull requests**

In a scratch script outside the repository, run `diff_sections` and `split_diff` on local clones, using the base and head of the 22 pull requests between 60,000 and 200,000 bytes.
Expected: no refusals, every part within the limits, and the rejoined text equal to the original. Record the highest part count in the commit message.

- [ ] **Step 6: Commit**

`feat(muse-github): split large diffs into bounded parts`

---

### Task 2: Give Muse the parts

**Files:**
- Modify: `CI`, `prepare` (the diff limit near lines 496-502, the prompt near 522-531, the size check near 549)
- Modify: `SKILL/templates/.github/muse-ci/policy.json` (`"max_diff_bytes": 200000`)
- Modify: `tests/test_muse_github.py` (`test_unsafe_review_input_never_publishes_model_prompt`)
- Modify: `tests/probes/muse_claude_permissions.py`
- Test: `tests/test_muse_large_diff.py`

**Interfaces:**
- Consumes: Task 1's functions.
- Produces: `state["parts"]`, the list returned by `write_parts`. The key is absent when the diff is in the prompt.

- [ ] **Step 1: Write the failing tests**

Reuse the environment from `test_prepare_generates_isolated_configuration_and_exact_diff`.

```python
@pytest.mark.parametrize("mode", ["review", "followup"])
def test_large_diff_goes_to_parts_not_the_prompt(mode, ...):       # 150,000-byte diff
    assert LARGE_MARKER not in prompt and len(prompt.encode()) <= 100_000
    assert all(p["path"] in prompt for p in state["parts"])
    assert all(p["token"] not in prompt for p in state["parts"])   # the end must be read, not guessed
    assert all(Path(p["path"]).is_relative_to(ci_logs) for p in state["parts"])

def test_diff_at_the_inline_limit_is_unchanged(...):               # exactly 60,000 bytes
    assert "parts" not in state and '"diff": ' in prompt

def test_small_diff_that_encodes_too_large_uses_parts(...):        # "\x01" * 50_000
    assert state["parts"]

def test_old_policy_limit_still_refuses(...):                      # policy max_diff_bytes = 60000
    with pytest.raises(ci.Refusal, match="diff limit"): ...
```

In the existing test, make the `large` case 201,000 bytes and remove the `encoded_large` case, which the new test replaces.

- [ ] **Step 2: Run them and see them fail**

Run: `uv run pytest tests/test_muse_large_diff.py tests/test_muse_github.py -q`
Expected: the new tests FAIL

- [ ] **Step 3: Implement**

Accept a policy limit from 1 to `MAX_DIFF_BYTES`, and change the message to `Diff limit must be between 1 and 200000 bytes`. Use parts when the diff is over `INLINE_DIFF_BYTES`, or when the finished prompt would be over 100,000 bytes. Write them to `ci_logs / ("muse-diff-" + uuid.uuid4().hex)` and use resolved paths. Keep the existing 100,000-byte refusal as the last check.

With parts, the final JSON is `{"reviewed_head": ..., "diff_parts": [{"path": ..., "files": [...]}]}`, and this text goes before it:

```text
The diff is too large to include here. It is split into the files listed in diff_parts, with the changed files each one contains. Each part ends with a line that starts with MUSE-PART-END. Read parts with the Read tool, without offset or limit, and batch several reads in one turn.
```

For `review`, add:

```text
Read every part before writing findings. Then check findings across parts and against the checked-out files, because a change in one part can break code in another.
```

For `followup`, add: `Read the parts that are relevant to the question.`

- [ ] **Step 4: Run the tests and see them pass**

Run: `uv run pytest tests/test_muse_large_diff.py tests/test_muse_github.py tests/test_muse_publication.py -q`
Expected: PASS

- [ ] **Step 5: Prove that the real CLI can read a part**

Extend the permission probe to read a 20,000-byte part inside a `muse-diff-*` subfolder, and assert that the result contains its end token.
Run: `uv run python tests/probes/muse_claude_permissions.py`, with the arguments in its `--help`
Use a worst-case part like the one in "Evidence", and Claude Code 2.1.325, the version the Action pins. Record the version used.
Expected: the part is readable to its end token, and the existing denied reads stay denied. If it is cut, lower `PART_BYTES` and repeat.

- [ ] **Step 6: Commit**

`feat(muse-github): review diffs up to 200,000 bytes from files`

---

### Task 3: Report and enforce coverage

**Files:**
- Modify: `CI` (new functions beside `tool_evidence`; `consolidate`; `finish`)
- Test: `tests/test_muse_large_diff.py`

**Interfaces:**
- Consumes: `state["parts"]`, and existing `execution_messages(path) -> list`.
- Produces:
  - `parts_read(messages: list, parts: list[dict]) -> set[int]`: indexes of the parts read to the end
  - `coverage(parts: list[dict], read: set[int]) -> tuple[str, bool]`: the comment text, and whether it is complete
  - `consolidate(api, state, completed=None, note: str = "")`

- [ ] **Step 1: Write the failing tests**

```python
def test_full_read_counts(): assert ci.parts_read(read_of(part), [part]) == {0}

@pytest.mark.parametrize("case", ["token_missing", "offset_used", "is_error", "other_tool",
                                  "other_path", "reused_call_id", "result_before_call"])
def test_unproven_read_does_not_count(case): assert ci.parts_read(messages(case), [part]) == set()

def test_retry_after_a_cut_read_counts(): ...   # first read lacks the token, second has it: {0}

def test_file_spanning_parts_is_covered_only_when_all_are_read():
    text, complete = ci.coverage([part(["a.py"]), part(["a.py", "b.py"])], {1})
    assert not complete and "1 of 2 files" in text and "`a.py`" in text

def test_unread_names_are_harmless_and_limited():
    text, _ = ci.coverage([part(["`@someone`\n# x"] + [f"f{i}" for i in range(30)])], set())
    assert "@someone" not in text and "\n# x" not in text and "and 11 more" in text

def test_complete_review_publishes_coverage_and_passes(...):
    assert "Coverage: all 3 changed files read." in posted_body

def test_incomplete_review_publishes_then_fails(...):
    with pytest.raises(ci.Refusal, match="did not read the whole diff"): ci.finish("review", env)
    assert "Coverage: incomplete" in posted_body and "Finding text" in posted_body

def test_failed_action_writes_coverage_to_the_summary_only(...):    # MUSE_ACTION_OUTCOME=failure
    with pytest.raises(ci.Refusal, match="Action failed"): ci.finish("review", env)
    assert "Coverage: incomplete" in job_summary and api.writes == []

def test_followup_and_inline_reviews_have_no_coverage_line(...): ...
```

- [ ] **Step 2: Run them and see them fail**

Run: `uv run pytest tests/test_muse_large_diff.py -q`
Expected: the new tests FAIL

- [ ] **Step 3: Implement**

- `parts_read`: a part counts when a `Read` call names its exact path, has no `offset` or has `offset` at most 1, and has exactly one later, non-error result containing `MUSE-PART-END <token>`. Results may be a string or a list of text blocks. Ignore call IDs that are used more than once.
- `coverage`: the complete text is `Coverage: all N changed files read.` The incomplete text is `Coverage: incomplete. Muse read X of N files. Not fully read: ...`, with at most 20 names, then `and K more`. Replace every character outside `A-Za-z0-9._/+ -` with `?`, and put each name in backticks.
- `finish`: in `review` mode with `state["parts"]`, pass the text to `consolidate`, which puts it after the `Run:` line. If incomplete, write the step summary, then raise `Refusal("Muse did not read the whole diff; see the coverage line in its review")`. When the Action failed, write the coverage text to the step summary before the existing refusal; if the run record is missing or unreadable, skip it and keep that refusal.

- [ ] **Step 4: Run all Muse tests and see them pass**

Run: `uv run pytest tests/ -q -k muse`
Expected: PASS

- [ ] **Step 5: Commit**

`feat(muse-github): report and enforce review coverage`

---

### Task 4: Let existing installations update, and document it

**Files:**
- Modify: `SKILL/references/managed/snapshots.json`, `SKILL/references/managed/audit-triage.json`, `SKILL/references/managed/README.md`
- Modify: `tests/test_muse_installer_migration.py`, `tests/test_muse_audit_installer.py`
- Modify: `SKILL/SKILL.md`, `SKILL/references/security.md`, `SKILL/references/acceptance.md`, `docs/skills/muse-github-setup.md`
- Modify: `plugins/muse-github/plugin.meta.toml` (`version = "0.8.0"`), generated manifests, `PROJECTS.md`

**Interfaces:**
- Consumes: the finished `CI` and `policy.json`.
- Produces: an installer that updates an unmodified 0.7.1 installation.

- [ ] **Step 1: Write the failing test**

Follow `test_real_0_7_0_install_updates_only_the_helper`.

```python
def test_real_0_7_1_install_updates_the_helper_and_policy(tmp_path, fixes):
    # Pin both recorded files by Git blob ID:
    #   muse_ci.py  7d61b67f9657449f29e4d131e808e775638c999c
    #   policy.json d26ad9eaadc1c0760887652db9a612d334c2b16e
    assert set(installer.plan(tmp_path, "example-org")) == {
        ".github/scripts/muse_ci.py", ".github/muse-ci/policy.json"}
```

Also test that a policy whose limit was changed by hand is refused, not overwritten. Add the matching `runtime.py` test for audit triage.

- [ ] **Step 2: Run them and see them fail**

Run: `uv run pytest tests/test_muse_installer_migration.py tests/test_muse_audit_installer.py -q`
Expected: FAIL with an installer `Conflict`

- [ ] **Step 3: Record the 0.7.1 files**

Append the exact `origin/main` text of `muse_ci.py` and `policy.json` to `snapshots.json`, and of `muse_ci.py` to `audit-triage.json` as `runtime.py`. The existing 0.7.0 tests read the last entry with `[-1]`, so point them at their own entry by blob ID.

- [ ] **Step 4: Update the docs, version and project entry**

State the 200,000-byte limit, what the coverage line means, why the check fails on an incomplete review, and how to restore the 60,000 limit. In `security.md`, say that the log folder now also holds diff parts. Add project P93 to `PROJECTS.md` with this plan's tasks. Run `just gen`.

- [ ] **Step 5: Run every check**

Run: `uv run pytest -q`, `just gen-check` and `just check-names`, in parallel
Expected: all pass

- [ ] **Step 6: Commit and open the pull request**

`feat(muse-github): update 0.7.1 installs to large reviews (0.8.0)`

---

### Task 5: Try it live before releasing

Muse uses the script on a repository's default branch, so this can only be tested after both merges. Each step that merges or opens something needs the owner's approval.

- [ ] **Step 1:** After the skills pull request merges, run the installer on a new `bitrot-sanitation-skill` worktree. Expected: exactly two changed files. Open that update, and merge it once approved.
- [ ] **Step 2:** From the updated `main`, create a branch that reverts the merge of pull request #40, which was 171,231 bytes. Add one planted bug that spans two parts: change a function's argument order in a code file, and leave a caller in a different part unchanged. Confirm with `split_diff` that they land in different parts. Open it as a non-draft pull request titled `test: Muse large review trial, do not merge`.
- [ ] **Step 3:** Record the turns, time, reported cost, coverage line, and whether Muse found the planted bug.
- [ ] **Step 4:** Repeat with a revert of pull request #34, which was 199,018 bytes, the largest under the limit. Measure the new diff first with the script's own settings; if it is over 200,000 bytes, drop one small file from the revert.
- [ ] **Step 5:** Close both trial pull requests without merging, and delete their branches.

**Pass:** both reviews finish with full coverage, in at most 40 of the 48 turns and 8 of the 10 minutes.

**If a run is incomplete or too slow:** set that repository's `max_diff_bytes` back to 60,000, lower the template's limit to the largest size that passed, and report the numbers before changing any turn or time limit.

**If the planted bug is missed:** report it. Coverage proves that Muse read the files, not that it understood them.

- [ ] **Step 6:** Add the results to `docs/skills/muse-github-setup-validation.md`, then ask the owner about a release.
