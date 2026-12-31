"""Tests for repo-finder's optional repo index: reading, refresh and search."""

import os
import shutil
import time

import pytest
from index_helpers import (FINDER, INDEX_URL, build_index, entry, git,
                           load_script, push_entry)


@pytest.fixture(scope="module")
def rf():
    return load_script(FINDER)


@pytest.fixture()
def index_tree(tmp_path, monkeypatch):
    return build_index(tmp_path, monkeypatch, [
        entry("example-org/alpha", 1), entry("example-org/beta", 2)])


def marker(index):
    return index["clone"] / ".git" / "repo-finder-refreshed"


# --- settings and URLs ---

@pytest.mark.parametrize("url", [
    "https://github.com/Example-Org/Alpha", "https://github.com/example-org/alpha.git",
    "git@github.com:example-org/alpha.git", "ssh://git@github.com/example-org/alpha.git"])
def test_github_slug_normalizes(rf, url):
    assert rf.github_slug(url) == "example-org/alpha"


@pytest.mark.parametrize("url", [
    None, "", "https://gitlab.com/example-org/alpha", "/srv/git/alpha.git",
    "https://github.com/example-org", "https://notgithub.com/example-org/alpha"])
def test_github_slug_rejects_other_urls(rf, url):
    assert rf.github_slug(url) is None


def test_index_requires_path_and_repo(rf, capsys):
    with pytest.raises(SystemExit) as e:
        rf.index_settings({"index": {"path": "~/x"}})
    assert e.value.code == 1


@pytest.mark.parametrize("bad", [
    {"path": "~/x", "repo": "not a url"},
    {"path": 3, "repo": INDEX_URL},
    {"path": "~/x", "repo": INDEX_URL, "auto_add_owners": "example-org"}])
def test_index_rejects_bad_values(rf, capsys, bad):
    with pytest.raises(SystemExit) as e:
        rf.index_settings({"index": bad})
    assert e.value.code == 1


def test_no_index_section_is_none(rf):
    assert rf.index_settings({}) is None


def test_index_settings_defaults(rf):
    s = rf.index_settings({"index": {"path": "~/repo-index", "repo": INDEX_URL}})
    assert s["path"].is_absolute() and s["path"].name == "repo-index"
    assert s["auto_add_owners"] == []


# --- state and entries ---

def test_index_states(rf, index_tree):
    s, tmp = index_tree["settings"], index_tree["tmp"]
    assert rf.index_state(s) == "ok"
    assert rf.index_state({**s, "path": tmp / "missing"}) == "absent"
    (tmp / "plain").mkdir()
    assert rf.index_state({**s, "path": tmp / "plain"}) == "mismatch"
    assert rf.index_state(
        {**s, "repo": "https://github.com/example-org/else.git"}) == "mismatch"
    # a plain directory inside the clone must not pass as the clone
    assert rf.index_state({**s, "path": s["path"] / "repos"}) == "mismatch"
    assert rf.index_state(
        {**s, "repo": "git@github.com:Example-Org/Repo-Index.git"}) == "ok"
    (s["path"] / "index.json").write_text('{"schema_version": 2}')
    assert rf.index_state(s) == "unsupported"


def test_malformed_entry_skipped(rf, index_tree, capsys):
    bad = index_tree["clone"] / "repos" / "example-org" / "broken.json"
    bad.write_text("{")
    (bad.parent / "shape.json").write_text('{"github": {"id": 9}, "curated": {}}')
    names = [e["github"]["full_name"] for e in rf.load_entries(index_tree["clone"])]
    assert names == ["example-org/alpha", "example-org/beta"]
    err = capsys.readouterr().err
    assert "broken.json" in err and "shape.json" in err


# --- refresh ---

def test_refresh_fast_forwards(rf, index_tree):
    push_entry(index_tree, entry("example-org/gamma", 3))
    assert rf.refresh_index(index_tree["settings"], "force") is None
    names = [e["github"]["full_name"] for e in rf.load_entries(index_tree["clone"])]
    assert "example-org/gamma" in names


def test_refresh_interval(rf, index_tree):
    """The remote is removed after a success, so any fetch would fail."""
    s = index_tree["settings"]
    assert rf.refresh_index(s, "auto") is None
    shutil.rmtree(index_tree["bare"])
    assert rf.refresh_index(s, "auto") is None
    old = time.time() - 11 * 60
    os.utime(marker(index_tree), (old, old))
    assert rf.refresh_index(s, "auto")
    assert rf.refresh_index(s, "skip") is None


def test_refresh_offline(rf, index_tree):
    s = index_tree["settings"]
    assert rf.refresh_index(s, "force") is None
    old = time.time() - 3600
    os.utime(marker(index_tree), (old, old))
    before = marker(index_tree).stat().st_mtime
    shutil.rmtree(index_tree["bare"])
    assert rf.refresh_index(s, "force")
    assert len(rf.load_entries(index_tree["clone"])) == 2
    assert marker(index_tree).stat().st_mtime == before


@pytest.mark.parametrize("state", ["diverged", "branch", "detached"])
def test_refresh_leaves_clone_alone(rf, index_tree, state):
    clone = index_tree["clone"]
    if state == "diverged":
        (clone / "local.txt").write_text("mine\n")
        git("add", ".", cwd=clone)
        git("commit", "-q", "-m", "local", cwd=clone)
    elif state == "branch":
        git("checkout", "-q", "-b", "other", cwd=clone)
    else:
        git("checkout", "-q", "--detach", cwd=clone)
    (clone / "dirty.txt").write_text("unsaved\n")
    push_entry(index_tree, entry("example-org/gamma", 3))

    def snapshot():
        return (git("rev-parse", "HEAD", cwd=clone),
                git("branch", "--show-current", cwd=clone),
                git("status", "--porcelain", cwd=clone))
    before = snapshot()
    assert rf.refresh_index(index_tree["settings"], "force")
    assert snapshot() == before


def test_network_limit_kills_child_processes(rf):
    """git starts helpers that inherit its output pipe; killing only git would
    leave the call waiting for them."""
    start = time.time()
    r = rf.run_cmd(["sh", "-c", "sleep 20 & wait"], timeout=0.5)
    assert r.returncode != 0 and "timed out" in r.stderr
    assert time.time() - start < 5
