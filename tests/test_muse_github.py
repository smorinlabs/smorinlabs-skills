"""Offline behavior checks for Muse installer and credential-free CI preparation."""
from __future__ import annotations

import copy
import fnmatch
import importlib.util
import json
import os
from pathlib import Path
import subprocess

import pytest
import yaml

SKILL = Path(__file__).resolve().parents[1] / "plugins/muse-github/skills/muse-github-setup"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


installer = load("muse_installer", SKILL / "scripts/install.py")
ci = load("muse_ci", SKILL / "templates/.github/scripts/muse_ci.py")


def git(root, *args):
    env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
    return subprocess.check_output(
        ["git", "-C", str(root), "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", *args],
        env=env, stderr=subprocess.DEVNULL, text=True,
    ).strip()


@pytest.fixture
def repo_pair(tmp_path):
    remote = tmp_path / "remote.git"
    author = tmp_path / "author"
    runner = tmp_path / "runner"
    remote.mkdir()
    author.mkdir()
    git(remote, "init", "--bare", "--initial-branch=main")
    git(author, "init", "--initial-branch=main")
    installer.apply(author, installer.plan(author, "fixture-org", with_fixes=True))
    (author / "app.py").write_text("answer = 1\n")
    git(author, "add", ".")
    git(author, "commit", "-m", "base")
    base = git(author, "rev-parse", "HEAD")
    git(author, "remote", "add", "origin", str(remote))
    git(author, "push", "-u", "origin", "main")
    git(author, "checkout", "-b", "feature/review")
    (author / "app.py").write_text("answer = 2\n")
    git(author, "commit", "-am", "first PR commit")
    head = git(author, "rev-parse", "HEAD")
    git(author, "push", "-u", "origin", "feature/review")
    git(tmp_path, "clone", str(remote), str(runner))
    return author, runner, base, head


def event(base="a" * 40, head="b" * 40):
    return {
        "action": "opened",
        "repository": {"full_name": "fixture-org/project", "default_branch": "main",
                       "owner": {"login": "fixture-org", "type": "Organization"}},
        "pull_request": {"number": 7, "state": "open", "draft": False,
                         "user": {"login": "author", "type": "User"},
                         "base": {"sha": base, "ref": "main"},
                         "head": {"sha": head, "ref": "feature/review",
                                  "repo": {"full_name": "fixture-org/project"}}},
    }


class API:
    def __init__(self, payload, excluded=(), bots=(), readonly=()):
        self.payload = payload
        self.excluded = excluded
        self.bots = bots
        self.readonly = readonly
        self.calls = []
        self.comments = []

    def pages(self, path):
        assert path.endswith("/issues/7/comments")
        return self.comments

    def request(self, method, path, data=None):
        self.calls.append((method, path, data))

    def get(self, path):
        self.calls.append(path)
        login = path.split("/")[-1]
        if path.endswith("/pulls/7"):
            return self.payload["pull_request"]
        if path.startswith("users/"):
            return {"type": "Bot" if login in self.bots else "User"}
        if "/members/" in path:
            if login in self.excluded:
                raise ci.Refusal("Membership cannot be verified")
            return None
        if path.endswith("/permission"):
            return {"permission": "read" if path.split("/")[-2] in self.readonly else "write"}
        raise AssertionError(f"Unexpected request {path}")


def test_install_preserves_project_and_is_idempotent(tmp_path):
    (tmp_path / "AGENTS.md").write_text("# Project\nUse the repository's documented checks.\n")
    (tmp_path / "opencode.json").write_text(json.dumps({"model": "other/default", "provider": {"other": {}}}))
    (tmp_path / ".opencode").mkdir()
    (tmp_path / ".opencode/notes.md").write_text("Keep this.\n")
    changes = installer.plan(tmp_path, "fixture-org", with_fixes=True)
    assert not (tmp_path / ".github").exists()  # Planning is read-only.
    installer.apply(tmp_path, changes)
    assert (tmp_path / "AGENTS.md").read_text().startswith("# Project\nUse")
    assert (tmp_path / ".opencode/notes.md").read_text() == "Keep this.\n"
    config = json.loads((tmp_path / "opencode.json").read_text())
    assert config["model"] == "other/default" and "other" in config["provider"]
    assert config == {"model": "other/default", "provider": {"other": {}}}
    assert installer.plan(tmp_path, "fixture-org", with_fixes=True) == {}


