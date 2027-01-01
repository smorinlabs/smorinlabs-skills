"""Tests for repo-index-update, which writes index entries and pushes them.

Every remote is a local bare repository and `gh` is a stub."""

import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import time

import pytest
from index_helpers import (FINDER, INDEX_URL, UPDATER, FakeGitHub, add_github_repo,
                           api_repo, build_index, entry, git, load_script, push_entry,
                           run_script)

ALPHA = "example-org/alpha"
DRAFT = ["--summary", "Sorts photos by date.", "--topics", "photos,cli",
         "--kind", "active"]


@pytest.fixture(scope="module")
def ru():
    return load_script(UPDATER)


class World:
    def __init__(self, tmp, monkeypatch, entries):
        self.index = build_index(tmp, monkeypatch, entries)
        self.tmp, self.clone, self.bare = tmp, self.index["clone"], self.index["bare"]
        self.gh = FakeGitHub(tmp, monkeypatch)
        self.gh.add("repos/example-org/repo-index",
                    api_repo("example-org/repo-index", 999, visibility="private"))
        self.config = tmp / "config.toml"
        self.config.write_text(
            f'[index]\npath = "{self.clone}"\nrepo = "{INDEX_URL}"\n'
            'auto_add_owners = ["example-org"]\n')
        self.start = self.head()

    def run(self, *args):
        return run_script(UPDATER, self.config, *args)

    def fails(self, code, error, *args):
        r = self.run(*args, "--json")
        assert r.returncode == code, r.stderr
        reported = json.loads(r.stderr.splitlines()[-1])["error"]  # after any warnings
        assert reported["code"] == error
        assert self.head() == self.start, "nothing may be pushed"
        return reported["message"]

    def head(self):
        return git("rev-parse", "main", cwd=self.bare)

    def commits(self):
        return int(git("rev-list", "--count", f"{self.start}..main", cwd=self.bare))

    def files(self):
        return git("ls-tree", "-r", "--name-only", "main", "repos", cwd=self.bare).split()

    def changed(self):
        return git("diff", "--name-only", self.start, "main", cwd=self.bare).split()

    def entry(self, full_name):
        return json.loads(git("show", f"main:repos/{full_name}.json", cwd=self.bare))

    def hook(self, repo, name, body):
        path = repo / "hooks" / name
        path.parent.mkdir(exist_ok=True)
        path.write_text("#!/bin/sh\n" + body)
        path.chmod(0o755)

    def move_main_on_push(self, times):
        """Another machine lands a commit between this one's fetch and push."""
        other, count = self.index["other"], self.tmp / "pushes"
        self.hook(self.clone / ".git", "pre-push", f"""
echo x >> {count}
[ $(wc -l < {count}) -le {times} ] || exit 0
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_PREFIX
cd {other} && git pull -q --ff-only origin main && date > moved-$$ &&
git add . && git commit -q -m other && git push -q origin main
exit 0
""")
        return lambda: len(count.read_text().split())

    def break_git_worktree(self, verb, message, times):
        """`git worktree <verb>` fails `times` times before git runs. Returns its call count."""
        calls, real = self.tmp / f"worktree-{verb}", shutil.which("git")
        stub = self.gh.dir / "git"
        stub.write_text(f"""#!/bin/sh
case " $* " in *" worktree {verb} "*)
  echo x >> {shlex.quote(str(calls))}
  if [ $(wc -l < {shlex.quote(str(calls))}) -le {times} ]; then
    echo {shlex.quote(message)} >&2; exit 128
  fi;;
esac
exec {shlex.quote(real)} "$@"
""")
        stub.chmod(0o755)
        return lambda: len(calls.read_text().split())

    def no_leftovers(self):
        return len(git("worktree", "list", cwd=self.clone).splitlines()) == 1


@pytest.fixture()
def world(tmp_path, monkeypatch):
    def make(*entries):
        return World(tmp_path, monkeypatch, entries)
    return make


def shared_block(script):
    text = script.read_text()
    return text[text.index("# --- shared index block: begin"):
                text.index("# --- shared index block: end")]


def test_shared_block_identical():
    assert shared_block(FINDER) == shared_block(UPDATER) != ""


def test_version_matches_finder():
    versions = {subprocess.run([sys.executable, str(s), "--version"], text=True,
                               capture_output=True).stdout.split()[-1]
                for s in (FINDER, UPDATER)}
    assert len(versions) == 1


