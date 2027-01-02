"""Large pull requests reach Muse as bounded files, with proof of what it read."""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import random
import string
import subprocess

import pytest

SKILL = Path(__file__).resolve().parents[1] / "plugins/muse-github/skills/muse-github-setup"
spec = importlib.util.spec_from_file_location("muse_ci_large", SKILL / "templates/.github/scripts/muse_ci.py")
ci = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ci)

FILE_NOTE = "# continued: previous part ends inside this file"
LINE_NOTE = "# continued: previous part ends inside this line"


def git(root, *args):
    env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
    return subprocess.check_output(
        ["git", "-C", str(root), "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", *args],
        env=env, stderr=subprocess.DEVNULL, text=True).strip()


def commit(root):
    git(root, "add", "-A")
    git(root, "commit", "-m", "change")
    return git(root, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "--initial-branch=main")
    return root


def section(name, size, seed=0):
    """A diff section with hunks and distinct lines, close to the requested size."""
    source = random.Random(f"{name}{seed}")
    lines = [f"diff --git a/{name} b/{name}", f"--- a/{name}", f"+++ b/{name}"]
    total = 0
    while total < size:
        if len(lines) % 60 == 3:
            lines.append(f"@@ -{len(lines)},60 +{len(lines)},60 @@")
        line = "+" + "".join(source.choices(string.ascii_letters + " ", k=source.randint(0, 90)))
        lines.append(line)
        total += len(line) + 1
    return "\n".join(lines)


def rejoin(parts):
    """Undo the split using only what the parts contain."""
    sections, inside_line = [], False
    for part in parts:
        for line in part["text"].split("\n"):
            if inside_line:
                sections[-1][-1] += line
                inside_line = False
            elif line == LINE_NOTE:
                inside_line = True
            elif line.startswith("diff --git "):
                sections.append([line])
            elif line != FILE_NOTE:
                sections[-1].append(line)
    return ["\n".join(lines) for lines in sections]


def assert_bounded(parts):
    for part in parts:
        assert len(part["text"].encode()) <= ci.PART_BYTES - 60  # Room for the end line.
        assert part["text"].count("\n") <= ci.PART_LINES - 2


def test_sections_match_names_for_rename_type_change_and_odd_names(repo):
    (repo / "a b.txt").write_text("".join(f"{n}\n" for n in range(50)))
    (repo / "t").write_text("hi\n")
    (repo / 'é"q.md').write_text("x\n")
    base = commit(repo)
    git(repo, "mv", "a b.txt", "moved.txt")
    (repo / "t").unlink()
    (repo / "t").symlink_to("moved.txt")
    (repo / 'é"q.md').write_text("x\ny\n")
    head = commit(repo)
    sections = ci.diff_sections(repo, base, head)
    assert [name for name, _ in sections] == ["moved.txt", "t", "t", 'é"q.md']
    assert all(text.startswith("diff --git ") for _, text in sections)
    assert "rename from a b.txt" in sections[0][1]


def test_binary_mode_and_empty_file_changes_keep_their_sections(repo):
    (repo / "run.sh").write_text("echo\n")
    base = commit(repo)
    (repo / "run.sh").chmod(0o755)
    (repo / "blob.bin").write_bytes(b"a\0b")
    (repo / "empty").write_text("")
    head = commit(repo)
    assert [name for name, _ in ci.diff_sections(repo, base, head)] == ["blob.bin", "empty", "run.sh"]


def test_content_that_looks_like_a_header_does_not_split(repo):
    (repo / "app.py").write_text("one\n")
    base = commit(repo)
    (repo / "app.py").write_text("one\ndiff --git a/x b/x\n")
    head = commit(repo)
    assert [name for name, _ in ci.diff_sections(repo, base, head)] == ["app.py"]