def test_review_only_install_can_add_fixes_later(tmp_path):
    installer.apply(tmp_path, installer.plan(tmp_path, "fixture-org"))
    assert not (tmp_path / ".github/workflows/muse-fix-pr.yml").exists()
    assert set(installer.plan(tmp_path, "fixture-org", with_fixes=True)) == {
        ".github/workflows/muse-fix-pr.yml", ".github/muse-ci/fix-settings.json",
    }


@pytest.mark.parametrize("filename,body", [
    (".github/muse-ci/review-settings.json", '{"permissions":{"allow":["Bash"]}}'),
    (".github/workflows/muse-followup.yml", "name: Existing\n"),
    (".github/workflows/opencode-pr-review.yml", "name: Existing\n"),
    ("AGENTS.md", installer.MARKER + "\nCustom policy\n"),
])
def test_conflicts_are_not_overwritten(tmp_path, filename, body):
    target = tmp_path / filename
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(body)
    with pytest.raises(installer.Conflict):
        installer.plan(tmp_path, "fixture-org")
    assert target.read_text() == body
    assert not (tmp_path / ".github/muse-ci/policy.json").exists()


def test_install_rejects_symlink_parent(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    other = tmp_path / "outside"
    other.mkdir()
    (root / ".github").symlink_to(other, target_is_directory=True)
    with pytest.raises(installer.Conflict, match="symlink"):
        installer.plan(root, "fixture-org")
    assert list(other.iterdir()) == []


OWNERS_BLOCK = (
    "# Muse CI security-sensitive configuration (muse-github-setup).\n"
    "# CODEOWNERS is not enforcement on its own; branch rules must require review.\n"
    "/.github/workflows/muse-*.yml @fixture-org/maintainers\n"
    "/.github/scripts/muse_ci.py @fixture-org/maintainers\n"
    "/.github/muse-ci/ @fixture-org/maintainers\n"
    "/AGENTS.md @fixture-org/maintainers\n"
)


def owners_block(location=".github/CODEOWNERS"):
    return OWNERS_BLOCK + f"/{location} @fixture-org/maintainers\n"


def test_codeowners_is_created_only_with_an_explicit_owner(tmp_path):
    assert ".github/CODEOWNERS" not in installer.plan(tmp_path, "fixture-org")
    changes = installer.plan(tmp_path, "fixture-org", codeowner="@fixture-org/maintainers")
    assert changes[".github/CODEOWNERS"] == owners_block()
    installer.apply(tmp_path, changes)
    assert installer.plan(tmp_path, "fixture-org", codeowner="@fixture-org/maintainers") == {}


@pytest.mark.parametrize("location", [".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS"])
def test_codeowners_appends_to_the_existing_file_without_shadowing_it(tmp_path, location):
    existing = "* @fixture-org/everyone\n/docs/ @fixture-user\n"
    target = tmp_path / location
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(existing)
    changes = installer.plan(tmp_path, "fixture-org", codeowner="@fixture-org/maintainers")
    assert set(changes) & {".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS"} == {location}
    assert changes[location] == existing + "\n" + owners_block(location)
    installer.apply(tmp_path, changes)
    assert installer.plan(tmp_path, "fixture-org", codeowner="@fixture-org/maintainers") == {}


def test_codeowners_hand_written_block_is_recognized(tmp_path):
    (tmp_path / ".github").mkdir()
    (tmp_path / ".github/CODEOWNERS").write_text("* @fixture-user\n\n" + owners_block())
    assert ".github/CODEOWNERS" not in installer.plan(tmp_path, "fixture-org", codeowner="@fixture-org/maintainers")


@pytest.mark.parametrize("body", [
    owners_block().replace("@fixture-org/maintainers", "@fixture-user"),
    owners_block().replace("/AGENTS.md @fixture-org/maintainers\n", ""),
    owners_block() + "\n" + owners_block().replace("@fixture-org/maintainers", "@fixture-user"),
    OWNERS_BLOCK,  # The earlier 7-line block, with no line owning CODEOWNERS itself.
])
def test_codeowners_conflicting_block_is_not_overwritten(tmp_path, body):
    (tmp_path / ".github").mkdir()
    (tmp_path / ".github/CODEOWNERS").write_text(body)
    with pytest.raises(installer.Conflict, match="CODEOWNERS"):
        installer.plan(tmp_path, "fixture-org", codeowner="@fixture-org/maintainers")
    assert (tmp_path / ".github/CODEOWNERS").read_text() == body


def test_codeowners_refuses_more_than_one_file(tmp_path):
    (tmp_path / "CODEOWNERS").write_text("* @fixture-user\n")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/CODEOWNERS").write_text("* @fixture-user\n")
    with pytest.raises(installer.Conflict, match="CODEOWNERS"):
        installer.plan(tmp_path, "fixture-org", codeowner="@fixture-org/maintainers")


@pytest.mark.parametrize("owner", ["", "fixture-user", "@", "@a b", "@fixture-user\n/x @evil",
                                   "@org/team/extra", "@-bad"])
def test_codeowners_rejects_malformed_owner(tmp_path, owner):
    with pytest.raises(installer.Conflict, match="codeowner"):
        installer.plan(tmp_path, "fixture-org", codeowner=owner)


def run_installer(root, *flags):
    root.mkdir(exist_ok=True)
    git(root, "init", "--initial-branch=main")
    return subprocess.run(["python3", str(SKILL / "scripts/install.py"), str(root), "--organization", "fixture-org",
                           *flags], capture_output=True, text=True)


def test_cli_requires_an_explicit_codeowners_choice(tmp_path):
    result = run_installer(tmp_path)
    assert result.returncode != 0 and "--codeowner" in result.stderr and "--no-codeowner" in result.stderr
    both = run_installer(tmp_path, "--codeowner", "@fixture-org/maintainers", "--no-codeowner")
    assert both.returncode != 0 and "not allowed with" in both.stderr


def test_cli_codeowner_choice_controls_the_plan(tmp_path):
    with_owner = run_installer(tmp_path / "with", "--codeowner", "@fixture-org/maintainers")
    assert with_owner.returncode == 0 and "create .github/CODEOWNERS" in with_owner.stdout
    without = run_installer(tmp_path / "without", "--no-codeowner")
    assert without.returncode == 0 and "CODEOWNERS" not in without.stdout


def test_default_model_is_muse_ember():
    assert installer.DEFAULT_MODEL == "muse-ember-1.1"
    assert ci.MODEL == installer.DEFAULT_MODEL
    assert set(installer.MODELS) == {"muse-ember-1.1", "muse-spark-1.3", "muse-wonder-1.0"}
    assert "muse-spark-1.3-contributor" in installer.RETIRED_MODELS


@pytest.mark.parametrize("model", ["muse-ember-1.1", "muse-spark-1.3", "muse-wonder-1.0"])
def test_install_writes_one_model_everywhere(tmp_path, model):
    changes = installer.plan(tmp_path, "fixture-org", with_fixes=True, model=model)
    assert json.loads(changes[".github/muse-ci/policy.json"])["model"] == model
    assert f'MODEL = "{model}"' in changes[".github/scripts/muse_ci.py"]
    for name in ("pr-review", "followup", "fix-pr"):
        workflow = yaml.load(changes[f".github/workflows/muse-{name}.yml"], Loader=yaml.BaseLoader)
        job = next(iter(workflow["jobs"].values()))
        action = next(step for step in job["steps"] if step.get("uses", "").startswith("anthropics/"))
        for key in ("ANTHROPIC_MODEL", "ANTHROPIC_DEFAULT_OPUS_MODEL", "ANTHROPIC_DEFAULT_SONNET_MODEL",
                    "ANTHROPIC_DEFAULT_HAIKU_MODEL", "ANTHROPIC_SMALL_FAST_MODEL", "CLAUDE_CODE_SUBAGENT_MODEL"):
            assert action["env"][key] == model
    assert "opencode.json" not in changes
    assert not any("contributor" in body.lower() for name, body in changes.items() if name != "AGENTS.md")


@pytest.mark.parametrize("bad_model", ["muse-spark-1.3-contributor", "muse-spark-1.2-contributor"])
def test_install_rejects_unlisted_or_retired_model(tmp_path, bad_model):
    with pytest.raises(installer.Conflict, match="model"):
        installer.plan(tmp_path, "fixture-org", model=bad_model)
    assert not (tmp_path / ".opencode").exists()


def test_reinstall_with_explicit_model_switches_unmodified_and_refuses_modified(tmp_path):
    installer.apply(tmp_path, installer.plan(tmp_path, "fixture-org"))
    switch = installer.plan(tmp_path, "fixture-org", model="muse-wonder-1.0")
    assert json.loads(switch[".github/muse-ci/policy.json"])["model"] == "muse-wonder-1.0"
    assert 'MODEL = "muse-wonder-1.0"' in switch[".github/scripts/muse_ci.py"]
    installer.apply(tmp_path, switch)
    assert installer.plan(tmp_path, "fixture-org") == {}
    assert installer.plan(tmp_path, "fixture-org", model="muse-wonder-1.0") == {}
    # A local modification still refuses model switching without writes.
    helper = tmp_path / ".github/scripts/muse_ci.py"
    helper.write_text(helper.read_text() + "# local edit\n")
    with pytest.raises(installer.Conflict, match="differs"):
        installer.plan(tmp_path, "fixture-org", model="muse-spark-1.3")


def test_membership_and_write_are_independent_and_all_actors_checked():
    payload = event()
    api = API(payload)
    ci.authorize(payload, "review", "original", "rerunner", api, api, "fixture-org")
    assert {x.rsplit("/", 1)[-1] for x in api.calls if "/members/" in x} == {"author", "original", "rerunner"}
    for subject in ("author", "original", "rerunner"):
        excluded = API(payload, excluded={subject})
        with pytest.raises(ci.Refusal, match="Membership"):
            ci.authorize(payload, "review", "original", "rerunner", excluded, excluded, "fixture-org")
    api = API(payload, readonly={"original"})
    with pytest.raises(ci.Refusal, match="write access"):
        ci.authorize(payload, "review", "original", "rerunner", api, api, "fixture-org")


@pytest.mark.parametrize("case", ["fork", "draft", "bot", "closed", "wrong_base", "personal"])
def test_ineligible_reviews_fail_before_membership_calls(case):
    payload = event()
    pr = payload["pull_request"]
    if case == "fork":
        pr["head"]["repo"]["full_name"] = "someone/fork"
    elif case == "draft":
        pr["draft"] = True
    elif case == "bot":
        pr["user"]["type"] = "Bot"
    elif case == "closed":
        pr["state"] = "closed"
    elif case == "wrong_base":
        pr["base"]["ref"] = "other"
    else:
        payload["repository"]["owner"]["type"] = "User"
    api = API(payload)
    with pytest.raises(ci.Refusal):
        ci.authorize(payload, "review", "original", "rerunner", api, api, "fixture-org")
    assert not any("/members/" in x for x in api.calls)


def test_stale_head_and_unknown_membership_fail_closed():
    payload = event()
    changed = copy.deepcopy(payload)
    changed["pull_request"]["head"]["sha"] = "c" * 40
    with pytest.raises(ci.Refusal, match="changed after"):
        ci.authorize(payload, "review", "original", "rerunner", API(changed), API(payload), "fixture-org")
    api = API(payload, excluded={"rerunner"})
    with pytest.raises(ci.Refusal):
        ci.authorize(payload, "review", "original", "rerunner", api, api, "fixture-org")


def test_manual_fix_requires_default_ref_humans_and_members():
    payload = event()
    payload["ref"] = "feature/untrusted"
    api = API(payload)
    with pytest.raises(ci.Refusal, match="default branch"):
        ci.authorize(payload, "fix", "original", "rerunner", api, api, "fixture-org")
    payload["ref"] = "refs/heads/main"
    api = API(payload, bots={"rerunner"})
    with pytest.raises(ci.Refusal, match="Bots"):
        ci.authorize(payload, "fix", "original", "rerunner", api, api, "fixture-org")
    api = API(payload)
    ci.authorize(payload, "fix", "original", "rerunner", api, api, "fixture-org")
    assert not any("pulls/" in x for x in api.calls)


def test_upstream_fetch_cannot_advance_frozen_local_branch(repo_pair):
    author, runner, _, expected = repo_pair
    ci.freeze_branch(runner, "feature/review", expected)
    (author / "app.py").write_text("answer = 3\n")
    git(author, "commit", "-am", "newer commit")
    git(author, "push", "origin", "feature/review")
    newer = git(author, "rev-parse", "HEAD")
    # Fetching newer remote commits must not move the helper's frozen local branch.
    git(runner, "fetch", "origin", "--depth=20", "feature/review")
    git(runner, "checkout", "feature/review")
    assert git(runner, "rev-parse", "HEAD") == expected
    assert git(runner, "rev-parse", "origin/feature/review") == newer
    assert (runner / "app.py").read_text() == "answer = 2\n"


def test_prepare_generates_isolated_configuration_and_exact_diff(repo_pair, tmp_path, monkeypatch):
    _, runner, base, head = repo_pair
    payload = event(base, head)
    api = API(payload)
    monkeypatch.setattr(ci, "GitHub", lambda token: api)
    event_path = tmp_path / "event.json"
    event_path.write_text(json.dumps(payload))
    environ = {
        "GITHUB_WORKSPACE": str(runner), "GITHUB_EVENT_PATH": str(event_path),
        "GITHUB_EVENT_NAME": "pull_request", "GITHUB_REPOSITORY": "fixture-org/project",
        "GITHUB_ACTOR": "original", "MUSE_TRIGGERING_ACTOR": "rerunner", "GH_TOKEN": "fixture-value",
        "MUSE_TRUSTED_BASE_SHA": base,
        "RUNNER_TEMP": str(tmp_path), "GITHUB_ENV": str(tmp_path / "env"), "GITHUB_OUTPUT": str(tmp_path / "output"),
        "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
        "GITHUB_RUN_ID": "123",
    }
    ci.prepare("review", environ)
    runtimes = list(tmp_path.glob("muse-ci-*"))
    assert len(runtimes) == 1
    config = json.loads((runtimes[0] / "settings.json").read_text())
    assert config["permissions"]["blockReadsOutsideWorkingDirectories"] is True
    assert config["permissions"]["denyInsteadOfPrompting"] is True
    assert "Bash" in config["permissions"]["deny"] and "Edit" in config["permissions"]["deny"]
    assert "fixture-value" not in (runtimes[0] / "settings.json").read_text()
    output = (tmp_path / "output").read_text()
    assert head in output and "-answer = 1" in output and "+answer = 2" in output
    env_file = (tmp_path / "env").read_text()
    assert "CLAUDE_CONFIG_DIR" in env_file and "fixture-value" not in env_file
    assert git(runner, "status", "--porcelain") == ""
    state = runtimes[0] / "state.json"
    api.comments = [{"id": 12, "user": {"login": "github-actions[bot]", "type": "Bot"},
                     "html_url": "https://github.com/fixture-org/project/pull/7#issuecomment-12",
                     "body": "Review complete https://github.com/fixture-org/project/actions/runs/123"}]
    execution = tmp_path / "execution.json"
    execution.write_text(json.dumps([
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "update_1",
            "name": "mcp__github_comment__update_claude_comment", "input": {"body": "Review complete"}}]}},
        {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "update_1",
            "content": json.dumps({"id": 12, "html_url": api.comments[0]["html_url"]})}]}},
        {"type": "result", "subtype": "success", "is_error": False},
    ]))
    final_env = {**environ, "MUSE_CI_STATE": str(state), "MUSE_ACTION_OUTCOME": "success",
                 "MUSE_ACTION_CONCLUSION": "success", "MUSE_EXECUTION_FILE": str(execution)}
    ci.finish("review", final_env)
    assert head in (tmp_path / "summary").read_text()
    api.payload = copy.deepcopy(payload)
    api.payload["pull_request"]["head"]["sha"] = "c" * 40
    with pytest.raises(ci.Refusal, match="stale"):
        ci.finish("review", final_env)
    assert "c" * 40 in (tmp_path / "summary").read_text()