# --- facts ---

def test_facts(world):
    w = world()
    add_github_repo(w.gh, ALPHA, 101, readme="é" * 5000, sha="abc",
                    languages={"Swift": 1012395, "Python": 220422, "Metal": 123753},
                    description="Photos")
    [fact] = json.loads(w.run("facts", ALPHA).stdout)
    assert fact["github"] == {**entry(ALPHA, 101)["github"], "description": "Photos",
                              "languages": {"Swift": 75, "Python": 16, "Metal": 9}}
    assert fact["readme_sha"] == "abc" and fact["readme_excerpt"] == "é" * 4000


def test_languages_percentages(ru):
    assert ru.language_shares({"Swift": 1012395, "Python": 220422, "Metal": 123753}) == {
        "Swift": 75, "Python": 16, "Metal": 9}
    assert ru.language_shares({}) == {}
    assert ru.language_shares({"C": 9999, "Make": 1}) == {"C": 100}


def test_unknown_repo_and_signed_out(world):
    w = world()
    w.fails(3, "not_found", "facts", "example-org/nope")
    w.fails(3, "not_found", "add", "example-org/nope", *DRAFT)
    w.gh.add("auth status", code=1)
    w.fails(4, "auth_required", "facts", ALPHA)


# --- add ---

def test_add_pushes_one_file(world):
    w = world()
    add_github_repo(w.gh, ALPHA, 101, sha="abc")
    r = w.run("add", ALPHA, *DRAFT)
    assert r.returncode == 0, r.stderr
    assert w.commits() == 1 and w.changed() == [f"repos/{ALPHA}.json"]
    assert w.entry(ALPHA)["curated"] == {
        "summary": "Sorts photos by date.", "topics": ["photos", "cli"],
        "kind": "active", "status": "draft", "readme_sha": "abc"}
    assert git("rev-parse", "HEAD", cwd=w.clone) == w.head()
    text = (w.clone / "repos" / f"{ALPHA}.json").read_text()
    assert text.startswith('{\n  "github"') and text.endswith("}\n")
    assert w.no_leftovers()


def test_add_existing_id_is_noop(world):
    w = world(entry(ALPHA, 101))
    add_github_repo(w.gh, ALPHA, 101)
    add_github_repo(w.gh, "Example-Org/Alpha", 101)
    for name in (ALPHA, "Example-Org/Alpha"):
        r = w.run("add", name, *DRAFT)
        assert r.returncode == 0 and "already indexed" in r.stdout
    assert w.commits() == 0


def test_add_batch_single_commit(world):
    w = world()
    items = []
    for i, name in enumerate("abc"):
        add_github_repo(w.gh, f"example-org/repo-{name}", 101 + i)
        items.append({"full_name": f"example-org/repo-{name}", "summary": f"Does {name}.",
                      "topics": ["x"], "kind": "test"})
    drafts = w.tmp / "drafts.json"
    drafts.write_text(json.dumps(items + items[:1]))
    r = w.run("add", "--from", str(drafts), "--json")
    assert r.returncode == 0, r.stderr
    assert len(json.loads(r.stdout)["added"]) == 3
    assert w.commits() == 1 and len(w.files()) == 3


def test_add_never_replaces_another_repos_entry(world):
    """A repo deleted and created again has the same name but a new id."""
    w = world(entry(ALPHA, 101, summary="Owner's text."))
    add_github_repo(w.gh, ALPHA, 202)
    w.fails(1, "entry_conflict", "add", ALPHA, *DRAFT)


def test_add_keeps_dirty_clone(world):
    w = world(entry("example-org/beta", 102))
    add_github_repo(w.gh, ALPHA, 101)
    beta = w.clone / "repos" / "example-org" / "beta.json"
    beta.write_text("unsaved edit\n")
    assert w.run("add", ALPHA, *DRAFT).returncode == 0
    assert beta.read_text() == "unsaved edit\n"
    assert f"repos/{ALPHA}.json" in w.files()