def test_section_count_mismatch_is_refused(repo, monkeypatch):
    real = ci.git
    monkeypatch.setattr(ci, "git", lambda root, *args: "" if "--raw" in args else real(root, *args))
    (repo / "app.py").write_text("one\n")
    base = commit(repo)
    (repo / "app.py").write_text("two\n")
    head = commit(repo)
    with pytest.raises(ci.Refusal, match="Diff sections do not match the changed files"):
        ci.diff_sections(repo, base, head)


@pytest.mark.parametrize("path,group", [
    ("src/app.py", 0), (".github/workflows/ci.yml", 0), ("src/contest.py", 0),
    ("tests/test_app.py", 1), ("pkg/evals/case.json", 1), ("src/app.test.ts", 1),
    ("pkg/app_test.go", 1), ("src/app.spec.ts", 1), ("test_app.py", 1),
    ("docs/guide.md", 2), ("docs/conf.py", 2), ("README.md", 2), ("tests/README.md", 1)])
def test_diff_group(path, group):
    assert ci.diff_group(path) == group


def test_parts_are_bounded_ordered_and_lossless():
    sections = [("README.md", section("README.md", 30_000)),
                ("tests/test_a.py", section("tests/test_a.py", 30_000)),
                ("src/a.py", section("src/a.py", 50_000)), ("src/b.py", section("src/b.py", 500))]
    parts = ci.split_diff(sections)
    assert_bounded(parts)
    assert parts[0]["files"] == ["src/a.py"] and parts[-1]["files"] == ["README.md"]
    assert rejoin(parts) == [sections[i][1] for i in (2, 3, 1, 0)]


def test_small_files_share_a_part_and_are_not_cut():
    sections = [(f"src/{n}.py", section(f"src/{n}.py", 7_000)) for n in range(5)]
    parts = ci.split_diff(sections)
    assert [part["files"] for part in parts] == [["src/0.py", "src/1.py"], ["src/2.py", "src/3.py"], ["src/4.py"]]
    assert not any("# continued" in part["text"] for part in parts)


def test_long_files_are_cut_at_hunks():
    parts = ci.split_diff([("src/a.py", section("src/a.py", 50_000))])
    assert all(part["text"].startswith(FILE_NOTE + "\n@@ ") for part in parts[1:])


def test_many_short_lines_respect_the_line_limit():
    text = "diff --git a/n b/n\n" + "\n".join("+" for _ in range(5_000))
    parts = ci.split_diff([("n", text)])
    assert_bounded(parts)
    assert rejoin(parts) == [text]


@pytest.mark.parametrize("before", [0, 19_000])
def test_one_line_longer_than_a_part_is_split_without_loss(before):
    text = section("m.js", before) + "\n+" + "é" * 30_000 + "\n+after"
    parts = ci.split_diff([("m.js", text)])
    assert len(parts) > 3
    assert_bounded(parts)
    assert rejoin(parts) == [text]


@pytest.mark.parametrize("seed", range(40))
def test_random_diffs_are_lossless(seed):
    source = random.Random(seed)
    sections = []
    for n in range(source.randint(1, 12)):
        name = source.choice(["src/f", "tests/f", "docs/f"]) + str(n)
        text = section(name, source.choice([0, 10, 3_000, 19_850, 45_000]), seed)
        if source.random() < 0.3:
            text += "\n+" + "x" * source.choice([19_700, 19_850, 19_900, 20_000, 41_000])
        sections.append((name, text))
    parts = ci.split_diff(sections)
    assert_bounded(parts)
    assert sorted(rejoin(parts)) == sorted(text for _, text in sections)


def test_written_parts_use_fixed_names_and_unique_end_tokens(tmp_path):
    written = ci.write_parts(tmp_path / "d", [{"files": ["../../evil"], "text": "x"}, {"files": ["b"], "text": "y"}])
    assert [Path(part["path"]).name for part in written] == ["part-01.diff", "part-02.diff"]
    assert [part["files"] for part in written] == [["../../evil"], ["b"]]
    assert len({part["token"] for part in written}) == 2
    assert Path(written[0]["path"]).read_text() == f"x\nMUSE-PART-END {written[0]['token']}\n"
    assert (tmp_path / "d").stat().st_mode & 0o777 == 0o700
    assert Path(written[0]["path"]).stat().st_mode & 0o777 == 0o600