def test_fix_refuses_symlink(repo_pair):
    _, runner, _, _ = repo_pair
    (runner / "shortcut").symlink_to("app.py")
    git(runner, "add", "shortcut")
    with pytest.raises(ci.Refusal, match="symlinks"):
        ci.validate_tree(runner, "fix")


@pytest.mark.parametrize("path", [
    ".npmrc", "config/.PyPiRc", ".NETRC", "keys/credentials.json",
    ".aws/credentials", ".git-credentials", "keys/id_rsa", "keys/id_ED25519",
    "certs/signing.P12", "certs/signing.PFX", "certs/signing.JKS",
    "certs/signing.KEYSTORE", "config/prod.EnV", "keys/private.PEM",
])
def test_fix_refuses_tracked_credential_paths_before_model_access(tmp_path, monkeypatch, path):
    monkeypatch.setattr(ci, "git", lambda *_: "100644 " + "a" * 40 + " 0\t" + path)
    with pytest.raises(ci.Refusal, match="credential-like"):
        ci.validate_tree(tmp_path, "fix")
    assert ci.sensitive(path)  # The same paths must also stay out of review diffs.


@pytest.mark.parametrize("path", [
    "tests/fixtures/hooks/opencode/session.created.env.json",
    "fixtures/a.ENV.yaml", "docs/environment.md", "src/envelope.rs",
])
def test_env_named_data_fixtures_are_not_credentials(path):
    assert not ci.sensitive(path)