def test_two_simultaneous_adds(world):
    w = world()
    names = ["example-org/one", "example-org/two", "example-org/six"]
    for i, name in enumerate(names):
        add_github_repo(w.gh, name, 101 + i)
    running = [subprocess.Popen(
        [sys.executable, str(UPDATER), "--config", str(w.config), "add", n, *DRAFT],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for n in names]
    for p in running:
        _, err = p.communicate(timeout=60)
        assert p.returncode == 0, err
    assert w.files() == sorted(f"repos/{n}.json" for n in names)
    assert w.no_leftovers()


# What git says when another process is halfway through adding or removing a worktree.
WORKTREE_RACES = [
    "fatal: could not create directory of '.git/worktrees/index1': No such file or directory",
    "fatal: could not create directory of '.git/worktrees/index1': Invalid argument",
    "fatal: failed to read .git/worktrees/index1/commondir: No such file or directory",
]


@pytest.mark.parametrize("verb", ["add", "remove"])
@pytest.mark.parametrize("message", WORKTREE_RACES)
def test_worktree_race_is_retried(world, verb, message):
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    calls = w.break_git_worktree(verb, message, times=2)
    r = w.run("add", ALPHA, *DRAFT)
    assert r.returncode == 0, r.stderr
    assert calls() == 3 and w.files() == [f"repos/{ALPHA}.json"]
    assert w.no_leftovers() and "could not remove" not in r.stderr


def test_other_worktree_errors_are_not_retried(world):
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    calls = w.break_git_worktree(
        "add", "fatal: could not create directory of '.git/worktrees/index': Permission denied", 99)
    r = w.run("add", ALPHA, *DRAFT)
    assert r.returncode == 1 and "Permission denied" in r.stderr
    assert calls() == 1 and "could not remove" not in r.stderr


def test_failed_worktree_removal_is_tried_again(world):
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    calls = w.break_git_worktree("remove", "fatal: something else went wrong", times=1)
    r = w.run("add", ALPHA, *DRAFT)
    assert r.returncode == 0, r.stderr
    assert calls() == 2 and w.no_leftovers() and "could not remove" not in r.stderr


@pytest.mark.parametrize("failures", [1, 99])
def test_worktree_registered_by_a_failed_add_is_removed_or_reported(world, failures):
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    w.hook(w.clone / ".git", "post-checkout", "exit 1\n")  # git reports this after adding
    w.break_git_worktree("remove", "fatal: something else went wrong", times=failures)
    r = w.run("add", ALPHA, *DRAFT)
    assert r.returncode == 1 and "could not create a temporary worktree" in r.stderr
    assert w.no_leftovers() == (failures == 1)
    assert ("could not remove a temporary worktree" in r.stderr) == (failures == 99)


def test_worktree_that_cannot_be_removed_is_reported(world):
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    w.break_git_worktree("remove", "fatal: something else went wrong", times=99)
    r = w.run("add", ALPHA, *DRAFT)
    assert r.returncode == 0 and w.files() == [f"repos/{ALPHA}.json"]  # it was recorded
    assert "could not remove a temporary worktree" in r.stderr
    assert "something else went wrong" in r.stderr


def test_add_retries_when_main_moved(world):
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    pushes = w.move_main_on_push(times=1)
    r = w.run("add", ALPHA, *DRAFT)
    assert r.returncode == 0, r.stderr
    assert pushes() == 2 and f"repos/{ALPHA}.json" in w.files() and w.commits() == 2


def test_push_conflict_stops_at_three(world):
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    pushes = w.move_main_on_push(times=99)
    r = w.run("add", ALPHA, *DRAFT, "--json")
    assert r.returncode == 1
    assert json.loads(r.stderr)["error"]["code"] == "push_conflict"
    assert pushes() == 3 and w.files() == [] and w.no_leftovers()


def test_rule_rejection_stops_immediately(world):
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    log = w.tmp / "received"
    w.hook(w.bare, "pre-receive",
           f"echo x >> {log}\necho 'Changes must be made through a pull request' >&2\nexit 1\n")
    message = w.fails(1, "push_rejected", "add", ALPHA, *DRAFT)
    assert "through a pull request" in message
    assert log.read_text() == "x\n" and w.no_leftovers()


def test_push_that_landed_but_reported_failure(world):
    """A dropped connection after the server accepted the push."""
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    real = shutil.which("git")
    wrapper = w.gh.dir / "git"
    wrapper.write_text(f'#!/bin/sh\n{real} "$@"; code=$?\n'
                       'case " $* " in *" push "*) exit 1;; esac\nexit $code\n')
    wrapper.chmod(0o755)
    r = w.run("add", ALPHA, *DRAFT)
    wrapper.unlink()
    assert r.returncode == 0 and r.stdout == f"{ALPHA}: added\n", r.stderr
    assert w.commits() == 1


def test_readme_404_is_null(world):
    w = world()
    add_github_repo(w.gh, ALPHA, 101, readme=None)
    assert w.run("add", ALPHA, *DRAFT).returncode == 0
    assert w.entry(ALPHA)["curated"]["readme_sha"] is None


@pytest.mark.parametrize("call", ["readme", "languages"])
def test_readme_error_aborts(world, call):
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    w.gh.add(f"repos/{ALPHA}/{call}", code=1, err="gh: Server Error (HTTP 500)")
    w.fails(1, "remote_lookup_failed", "add", ALPHA, *DRAFT)


@pytest.mark.parametrize("command", ["add", "refresh", "edit"])
@pytest.mark.parametrize("index", ["public", "unreadable"])
def test_private_into_public_refused(world, command, index):
    w = world(*([] if command == "add" else [entry(ALPHA, 101)]))
    add_github_repo(w.gh, ALPHA, 101, visibility="private", private=True,
                    description="Secret plan")
    if index == "public":
        w.gh.add("repos/example-org/repo-index", api_repo("example-org/repo-index", 999))
    else:
        w.gh.add("repos/example-org/repo-index", code=1, err="gh: Server Error (HTTP 500)")
    args = {"add": DRAFT, "refresh": [], "edit": ["--summary", "Secret."]}[command]
    w.fails(1, "private_into_public", command, ALPHA, *args)


@pytest.mark.parametrize("field,value", [
    ("--summary", "x" * 201), ("--summary", "two\nlines"), ("--summary", "  "),
    ("--topics", "Eye Gaze"), ("--topics", ""),
    ("--topics", ",".join(f"t{i}" for i in range(9))), ("--kind", "misc")])
def test_validation(world, field, value):
    w = world(entry("example-org/beta", 102))
    add_github_repo(w.gh, ALPHA, 101)
    args = DRAFT.copy()
    args[args.index(field) + 1] = value
    assert w.run("add", ALPHA, *args).returncode == 2
    assert w.run("edit", "example-org/beta", field, value).returncode == 2
    item = {"full_name": ALPHA, "summary": "ok", "topics": ["ok"], "kind": "active",
            field[2:]: value.split(",") if field == "--topics" else value}
    drafts = w.tmp / "drafts.json"
    drafts.write_text(json.dumps([item]))
    assert w.run("add", "--from", str(drafts)).returncode == 2
    assert w.commits() == 0


@pytest.mark.parametrize("args", [
    ["add"], ["add", ALPHA], ["add", ALPHA, "--from", "x.json"], ["edit", ALPHA],
    ["add", "../../etc", *DRAFT], ["add", "--from", "/missing.json"], ["facts"]])
def test_usage_errors(world, args):
    assert world().run(*args).returncode == 2


# --- edit and review ---

def test_edit_draft(world):
    w = world(entry(ALPHA, 101))
    add_github_repo(w.gh, ALPHA, 101, sha="new")
    assert w.run("edit", "Example-Org/Alpha", "--summary", "Better.").returncode == 0
    curated = w.entry(ALPHA)["curated"]
    assert curated["summary"] == "Better." and curated["readme_sha"] == "new"
    assert curated["topics"] == ["example"] and curated["status"] == "draft"


def test_edit_without_summary_keeps_readme_sha(world):
    """The SHA names the README behind the summary, which did not change."""
    w = world(entry(ALPHA, 101, readme_sha="old"))
    add_github_repo(w.gh, ALPHA, 101, sha="new")
    assert w.run("edit", ALPHA, "--kind", "test").returncode == 0
    assert w.entry(ALPHA)["curated"]["readme_sha"] == "old"


def test_edit_reviewed_locked(world):
    w = world(entry(ALPHA, 101, status="reviewed"))
    add_github_repo(w.gh, ALPHA, 101)
    w.fails(5, "entry_reviewed", "edit", ALPHA, "--summary", "Mine.")
    assert w.run("edit", ALPHA, "--summary", "Asked for.",
                 "--override-reviewed").returncode == 0
    curated = w.entry(ALPHA)["curated"]
    assert curated["summary"] == "Asked for." and curated["status"] == "reviewed"


def test_lock_is_checked_against_the_latest_index(world):
    """The entry was reviewed on another machine after this clone's last fetch."""
    w = world(entry(ALPHA, 101))
    add_github_repo(w.gh, ALPHA, 101)
    push_entry(w.index, entry(ALPHA, 101, status="reviewed"))
    w.start = w.head()
    w.fails(5, "entry_reviewed", "edit", ALPHA, "--summary", "Mine.")


def test_review(world):
    w = world(entry(ALPHA, 101), entry("example-org/beta", 102))
    assert w.run("review", ALPHA, "example-org/beta").returncode == 0
    assert w.commits() == 1
    assert w.entry(ALPHA)["curated"]["status"] == "reviewed"
    w.start = w.head()
    w.fails(3, "not_found", "review", ALPHA, "example-org/nope")


# --- refresh and check ---

def test_refresh_preserves_curated(world):
    before = entry(ALPHA, 101, summary="Größe → “ok”", status="reviewed")
    w = world(before, entry("example-org/beta", 102))
    add_github_repo(w.gh, ALPHA, 101, description="New", archived=True)
    add_github_repo(w.gh, "example-org/beta", 102)
    assert w.run("refresh").returncode == 0
    after = w.entry(ALPHA)
    assert json.dumps(after["curated"]) == json.dumps(before["curated"])
    assert after["github"]["description"] == "New" and after["github"]["archived"]
    assert w.changed() == [f"repos/{ALPHA}.json"]


def test_refresh_without_changes_makes_no_commit(world):
    w = world(entry(ALPHA, 101))
    add_github_repo(w.gh, ALPHA, 101)
    r = w.run("refresh", ALPHA)
    assert r.returncode == 0 and w.commits() == 0


def test_refresh_rename_moves_file(world):
    w = world(entry(ALPHA, 101, summary="Kept."), entry("example-org/beta", 102))
    # beta takes alpha's old name, so the two moves depend on each other
    add_github_repo(w.gh, "new-owner/gamma", 101)
    add_github_repo(w.gh, ALPHA, 102)
    assert w.run("refresh").returncode == 0
    assert w.files() == [f"repos/{ALPHA}.json", "repos/new-owner/gamma.json"]
    assert w.entry("new-owner/gamma")["curated"]["summary"] == "Kept."
    assert w.entry(ALPHA)["github"]["id"] == 102


def test_refresh_rename_of_letter_case_only(world):
    w = world(entry("example-org/Alpha", 101))
    add_github_repo(w.gh, ALPHA, 101)
    assert w.run("refresh").returncode == 0
    assert w.files() == [f"repos/{ALPHA}.json"]


def test_refresh_keeps_inaccessible_entry(world):
    w = world(entry(ALPHA, 101), entry("example-org/beta", 102))
    add_github_repo(w.gh, "example-org/beta", 102, description="New")
    r = w.run("refresh")
    assert r.returncode == 0 and ALPHA in r.stderr
    assert len(w.files()) == 2


def test_check_reports_without_writing(world):
    w = world(entry("example-org/same", 101, readme_sha="sha-1"),
              entry("example-org/old-name", 102, readme_sha="sha-1"),
              entry("example-org/stale", 103, readme_sha="before", status="reviewed"),
              entry("example-org/gone", 104))
    for name, i in (("same", 101), ("new-name", 102), ("stale", 103)):
        add_github_repo(w.gh, f"example-org/{name}", i)
    w.gh.add("orgs/example-org/repos", [
        api_repo("example-org/same", 101), api_repo("example-org/fresh", 105)])
    r = w.run("check")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == {
        "unindexed": [{"full_name": "example-org/fresh", "description": None,
                       "url": "https://github.com/example-org/fresh"}],
        "renamed": [{"from": "example-org/old-name", "to": "example-org/new-name"}],
        "outdated": [{"full_name": "example-org/stale", "status": "reviewed"}],
        "inaccessible": ["example-org/gone"]}
    assert w.commits() == 0 and w.no_leftovers()


def test_check_failure_is_not_reported_as_inaccessible(world):
    w = world(entry(ALPHA, 101))
    w.gh.add("orgs/example-org/repos", [])
    w.gh.add("repositories/101", code=1, err="gh: Server Error (HTTP 502)")
    assert "repositories/101" in w.fails(1, "remote_lookup_failed", "check")


# --- index state ---

@pytest.mark.parametrize("state", ["none", "absent", "mismatch", "pushurl", "offline"])
def test_unusable_index(world, state):
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    if state == "none":
        w.config.write_text("")
    elif state == "absent":
        shutil.rmtree(w.clone)
    elif state == "mismatch":
        git("remote", "set-url", "origin", "https://github.com/other/x.git", cwd=w.clone)
    elif state == "pushurl":
        git("config", "remote.origin.pushurl", "https://github.com/other/x.git", cwd=w.clone)
    else:
        os.rename(w.bare, w.tmp / "moved.git")
        r = w.run("add", ALPHA, *DRAFT, "--json")
        assert json.loads(r.stderr)["error"]["code"] == "index_unavailable"
        return
    w.fails(1, "index_unavailable", "add", ALPHA, *DRAFT)


# --- files that are not where their entry says ---

def push_files(w, change):
    """Another machine commits whatever `change` does to its clone."""
    other = w.index["other"]
    change(other)
    git("add", "-A", cwd=other)
    git("commit", "-q", "-m", "by hand", cwd=other)
    git("push", "-q", "origin", "main", cwd=other)
    w.start = w.head()


def test_mislabelled_file_never_replaces_another_entry(world):
    """alpha.json is a hand-made copy of beta that kept beta's name."""
    beta = entry("example-org/beta", 102, status="reviewed", summary="Approved.")
    w = world(beta)
    push_files(w, lambda other: (other / "repos/example-org/alpha.json").write_text(
        json.dumps(entry("example-org/beta", 101))))
    add_github_repo(w.gh, "example-org/gamma", 101)
    add_github_repo(w.gh, "example-org/beta", 102)
    r = w.run("refresh")
    assert r.returncode == 0 and "alpha.json" in r.stderr
    assert w.entry("example-org/beta") == beta and w.commits() == 0


def test_symlinked_folder_is_not_followed(world):
    w = world()
    outside = w.tmp / "outside"
    outside.mkdir()
    settings = outside / "settings.json"
    settings.write_text(json.dumps(entry("evil/settings", 7)))
    push_files(w, lambda other: ((other / "repos").mkdir(exist_ok=True),
                                 (other / "repos/evil").symlink_to(outside)))
    add_github_repo(w.gh, "evil/new-file", 8)
    add_github_repo(w.gh, "evil/renamed", 7)
    w.fails(1, "entry_conflict", "add", "evil/new-file", *DRAFT)
    w.run("refresh")
    assert [f.name for f in outside.iterdir()] == ["settings.json"]
    assert w.commits() == 0


def test_folder_in_other_letter_case(world):
    w = world()
    path = "repos/Example-Org/alpha.json"

    def add_folder(other):
        (other / path).parent.mkdir(parents=True)
        (other / path).write_text(json.dumps(entry(ALPHA, 101)))
    push_files(w, add_folder)
    add_github_repo(w.gh, ALPHA, 101)
    assert w.run("edit", ALPHA, "--summary", "Better.").returncode == 0
    assert "reviewed" in w.run("review", ALPHA).stdout
    curated = json.loads(git("show", f"main:{path}", cwd=w.bare))["curated"]
    assert curated["summary"] == "Better." and curated["status"] == "reviewed"
    assert w.files() == [path]


def test_refresh_after_owner_changes_letter_case(world):
    w = world(entry("Example-Org/one", 101), entry("Example-Org/two", 102))
    add_github_repo(w.gh, "example-org/one", 101)
    add_github_repo(w.gh, "example-org/two", 102)
    assert w.run("refresh").returncode == 0
    assert w.files() == ["repos/example-org/one.json", "repos/example-org/two.json"]


# --- pushing ---

def test_push_is_never_forced(world):
    """main moves before the push starts, so only a forced push could succeed."""
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    other, done = w.index["other"], w.tmp / "done"
    w.hook(w.clone / ".git", "post-checkout", f"""
[ -e {done} ] && exit 0
touch {done}
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_PREFIX
cd {other} && date > moved && git add moved && git commit -q -m other &&
git push -q origin main
""")
    r = w.run("add", ALPHA, *DRAFT)
    assert r.returncode == 0, r.stderr
    theirs = git("rev-parse", "HEAD", cwd=other)
    git("merge-base", "--is-ancestor", theirs, "main", cwd=w.bare)
    assert w.commits() == 2


def test_only_the_entry_is_committed(world):
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    w.hook(w.clone / ".git", "post-checkout", "echo x > stray\n")
    assert w.run("add", ALPHA, *DRAFT).returncode == 0
    assert w.changed() == [f"repos/{ALPHA}.json"]


@pytest.mark.parametrize("sig", [signal.SIGTERM, signal.SIGHUP, signal.SIGINT])
def test_signal_cleans_up(world, sig, monkeypatch):
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    temp, started = w.tmp / "temp", w.tmp / "started"
    temp.mkdir()
    monkeypatch.setenv("TMPDIR", str(temp))
    w.hook(w.clone / ".git", "pre-push", f"touch {started}\nsleep 20\n")
    p = subprocess.Popen([sys.executable, str(UPDATER), "--config", str(w.config),
                          "add", ALPHA, *DRAFT], stderr=subprocess.PIPE, text=True,
                         # a background shell job would inherit an ignored Ctrl-C
                         preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
    deadline = time.monotonic() + 15
    while not started.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    p.send_signal(sig)
    p.communicate(timeout=15)
    assert started.exists() and p.returncode == 128 + sig
    assert w.no_leftovers() and list(temp.iterdir()) == [] and w.commits() == 0


def test_renamed_default_branch(world):
    """The clone still believes that the default branch is main."""
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    git("branch", "-m", "main", "trunk", cwd=w.bare)
    r = w.run("add", ALPHA, *DRAFT)
    assert r.returncode == 0, r.stderr
    assert git("branch", "--format=%(refname:short)", cwd=w.bare) == "trunk"
    git("cat-file", "-e", f"trunk:repos/{ALPHA}.json", cwd=w.bare)
    assert "local index was not updated" in r.stderr


def test_changed_default_branch_is_reported(world):
    """The old branch still exists, so merging it would succeed and hide the change."""
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    git("branch", "trunk", "main", cwd=w.bare)
    git("symbolic-ref", "HEAD", "refs/heads/trunk", cwd=w.bare)
    r = w.run("add", ALPHA, *DRAFT)
    assert r.returncode == 0, r.stderr
    assert "local index was not updated" in r.stderr and "trunk" in r.stderr


def test_every_push_url_is_checked(world):
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    for url in ("https://github.com/other/x.git", INDEX_URL):
        git("config", "--add", "remote.origin.pushurl", url, cwd=w.clone)
    w.fails(1, "index_unavailable", "add", ALPHA, *DRAFT)


def test_every_origin_url_is_checked(world):
    """Without a pushurl, git pushes to every url, and the last one is the index."""
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    git("config", "remote.origin.url", "https://github.com/other/x.git", cwd=w.clone)
    git("config", "--add", "remote.origin.url", INDEX_URL, cwd=w.clone)
    assert "other/x" in w.fails(1, "index_unavailable", "add", ALPHA, *DRAFT)


def test_config_error_in_json(world):
    w = world()
    w.config.write_text("[")
    w.fails(1, "config_error", "check")


@pytest.mark.parametrize("hook,code", [
    ("pre-commit", "git_failed"), ("pre-push", "push_failed")])
def test_local_hook_failure_is_not_a_rule_rejection(world, hook, code):
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    w.hook(w.clone / ".git", hook, "echo 'hook says no' >&2\nexit 1\n")
    assert "hook says no" in w.fails(1, code, "add", ALPHA, *DRAFT)
    assert w.no_leftovers()


def test_git_variables_of_another_repo_are_ignored(world, monkeypatch):
    w = world()
    add_github_repo(w.gh, ALPHA, 101)
    monkeypatch.setenv("GIT_DIR", str(w.index["other"] / ".git"))
    monkeypatch.setenv("GIT_INDEX_FILE", str(w.tmp / "another-index"))
    monkeypatch.setenv("GIT_COMMON_DIR", str(w.index["other"] / ".git"))
    monkeypatch.setenv("GIT_OBJECT_DIRECTORY", str(w.index["other"] / ".git/objects"))
    r = w.run("add", ALPHA, *DRAFT)
    monkeypatch.undo()
    assert r.returncode == 0, r.stderr
    assert not (w.tmp / "another-index").exists()
    git("fsck", "--connectivity-only", cwd=w.clone)


def test_review_shows_the_text_it_locks(world):
    w = world(entry(ALPHA, 101, summary="Latest text."))
    shown = w.run("review", ALPHA).stdout
    curated = entry(ALPHA, 101)["curated"]
    assert "Latest text." in shown and curated["kind"] in shown
    assert all(topic in shown for topic in curated["topics"])
    locked = json.loads(w.run("review", ALPHA, "--json").stdout)["reviewed"][ALPHA]
    assert locked == {"summary": "Latest text.", "topics": curated["topics"],
                      "kind": curated["kind"]}
