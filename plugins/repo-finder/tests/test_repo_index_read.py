"""Tests for repo-finder's optional repo index: reading, refresh and search."""

import fcntl
import json
import os
import shutil
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from index_helpers import (FINDER, INDEX_URL, FakeGitHub, api_repo, build_index,
                           entry, git, load_script, push_entry, run_script)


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
    "git@github.com:example-org/alpha.git", "ssh://git@github.com/example-org/alpha.git",
    "https://www.github.com/example-org/alpha/"])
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
    (bad.parent / "typed.json").write_text(
        json.dumps(entry("example-org/typed", 8, description=42)))
    (bad.parent / "noowner.json").write_text(
        json.dumps(entry("noowner", 7)))
    (bad.parent / "deep.json").write_text("[" * 200_000)
    entries, skipped = rf.load_entries(index_tree["clone"])
    assert [e["github"]["full_name"] for e in entries] == [
        "example-org/alpha", "example-org/beta"]
    assert len(skipped) == 5
    for name in ("broken.json", "shape.json", "typed.json", "deep.json",
                 "noowner.json"):
        assert any(name in reason for reason in skipped)


# --- refresh ---

def test_refresh_fast_forwards(rf, index_tree):
    push_entry(index_tree, entry("example-org/gamma", 3))
    assert rf.refresh_index(index_tree["settings"], "force") is None
    names = [e["github"]["full_name"] for e in rf.load_entries(index_tree["clone"])[0]]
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
    assert len(rf.load_entries(index_tree["clone"])[0]) == 2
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


def test_branch_is_checked_within_the_interval(rf, index_tree):
    s = index_tree["settings"]
    assert rf.refresh_index(s, "auto") is None
    git("checkout", "-q", "-b", "other", cwd=index_tree["clone"])
    assert "other" in rf.refresh_index(s, "auto")


def test_refresh_reports_a_renamed_default_branch(rf, index_tree):
    git("branch", "-m", "main", "trunk", cwd=index_tree["bare"])
    assert "main" in (rf.refresh_index(index_tree["settings"], "force") or "")
    assert not marker(index_tree).exists()


def test_symlinked_repos_folder_is_not_followed(rf, index_tree):
    clone = index_tree["clone"]
    (clone / "repos").rename(clone / "elsewhere")
    (clone / "repos").symlink_to("elsewhere")
    entries, skipped = rf.load_entries(clone)
    assert entries == [] and "symbolic link" in skipped[0]


def test_refresh_never_stashes(rf, index_tree):
    clone = index_tree["clone"]
    git("config", "merge.autoStash", "true", cwd=clone)
    mine = clone / "repos" / "example-org" / "alpha.json"
    mine.write_text("my unsaved edit\n")
    push_entry(index_tree, entry("example-org/alpha", 1, summary="Upstream."))
    head = git("rev-parse", "HEAD", cwd=clone)
    reason = rf.refresh_index(index_tree["settings"], "force")
    assert "overwritten" in reason
    assert mine.read_text() == "my unsaved edit\n"
    assert git("rev-parse", "HEAD", cwd=clone) == head
    assert git("stash", "list", cwd=clone) == ""


def test_parallel_refreshes_all_succeed(rf, index_tree):
    """Agents look repos up at the same time; git's ref lock must not turn that
    into an incomplete search."""
    for i in range(3):
        push_entry(index_tree, entry("example-org/gamma", 3, summary=f"v{i}"))
        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(
                lambda _: rf.refresh_index(index_tree["settings"], "force"), range(8)))
        assert results == [None] * 8


def test_parallel_refreshes_never_overlap_merges(rf, index_tree, monkeypatch):
    """git reads its index before locking it, so an overlapping merge can take the
    other one's new files for local edits and refuse."""
    bin_dir = index_tree["tmp"] / "git-bin"
    bin_dir.mkdir()
    shim = bin_dir / "git"
    shim.write_text(f"""#!/bin/sh
case " $* " in *" merge "*) ;; *) exec {shutil.which("git")} "$@" ;; esac
echo merge >> {bin_dir}/merges
mkdir {bin_dir}/busy || echo overlap >> {bin_dir}/overlaps
sleep 0.05
{shutil.which("git")} "$@"
code=$?
rmdir {bin_dir}/busy
exit $code
""")
    shim.chmod(0o755)
    push_entry(index_tree, entry("example-org/gamma", 3))
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(
            lambda _: rf.refresh_index(index_tree["settings"], "force"), range(8)))
    assert (bin_dir / "merges").read_text().count("merge") == 8
    assert not (bin_dir / "overlaps").exists()
    assert results == [None] * 8