@pytest.mark.parametrize("path", [".env", ".env.local", "config/prod.EnV", "prod.EnV.local", "app.env"])
def test_dotenv_shapes_stay_sensitive(path):
    assert ci.sensitive(path)


def test_fix_accepts_ordinary_tracked_project_files(tmp_path, monkeypatch):
    monkeypatch.setattr(ci, "git", lambda *_: "100644 " + "a" * 40 + " 0\tsrc/app.py")
    ci.validate_tree(tmp_path, "fix")
    assert not ci.sensitive("src/app.py")


def test_fix_rules_cover_mixed_case_sensitive_paths_and_preserve_normal_edits(tmp_path):
    config = ci.configuration(SKILL / "templates", "fix", tmp_path / "runtime")
    # Static coverage of generated filename rules; live CLI permission behavior has a separate probe.
    for tool in ("Read", "Edit"):
        rules = [r[len(tool) + 1:-1] for r in config["permissions"]["deny"] if r.startswith(tool + "(")]
        for name in (".env", "config/.ENV", "prod.EnV.local", "keys/private.PEM", "test.kEy"):
            assert any(fnmatch.fnmatchcase(name, pattern) for pattern in rules), (tool, name)
        assert not any(fnmatch.fnmatchcase("src/app.py", pattern) for pattern in rules)
    assert "Edit(.github/**)" in config["permissions"]["deny"]


