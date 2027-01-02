"""Large pull requests reach Muse as bounded files, with proof of what it read."""
from __future__ import annotations

import importlib.util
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