class API:
    """GitHub stand-in that records writes."""
    def __init__(self, pr):
        self.pr, self.comments, self.writes = pr, [], []

    def get(self, path):
        if "/pulls/" in path:
            return self.pr
        if path.startswith("users/"):
            return {"type": "User"}
        return {"permission": "write"} if path.endswith("/permission") else None

    def pages(self, path):
        return list(self.comments)

    def request(self, method, path, data=None):
        self.writes.append((method, path, data))


def action_outputs(path):
    result, lines = {}, iter(path.read_text().split("\n"))
    for line in lines:
        if "<<" in line:
            name, delimiter = line.split("<<", 1)
            result[name] = "\n".join(iter(lambda: next(lines), delimiter))
    return result


class Prepared:
    def __init__(self, tmp_path, monkeypatch, files, mode="review", limit=200_000):
        root = tmp_path / "checkout"
        config = root / ".github/muse-ci"
        config.mkdir(parents=True)
        git(root, "init", "--initial-branch=main")
        (config / "policy.json").write_text(json.dumps(
            {"schema_version": 2, "model": ci.MODEL, "organization": "org", "max_diff_bytes": limit}))
        (config / "review-settings.json").write_text("{}")
        (root / "base.txt").write_text("base\n")
        base = commit(root)
        git(root, "checkout", "-b", "feature")
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text)
        self.head = commit(root)
        remote = tmp_path / "remote.git"
        remote.mkdir()
        git(remote, "init", "--bare")
        git(root, "remote", "add", "origin", str(remote))
        git(root, "push", "origin", "feature", "main")
        git(root, "checkout", "--detach", base)
        repository = {"full_name": "org/repo", "owner": {"type": "Organization", "login": "org"},
                      "default_branch": "main"}
        pr = {"number": 1, "state": "open", "draft": False, "user": {"type": "User", "login": "author"},
              "head": {"ref": "feature", "sha": self.head, "repo": {"full_name": "org/repo"}},
              "base": {"ref": "main", "sha": base}}
        event = {"repository": repository, "pull_request": pr, "action": "opened"}
        if mode == "followup":
            event = {"repository": repository, "action": "created", "issue": {"number": 1, "pull_request": {"url": "x"}},
                     "comment": {"id": 9, "user": {"type": "User", "login": "actor"}, "body": "@muse Explain."}}
        (tmp_path / "event.json").write_text(json.dumps(event))
        self.temp = tmp_path / "temp"
        self.temp.mkdir()
        self.env = {
            "GITHUB_WORKSPACE": str(root), "GITHUB_EVENT_PATH": str(tmp_path / "event.json"),
            "GITHUB_EVENT_NAME": "pull_request" if mode == "review" else "issue_comment",
            "GITHUB_REPOSITORY": "org/repo", "GITHUB_ACTOR": "actor", "MUSE_TRIGGERING_ACTOR": "actor",
            "MUSE_TRUSTED_BASE_SHA": base, "GITHUB_RUN_ID": "10", "RUNNER_TEMP": str(self.temp),
            "GITHUB_ENV": str(tmp_path / "env"), "GITHUB_OUTPUT": str(tmp_path / "output"),
            "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"), "GH_TOKEN": "fake"}
        self.api, self.mode, self.tmp_path = API(pr), mode, tmp_path
        monkeypatch.setattr(ci, "GitHub", lambda token: self.api)

    def run(self):
        ci.prepare(self.mode, self.env)
        self.outputs = action_outputs(self.tmp_path / "output")
        self.state_path = action_outputs(self.tmp_path / "env")["MUSE_CI_STATE"]
        self.state = json.loads(Path(self.state_path).read_text())
        self.prompt = self.outputs["prompt"]
        return self