@pytest.mark.parametrize("kind", ["large", "encoded_large", "credential"])
def test_unsafe_review_input_never_publishes_model_prompt(repo_pair, tmp_path, monkeypatch, kind):
    author, runner, base, _ = repo_pair
    filename = "config/prod.EnV" if kind == "credential" else "app.py"
    target = author / filename
    target.parent.mkdir(exist_ok=True)
    target.write_text("private fixture" if kind == "credential" else ("x" * 61000 if kind == "large" else "\x01" * 50000))
    git(author, "add", ".")
    git(author, "commit", "-m", "negative control")
    git(author, "push", "origin", "feature/review")
    head = git(author, "rev-parse", "HEAD")
    payload = event(base, head)
    monkeypatch.setattr(ci, "GitHub", lambda token: API(payload))
    event_path = tmp_path / "event.json"
    event_path.write_text(json.dumps(payload))
    environ = {
        "GITHUB_WORKSPACE": str(runner), "GITHUB_EVENT_PATH": str(event_path),
        "GITHUB_EVENT_NAME": "pull_request", "GITHUB_REPOSITORY": "fixture-org/project",
        "GITHUB_ACTOR": "original", "MUSE_TRIGGERING_ACTOR": "rerunner", "GH_TOKEN": "fixture-value",
        "MUSE_TRUSTED_BASE_SHA": base,
        "RUNNER_TEMP": str(tmp_path), "GITHUB_ENV": str(tmp_path / "env"), "GITHUB_OUTPUT": str(tmp_path / "output"),
        "GITHUB_RUN_ID": "123",
    }
    message = {"large": "diff limit", "encoded_large": "Encoded prompt", "credential": "credential-like"}[kind]
    with pytest.raises(ci.Refusal, match=message):
        ci.prepare("review", environ)
    assert not (tmp_path / "env").exists()
    assert not (tmp_path / "output").exists()