def test_refresh_stops_waiting_for_a_stuck_one(rf, index_tree, monkeypatch):
    monkeypatch.setattr(rf, "NETWORK_LIMIT", 0.3)
    push_entry(index_tree, entry("example-org/gamma", 3))
    with open(index_tree["clone"] / ".git" / "repo-finder-refresh.lock", "w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        reason = rf.refresh_index(index_tree["settings"], "force")
        assert "another refresh" in (reason or "")
        assert not marker(index_tree).exists()
    assert rf.refresh_index(index_tree["settings"], "force") is None


def test_refresh_reports_an_unusable_lock_file(rf, index_tree):
    """The caller falls back to the saved entries, so this must not raise."""
    (index_tree["clone"] / ".git" / "repo-finder-refresh.lock").mkdir()
    assert "cannot lock" in rf.refresh_index(index_tree["settings"], "force")
    assert not marker(index_tree).exists()


def test_timeout_lets_the_command_clean_up(rf, tmp_path):
    """git removes its lock files on SIGTERM; after SIGKILL they would stay."""
    lock = tmp_path / "lock"
    rf.run_cmd(["sh", "-c", f"touch {lock}; trap 'rm {lock}; exit 1' TERM; "
                "while :; do sleep 0.05; done"], timeout=0.5)
    assert not lock.exists()


def test_network_limit_kills_child_processes(rf):
    """git starts helpers that inherit its output pipe; killing only git would
    leave the call waiting for them."""
    start = time.time()
    r = rf.run_cmd(["sh", "-c", "sleep 20 & wait"], timeout=0.5)
    assert r.returncode != 0 and "timed out" in r.stderr
    assert time.time() - start < 5


# --- search ---

@pytest.mark.parametrize("q,hit", [
    ("eye gaze", True), ("eye-gaze", True), ("gaze EYE", True),
    ("eye_gaze video", True), ("eye tracking", False),
    ("example-org", False), ("example-org/duo", True), ("team-b/duo", False), ("fixes/duo", False), ("--", False)])
def test_entry_matches(rf, q, hit):
    e = {"github": {"full_name": "example-org/duo", "description": "Eye-gaze correction", "topics": []},
         "curated": {"summary": "Fixes gaze in video.", "topics": ["ios"]}}
    assert rf.entry_matches(e, q) is hit


class World:
    """An index, a folder of local repos, a config, and a fake GitHub."""

    def __init__(self, tmp, monkeypatch, entries, owners=("example-org",)):
        self.index = build_index(tmp, monkeypatch, entries)
        self.gh = FakeGitHub(tmp, monkeypatch)
        self.gh.add("search/repositories", {"total_count": 0, "items": []})
        self.root, self.config = tmp / "c", tmp / "config.toml"
        self.root.mkdir()
        self.base = (f'[[roots]]\npath = "{self.root}"\n'
                     '[orgs]\nowned = ["example-org"]\n[remote]\nenabled = true\n')
        self.configure(owners)

    def configure(self, owners=("example-org",), path=None):
        self.config.write_text(
            self.base + f'[index]\npath = "{path or self.index["clone"]}"\n'
            f'repo = "{INDEX_URL}"\nauto_add_owners = {json.dumps(list(owners))}\n')

    def local(self, name, origin):
        path = self.root / name
        path.mkdir(parents=True)
        git("init", "-q", "-b", "main", cwd=path)
        git("commit", "-q", "--allow-empty", "-m", "init", cwd=path)
        if origin:
            git("remote", "add", "origin", origin, cwd=path)
        return path

    def search_finds(self, *full_names):
        items = [api_repo(n, 900 + i) for i, n in enumerate(full_names)]
        self.gh.add("search/repositories", {"total_count": len(items), "items": items})

    def run(self, *args):
        return run_script(FINDER, self.config, *args)

    def json(self, *args):
        r = self.run(*args, "--json")
        assert r.returncode == 0, r.stderr
        return json.loads(r.stdout)

    def networkless(self):
        self.gh.fail_all()
        shutil.rmtree(self.index["bare"])


@pytest.fixture()
def world(tmp_path, monkeypatch):
    def make(*entries, **kw):
        return World(tmp_path, monkeypatch, entries, **kw)
    return make


def test_no_index_output_identical(world):
    w = world()
    w.local("alpha", "https://github.com/example-org/alpha.git")
    w.config.write_text(w.base)
    assert "index" not in w.run("find", "alpha").stdout.replace(str(w.root), "")
    assert "indexed" not in w.json("find", "alpha")[0]


def test_index_without_config(world):
    w = world()
    w.config.write_text(w.base)
    r = w.run("index")
    assert r.returncode == 3 and "[index]" in r.stderr


def test_local_hit_makes_no_network_call(world):
    w = world(entry("example-org/alpha", 1, summary="Sorts photos."))
    w.local("alpha", "git@github.com:Example-Org/Alpha.git")
    w.networkless()
    r = w.run("find", "alpha")
    assert r.returncode == 0 and "Sorts photos." in r.stdout
    assert r.stderr == "" and w.gh.calls() == []
    hit = w.json("find", "alpha")[0]
    assert hit["indexed"] is True and hit["auto_add"] is False
    assert hit["summary"] == "Sorts photos." and hit["topics"] == ["example"]


def test_local_hit_not_indexed(world):
    w = world()
    w.local("alpha", "https://github.com/example-org/alpha.git")
    assert "index   not indexed (auto-add)" in w.run("find", "alpha").stdout
    assert w.json("find", "alpha")[0]["auto_add"] is True
    w.configure(owners=["someone-else"])
    out = w.run("find", "alpha").stdout
    assert "index   not indexed\n" in out


def test_nested_copy_is_never_auto_added(world):
    w = world()
    w.local("outer", None)
    w.local("outer/vendor/alpha", "https://github.com/example-org/alpha.git")
    assert w.json("find", "alpha")[0]["auto_add"] is False


def test_local_hit_with_absent_index(world):
    w = world()
    w.local("alpha", "https://github.com/example-org/alpha.git")
    w.configure(path=w.index["tmp"] / "missing")
    r = w.run("find", "alpha")
    assert r.returncode == 0 and "not downloaded" in r.stderr
    hit = w.json("find", "alpha")[0]
    assert hit["indexed"] is None and hit["auto_add"] is False


def test_index_hit_shows_local_path(world):
    w = world(entry("example-org/duo", 1, summary="Corrects eye gaze."))
    path = w.local("other-name", "git@github.com:example-org/duo.git")
    assert str(path) in w.run("find", "eye gaze").stdout
    hit = w.json("find", "eye gaze")[0]
    assert hit["source"] == "index" and hit["path"] == str(path)


def test_same_name_two_owners(world):
    w = world(entry("example-org/tool", 1), entry("other/tool", 2))
    path = w.local("renamed", "https://github.com/other/tool.git")
    hits = {h["full_name"]: h["path"] for h in w.json("find", "tool")}
    assert hits == {"example-org/tool": None, "other/tool": str(path)}


def test_partial_hit_still_searches_github(world):
    w = world(entry("example-org/foo-bar", 1))
    w.search_finds("example-org/foo", "example-org/foo-bar")
    hits = [(h["full_name"], h["source"]) for h in w.json("find", "foo")]
    assert hits == [("example-org/foo-bar", "index"), ("example-org/foo", "remote")]
    out = w.run("find", "foo").stdout
    assert "(index)" in out and "(remote only)" in out


def test_exact_index_name_stops(world):
    w = world(entry("example-org/foo", 1), entry("example-org/foo-bar", 2))
    assert [h["name"] for h in w.json("find", "FOO")] == ["foo", "foo-bar"]
    assert w.gh.calls() == []


@pytest.mark.parametrize("failure", ["signed out", "server error"])
def test_index_hit_github_unavailable(world, failure):
    w = world(entry("example-org/duo", 1, summary="Corrects eye gaze."))
    w.gh.fail_all()
    if failure == "server error":
        w.gh.add("auth status")
    r = w.run("find", "eye gaze")
    assert r.returncode == 0 and "example-org/duo" in r.stdout
    assert "GitHub was not" in r.stderr


@pytest.mark.parametrize("state", ["absent", "mismatch", "unsupported", "refresh"])
@pytest.mark.parametrize("flags", [[], ["--no-remote"]])
def test_miss_with_unusable_index(world, state, flags):
    w = world(entry("example-org/alpha", 1))
    if state == "absent":
        w.configure(path=w.index["tmp"] / "missing")
    elif state == "mismatch":
        w.configure(path=w.root)
    elif state == "unsupported":
        (w.index["other"] / "index.json").write_text('{"schema_version": 2}')
        push_entry(w.index, entry("example-org/beta", 2))
    else:
        shutil.rmtree(w.index["bare"])
    r = w.run("find", "zzz-nope", "--json", *flags)
    assert r.returncode == 1 and r.stdout == ""
    assert json.loads(r.stderr)["error"]["code"] == "index_unavailable"


def test_miss_with_no_refresh(world):
    w = world(entry("example-org/alpha", 1))
    shutil.rmtree(w.index["bare"])
    assert w.run("find", "zzz-nope", "--no-refresh").returncode == 3


def test_refresh_flags_exclude_each_other(world):
    assert world().run("index", "--refresh", "--no-refresh").returncode == 2


def test_stale_index_still_answers(world):
    w = world(entry("example-org/duo", 1, summary="Corrects eye gaze."))
    shutil.rmtree(w.index["bare"])
    r = w.run("find", "eye gaze")
    assert r.returncode == 0 and "example-org/duo" in r.stdout
    assert "never refreshed" in r.stderr


def test_inactive_sorted_last(world):
    w = world(entry("example-org/a1", 1, archived=True),
              entry("example-org/a2", 2, kind="placeholder"),
              entry("example-org/a3", 3, kind="test"), entry("example-org/a4", 4))
    lines = w.run("index").stdout.splitlines()
    assert lines[0].startswith("example-org/a4 |")
    assert {l.split(" |")[0] for l in lines[1:]} == {
        "example-org/a1 [archived]", "example-org/a2 [placeholder]",
        "example-org/a3 [test]"}
    out = w.run("find", "a").stdout
    assert out.index("a4") < out.index("a1") and "[archived]" in out


def test_index_line_owner_and_json(world):
    w = world(entry("example-org/duo", 1, summary="Corrects eye gaze.",
                    curated_topics=["ios", "video"], topics=["swift", "ios"],
                    languages={"Swift": 90, "Metal": 10}),
              entry("other/tool", 2))
    assert w.run("index", "--owner", "Example-Org").stdout == (
        "example-org/duo | Corrects eye gaze. | ios, video, swift | "
        "Swift 90%, Metal 10% | https://github.com/example-org/duo\n")
    full = w.json("index")
    assert [e["github"]["id"] for e in full] == [1, 2] and "curated" in full[0]


def test_index_unavailable(world):
    w = world()
    w.configure(path=w.index["tmp"] / "missing")
    r = w.run("index", "--json")
    error = json.loads(r.stderr)["error"]
    assert r.returncode == 1 and error["code"] == "index_unavailable"
    assert INDEX_URL in error["message"] and "missing" in error["message"]


def test_unindexed_lists_gap(world):
    w = world(entry("example-org/a", 1), entry("example-org/old-name", 2))
    w.gh.add("orgs/example-org/repos", [
        api_repo("example-org/a", 1), api_repo("example-org/new-name", 2),
        api_repo("example-org/c", 3, description="Turns email\ninto PDFs")])
    assert w.run("index", "--unindexed").stdout == (
        "example-org/c | Turns email into PDFs | https://github.com/example-org/c\n")
    assert [r["full_name"] for r in w.json("index", "--unindexed")] == ["example-org/c"]
    w.gh.add("orgs/example-org/repos", code=1, err="gh: Server Error (HTTP 500)")
    r = w.run("index", "--unindexed", "--json")
    assert r.returncode == 1
    assert json.loads(r.stderr)["error"]["code"] == "remote_lookup_failed"


def test_list_owner_repos_pages_and_personal_accounts(rf, world, capsys):
    gh = world().gh
    page = [api_repo(f"someone/r{i}", i) for i in range(100)]
    gh.add("users/someone/repos?per_page=100&page=1", page)
    gh.add("users/someone/repos?per_page=100&page=2", [api_repo("someone/last", 100)])
    assert len(rf.list_owner_repos("someone")) == 101
    assert "private repos" in capsys.readouterr().err


def test_org_failure_does_not_fall_back_to_public_list(rf, world):
    """users/<org>/repos answers for an org too, but with public repos only."""
    gh = world().gh
    gh.add("orgs/example-org/repos", code=1, err="gh: Server Error (HTTP 502)")
    gh.add("users/example-org/repos", [api_repo("example-org/public", 1)])
    assert rf.list_owner_repos("example-org") is None


def test_miss_points_to_the_full_listing(world):
    """Word matching misses synonyms; the agent has to judge the list itself."""
    r = world(entry("example-org/alpha", 1)).run("find", "zzz-nope")
    assert r.returncode == 3 and "repo-finder index" in r.stderr


def test_skipped_entry_makes_a_miss_incomplete(world):
    w = world(entry("example-org/duo", 1), entry("example-org/alpha", 2))
    bad = w.index["clone"] / "repos" / "example-org" / "duo.json"
    bad.write_text("{")
    r = w.run("find", "duo", "--json", "--no-remote")
    error = json.loads(r.stderr)["error"]
    assert r.returncode == 1 and error["code"] == "index_unavailable"
    assert "duo.json" in error["message"]
    r = w.run("find", "alpha")
    assert r.returncode == 0 and "duo.json" in r.stderr


def test_unindexed_without_owners_is_not_an_empty_answer(world):
    w = world(owners=[])
    r = w.run("index", "--unindexed", "--json")
    error = json.loads(r.stderr)["error"]
    assert r.returncode == 1 and "auto_add_owners" in error["message"]


def test_local_hit_also_names_same_repo_of_other_owner(world):
    w = world(entry("example-org/tool", 1), entry("other/tool", 2),
              entry("example-org/tool-kit", 3))
    w.local("tool", "https://github.com/other/tool.git")
    w.networkless()
    hits = [(h["source"], h.get("full_name")) for h in w.json("find", "tool")]
    assert hits == [("local", None), ("index", "example-org/tool")]


def test_config_error_in_json(world):
    w = world()
    w.config.write_text(w.base + '[index]\npath = "x"\n')
    for command in (["index"], ["find", "x"]):
        r = w.run(*command, "--json")
        assert r.returncode == 1
        assert json.loads(r.stderr)["error"]["code"] == "config_error"


def test_remote_hit_with_unusable_index_says_unknown(world):
    w = world()
    w.configure(path=w.index["tmp"] / "missing")
    w.search_finds("example-org/foo")
    hit = w.json("find", "foo")[0]
    assert hit["indexed"] is None and hit["auto_add"] is False


@pytest.mark.parametrize("origin", [None, "git@work-alias:example-org/alpha.git"])
def test_unknown_origin_is_not_called_unindexed(world, origin):
    w = world(entry("example-org/alpha", 1))
    w.local("mine", origin)
    assert "index" not in w.run("find", "mine").stdout.replace(str(w.root), "")
    assert w.json("find", "mine")[0]["indexed"] is None


def test_explicit_refresh_applies_to_local_hits(world):
    w = world(entry("example-org/alpha", 1, summary="Old."))
    w.local("alpha", "https://github.com/example-org/alpha.git")
    push_entry(w.index, entry("example-org/alpha", 1, summary="New."))
    assert "New." in w.run("find", "alpha", "--refresh").stdout


def test_gh_timeout_keeps_index_hits(rf, world, monkeypatch, capsys):
    w = world(entry("example-org/duo", 1, summary="Corrects eye gaze."))
    (w.gh.dir / "gh").write_text(
        '#!/bin/sh\ncase "$*" in *search/*|*/repos*) sleep 20;; esac\n')
    monkeypatch.setattr(rf, "GH_LIMIT", 1)
    monkeypatch.setattr(rf.sys, "argv", ["repo-finder", "--config", str(w.config),
                                         "find", "eye gaze"])
    assert rf.main() == 0
    out, err = capsys.readouterr()
    assert "example-org/duo" in out and "GitHub was not fully checked" in err


def test_index_hit_shows_url_and_languages(world):
    w = world(entry("example-org/duo", 1, summary="Corrects eye gaze.",
                    languages={"Swift": 90, "Metal": 10}))
    out = w.run("find", "eye gaze").stdout
    assert "https://github.com/example-org/duo  Swift 90%, Metal 10%" in out


def test_control_characters_are_not_printed(world):
    w = world(entry("example-org/duo", 1, summary="Clears \x1b[2J the screen."))
    assert "\x1b" not in w.run("index").stdout + w.run("find", "clears").stdout


def test_explicit_refresh_recovers_from_a_bad_manifest(world):
    w = world(entry("example-org/alpha", 1))
    other, manifest = w.index["other"], w.index["other"] / "index.json"
    good = manifest.read_text()
    manifest.write_text("{")
    push_entry(w.index, entry("example-org/beta", 2))
    assert w.run("index").returncode == 1
    manifest.write_text(good)
    git("commit", "-q", "-am", "repair", cwd=other)
    git("push", "-q", "origin", "main", cwd=other)
    r = w.run("index")
    assert r.returncode == 1 and "--refresh" in r.stderr
    assert w.run("index", "--refresh").returncode == 0