def text_of(size, marker=""):
    source = random.Random(size)
    lines, total = [marker], 0
    while total < size:
        lines.append("".join(source.choices(string.ascii_letters, k=70)))
        total += 71
    return "\n".join(lines) + "\n"


@pytest.mark.parametrize("mode", ["review", "followup"])
def test_large_diff_goes_to_parts_not_the_prompt(tmp_path, monkeypatch, mode):
    run = Prepared(tmp_path, monkeypatch, {"src/a.py": text_of(100_000, "LARGE_MARKER"), "docs/b.md": text_of(50_000)},
                   mode).run()
    parts = run.state["parts"]
    assert "LARGE_MARKER" not in run.prompt and len(run.prompt.encode()) <= 100_000
    assert "LARGE_MARKER" in Path(parts[0]["path"]).read_text()
    assert all(part["token"] not in run.prompt for part in parts)  # The end must be read, not guessed.
    logs = Path(run.outputs["ci_logs"])
    assert all(Path(part["path"]).parent.parent == logs for part in parts)
    payload = json.loads(run.prompt[run.prompt.index('{"reviewed_head"'):])
    assert payload == {"reviewed_head": run.head,
                       "diff_parts": [{"path": part["path"], "files": part["files"]} for part in parts]}
    assert "without offset or limit" in run.prompt
    assert ("Read every part before writing findings." in run.prompt) is (mode == "review")
    assert ("Read the parts that are relevant to the question." in run.prompt) is (mode == "followup")


def test_part_files_stay_readable_under_the_generated_permissions(tmp_path, monkeypatch):
    run = Prepared(tmp_path, monkeypatch, {"src/a.py": text_of(70_000)}).run()
    deny = json.loads(Path(run.outputs["settings"]).read_text())["permissions"]["deny"]
    folder = str(Path(run.state["parts"][0]["path"]).parent)
    assert not any(rule.startswith("Read(//") and folder.startswith("/" + rule[7:].rstrip("*)").rstrip("/") + "/")
                   for rule in deny)


@pytest.mark.parametrize("size,uses_parts", [(60_000, False), (60_001, True)])
def test_inline_limit_boundary(tmp_path, monkeypatch, size, uses_parts):
    run = Prepared(tmp_path, monkeypatch, {"a.py": "x"})
    monkeypatch.setattr(ci, "INLINE_DIFF_BYTES", 0)
    overhead = len("".join(text for _, text in ci.diff_sections(
        Path(run.env["GITHUB_WORKSPACE"]), run.env["MUSE_TRUSTED_BASE_SHA"], run.head)).encode())
    monkeypatch.setattr(ci, "INLINE_DIFF_BYTES", 60_000)
    second = tmp_path / "second"
    second.mkdir()
    run = Prepared(second, monkeypatch, {"a.py": "x" * (size - overhead + 1)}).run()
    assert ("parts" in run.state) is uses_parts
    assert ('"diff": ' in run.prompt) is not uses_parts


def test_small_diff_that_encodes_too_large_uses_parts(tmp_path, monkeypatch):
    run = Prepared(tmp_path, monkeypatch, {"a.txt": "\x01" * 50_000}).run()
    assert run.state["parts"] and "\\u0001" not in run.prompt


@pytest.mark.parametrize("size,limit", [(70_000, 60_000), (201_000, 200_000)])
def test_diff_over_the_policy_limit_is_refused(tmp_path, monkeypatch, size, limit):
    run = Prepared(tmp_path, monkeypatch, {"a.py": text_of(size)}, limit=limit)
    with pytest.raises(ci.Refusal, match="diff limit"):
        run.run()
    assert not (tmp_path / "output").exists()


@pytest.mark.parametrize("limit", [0, 200_001, True, "60000"])
def test_invalid_policy_limit_is_refused(tmp_path, monkeypatch, limit):
    with pytest.raises(ci.Refusal, match="between 1 and 200000 bytes"):
        Prepared(tmp_path, monkeypatch, {"a.py": "x\n"}, limit=limit).run()