def test_templates_have_separate_events_and_only_step_scoped_secrets():
    documents = {
        name: yaml.load((SKILL / f"templates/.github/workflows/muse-{name}.yml").read_text(), Loader=yaml.BaseLoader)
        for name in ("pr-review", "followup", "fix-pr")
    }
    assert set(documents["pr-review"]["on"]) == {"pull_request"}
    assert set(documents["fix-pr"]["on"]) == {"workflow_dispatch"}
    assert set(documents["followup"]["on"]) == {"issue_comment", "pull_request_review_comment"}
    for document in documents.values():
        assert document["permissions"] == {}
        assert "env" not in document
        job = next(iter(document["jobs"].values()))
        assert "env" not in job and "id-token" not in job["permissions"]
        action = next(step for step in job["steps"] if step.get("uses", "").startswith("anthropics/"))
        assert action["env"]["ANTHROPIC_MODEL"] == ci.MODEL
        assert action["env"]["ANTHROPIC_BASE_URL"] == "https://api.meta.ai"
        assert action["with"]["classify_inline_comments"] == "false"
        assert action["with"]["include_fix_links"] == "false"
        assert action["with"]["github_token"] == "${{ github.token }}"
        assert "--restricted" in action["with"]["claude_args"]
        assert "--disable-slash-commands" in action["with"]["claude_args"]
        assert "--bare" not in action["with"]["claude_args"]
        assert "--setting-sources user" in action["with"]["claude_args"]
        assert '--settings "${{ steps.prepare.outputs.settings }}"' in action["with"]["claude_args"]
        assert "--permission-mode default" in action["with"]["claude_args"]
        for tool in ("Read", "Glob", "Grep", "WebFetch", "WebSearch", "ToolSearch",
                     "ListMcpResourcesTool", "ReadMcpResourceTool", "LSP"):
            assert tool in action["with"]["claude_args"]
        assert "mcp__github_ci__download_job_log" not in action["with"]["claude_args"]
        assert '--add-dir "${{ steps.prepare.outputs.ci_logs }}"' in action["with"]["claude_args"]
        assert "MUSE_MEMBERS_TOKEN" not in action["env"]
        assert len(action["uses"].rsplit("@", 1)[1]) == 40