def test_template_policy_allows_the_full_size():
    policy = json.loads((SKILL / "templates/.github/muse-ci/policy.json").read_text())
    assert policy["max_diff_bytes"] == ci.MAX_DIFF_BYTES == 200_000


PART = {"path": "/logs/part-01.diff", "files": ["a.py"], "token": "f" * 32}
END = f"10\t{ci.PART_END} {PART['token']}"


def call(identifier, path=PART["path"], name="Read", **extra):
    return {"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": identifier, "name": name, "input": {"file_path": path, **extra}}]}}


def result(identifier, content=END, **extra):
    return {"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": identifier, "content": content, **extra}]}}


@pytest.mark.parametrize("messages", [
    [call("1"), result("1")],
    [call("1"), result("1", [{"type": "text", "text": END}])],
    [call("1", offset=1, limit=2_000), result("1")],
    [call("1"), result("1", "1\tcut off"), call("2"), result("2")],
], ids=["string", "blocks", "from_line_one", "retry_after_cut"])
def test_full_read_counts(messages):
    assert ci.parts_read(messages, [PART]) == {0}


@pytest.mark.parametrize("messages", [
    [call("1"), result("1", "1\tcut off")],
    [call("1", offset=900), result("1")],
    [call("1"), result("1", is_error=True)],
    [call("1", name="Grep"), result("1")],
    [call("1", path="/logs/part-02.diff"), result("1")],
    [call("1"), call("1"), result("1")],
    [result("1"), call("1")],
    [call("1"), result("1"), result("1")],
    [call("1")],
    [{"type": "assistant", "message": {"content": [{"type": "text", "text": END}]}}],
    [None, {"type": "user"}, {"type": "user", "message": {"content": [None, {"type": "tool_result"}]}}],
], ids=["token_missing", "offset_used", "is_error", "other_tool", "other_path", "reused_call_id",
        "result_before_call", "two_results", "no_result", "claimed_in_text", "malformed"])
def test_unproven_read_does_not_count(messages):
    assert ci.parts_read(messages, [PART]) == set()


def test_file_spanning_parts_is_covered_only_when_all_are_read():
    parts = [{"files": ["a.py"]}, {"files": ["a.py", "b.py"]}]
    text, complete = ci.coverage(parts, {1})
    assert not complete
    assert text == "Coverage: incomplete. Muse read 1 of 2 files. Not fully read: `a.py`"
    assert ci.coverage(parts, {0, 1}) == ("Coverage: all 2 changed files read.", True)


def test_unread_names_are_harmless_and_limited():
    text, complete = ci.coverage([{"files": ["`@someone`\n# x"] + [f"f{n}" for n in range(30)]}], set())
    assert not complete and "`??someone??? x`" in text
    assert "@" not in text and "\n" not in text
    assert "`f18`" in text and "`f19`" not in text and text.endswith("and 11 more")


def finish(run, skip=0, outcome="success", execution=True):
    """Finish a prepared run in which the model read all but the last `skip` parts."""
    url = "https://github.com/org/repo/pull/1#issuecomment-5"
    run.api.comments = [{"id": 5, "user": {"login": "github-actions[bot]", "type": "Bot"}, "html_url": url,
                         "body": "Finding text https://github.com/org/repo/actions/runs/10"}]
    parts = run.state.get("parts", [])
    messages = []
    for number, part in enumerate(parts[:len(parts) - skip]):
        messages += [call(f"r{number}", part["path"]), result(f"r{number}", Path(part["path"]).read_text())]
    messages += [
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "u", "input": {"body": "done"},
                                                       "name": "mcp__github_comment__update_claude_comment"}]}},
        result("u", json.dumps({"id": 5, "html_url": url})),
        {"type": "result", "subtype": "success", "is_error": False}]
    path = run.tmp_path / "execution.json"
    if execution:
        path.write_text(json.dumps(messages))
    ci.finish(run.mode, {**run.env, "MUSE_CI_STATE": run.state_path, "MUSE_EXECUTION_FILE": str(path),
                         "MUSE_ACTION_OUTCOME": outcome, "MUSE_ACTION_CONCLUSION": outcome})