def test_membership_token_is_minted_from_a_members_read_app():
    for name in ("pr-review", "followup", "fix-pr"):
        text = (SKILL / f"templates/.github/workflows/muse-{name}.yml").read_text()
        assert "MUSE_CI_GITHUB_MEMBERS_TOKEN" not in text
        job = next(iter(yaml.load(text, Loader=yaml.BaseLoader)["jobs"].values()))
        steps = job["steps"]
        index = next(i for i, step in enumerate(steps) if step.get("id") == "members")
        mint = steps[index]
        action, sha = mint["uses"].rsplit("@", 1)
        assert action == "actions/create-github-app-token" and len(sha) == 40
        assert mint["with"] == {
            "client-id": "${{ secrets.MUSE_CI_MEMBERS_APP_CLIENT_ID }}",
            "private-key": "${{ secrets.MUSE_CI_MEMBERS_APP_PRIVATE_KEY }}",
            "owner": "${{ github.repository_owner }}",
            "permission-members": "read",
        }
        authorize = steps[index + 1]
        assert authorize["id"] == "prepare"
        assert authorize["env"]["MUSE_MEMBERS_TOKEN"] == "${{ steps.members.outputs.token }}"
        others = [step for step in steps if step is not mint]
        assert "MUSE_CI_MEMBERS_APP_" not in yaml.dump(others)


def test_cli_plan_names_the_rendered_model(tmp_path):
    default = run_installer(tmp_path / "default", "--codeowner", "@fixture-org/maintainers")
    assert default.returncode == 0 and "model: muse-ember-1.1" in default.stdout
    standard = run_installer(tmp_path / "standard", "--codeowner", "@fixture-org/maintainers",
                             "--model", "muse-spark-1.3")
    assert standard.returncode == 0 and "model: muse-spark-1.3\n" in standard.stdout