LARGE = {"src/a.py": text_of(50_000), "src/b.py": text_of(40_000), "docs/c.md": text_of(5_000)}


def test_complete_review_publishes_coverage_and_passes(tmp_path, monkeypatch):
    run = Prepared(tmp_path, monkeypatch, LARGE).run()
    finish(run)
    body = run.api.writes[0][2]["body"]
    assert "actions/runs/10\nCoverage: all 3 changed files read.\n\nFinding text" in body
    assert "Coverage: all 3 changed files read." in (tmp_path / "summary").read_text()


def test_incomplete_review_publishes_then_fails(tmp_path, monkeypatch):
    run = Prepared(tmp_path, monkeypatch, LARGE).run()
    with pytest.raises(ci.Refusal, match="did not read the whole diff"):
        finish(run, skip=1)
    assert [write[0] for write in run.api.writes] == ["POST", "DELETE"]
    body = run.api.writes[0][2]["body"]
    assert "Coverage: incomplete. Muse read" in body and "`docs/c.md`" in body and "Finding text" in body
    assert "Coverage: incomplete" in (tmp_path / "summary").read_text()
    assert "completed for" not in (tmp_path / "summary").read_text()


def test_failed_action_writes_coverage_to_the_summary_only(tmp_path, monkeypatch):
    run = Prepared(tmp_path, monkeypatch, LARGE).run()
    with pytest.raises(ci.Refusal, match="Action failed"):
        finish(run, skip=2, outcome="failure")
    assert "Coverage: incomplete" in (tmp_path / "summary").read_text()
    assert run.api.writes == []


def test_failed_action_without_a_run_record_keeps_its_refusal(tmp_path, monkeypatch):
    run = Prepared(tmp_path, monkeypatch, LARGE).run()
    with pytest.raises(ci.Refusal, match="Action failed"):
        finish(run, outcome="failure", execution=False)
    assert "Coverage" not in (tmp_path / "summary").read_text()


@pytest.mark.parametrize("files,mode", [({"a.py": "x\n"}, "review"), (LARGE, "followup")])
def test_small_reviews_and_followups_have_no_coverage_check(tmp_path, monkeypatch, files, mode):
    run = Prepared(tmp_path, monkeypatch, files, mode).run()
    finish(run, skip=len(run.state.get("parts", [])))
    assert "Coverage" not in json.dumps(run.api.writes) + (tmp_path / "summary").read_text()


def test_files_git_shows_without_content_are_not_claimed_as_read(tmp_path, monkeypatch):
    # A PR can hide a file from its own diff through .gitattributes.
    run = Prepared(tmp_path, monkeypatch, {
        ".gitattributes": "*.py -diff\n", "src/hidden.py": text_of(5_000),
        "docs/big.md": "Binary files are only mentioned here\n" + text_of(70_000)}).run()
    finish(run)
    body = run.api.writes[0][2]["body"]
    assert "files read." not in body
    assert ("Coverage: Muse read the whole diff, but Git showed no content for 1 of 3 files: `src/hidden.py`\n") in body


def test_incomplete_coverage_also_names_files_without_content():
    text, complete = ci.coverage([{"files": ["a.py", "`x`.png"]}, {"files": ["b.py"]}], {0}, ["`x`.png"])
    assert not complete
    assert text == ("Coverage: incomplete. Muse read 1 of 3 files. Not fully read: `b.py`. "
                    "Git showed no content for 1 of 3 files: `?x?.png`")


def test_a_file_both_hidden_and_unread_is_subtracted_once():
    text, complete = ci.coverage([{"files": ["a.py"]}, {"files": ["b.py", "x.png"]}], {0}, ["x.png"])
    assert not complete
    assert "Muse read 1 of 3 files. Not fully read: `b.py`, `x.png`. " in text
