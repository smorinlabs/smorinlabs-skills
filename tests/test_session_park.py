"""Exercise the shipped standalone skill against disposable local evidence."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest
import yaml

PACKAGE = Path(__file__).resolve().parents[1] / "plugins/session/skills/session-park"


@pytest.fixture
def skill(tmp_path):
    return shutil.copytree(PACKAGE, tmp_path / "standalone skill")


def run(skill, *args, status=0):
    result = subprocess.run(
        [sys.executable, skill / "scripts/park_check.py", *args],
        text=True, capture_output=True, timeout=40,
    )
    assert result.returncode == status, (result.stdout, result.stderr)
    if status == 2:
        assert not result.stdout
        return json.loads(result.stderr)
    assert not result.stderr
    return json.loads(result.stdout)


def test_standalone_references_and_modes(skill):
    text = (skill / "SKILL.md").read_text()
    meta = yaml.safe_load(text.split("---", 2)[1])
    assert meta["name"] == "session-park"
    assert len(meta["description"]) < 1000
    for flag in ("--audit", "--save", "--clean", "--close", "--verify"):
        assert flag in meta["argument-hint"] and flag in text.split("---", 2)[2]
    for doc in skill.rglob("*.md"):
        for link in re.findall(r"\]\(([^)]+)\)", doc.read_text()):
            if "://" in link:
                continue
            path, _, anchor = link.partition("#")
            target = (doc.parent / path).resolve() if path else doc
            assert target.is_relative_to(skill.resolve()) and target.is_file(), link
            if anchor:
                headings = re.findall(r"^#+ (.+)$", target.read_text(), re.M)
                assert anchor in [h.lower().replace(" ", "-") for h in headings]


def test_closure_keeps_the_reporting_tab_for_reconciliation(skill):
    text = (skill / "SKILL.md").read_text()
    closure = text.split("### 5.", 1)[1].split("### 6.", 1)[0]
    assert "Always keep the reporting tab open." in closure
    assert "record closure as pending in **Resume here**" in closure
    assert "verify its absence from another session" in closure


def test_branch_checks_live_destination_without_fetching(skill, tmp_path):
    # A local bare repository keeps all object transfers offline.
    repo = tmp_path / "project"
    remote = tmp_path / "storage.git"

    def git(cwd, *args):
        return subprocess.check_output(
            ["git", "-C", cwd, "-c", "user.email=test@example.invalid",
             "-c", "user.name=Test", "-c", "commit.gpgsign=false",
             "-c", "core.hooksPath=/dev/null", *args],
            text=True, stderr=subprocess.PIPE,
        ).strip()

    git(tmp_path, "init", "--bare", str(remote))
    git(tmp_path, "init", "-b", "main", str(repo))
    git(repo, "remote", "add", "backup", str(remote))
    git(repo, "commit", "--allow-empty", "-m", "baseline")
    start = git(repo, "rev-parse", "HEAD")
    git(repo, "switch", "-c", "wip/experiment")
    git(repo, "commit", "--allow-empty", "-m", "partial implementation")
    tip = git(repo, "rev-parse", "HEAD")
    args = ("branch", repo, "backup", "wip/experiment")
    assert not run(skill, *args, tip, status=1)["match"]
    git(repo, "push", "backup", "HEAD")
    assert run(skill, *args, tip)["match"]
    git(remote, "update-ref", "refs/heads/wip/experiment", start)
    assert run(skill, *args, tip, status=1)["actual"] == start
    assert git(repo, "rev-parse", "backup/wip/experiment") == tip
    assert git(repo, "rev-parse", "main") == start
    assert "error" in run(skill, *args, tip[:8], status=2)
    assert "error" in run(skill, "branch", repo, "unknown", "main", tip, status=2)
    assert "error" in run(skill, "branch", repo, "backup", "bad*", tip, status=2)
    git(repo, "remote", "set-url", "backup", str(tmp_path / "private-target"))
    failure = run(skill, *args, tip, status=2)
    assert "private-target" not in str(failure)


def test_partial_restore_then_retry_and_equal_size_corruption(skill, tmp_path):
    source = tmp_path / "source"
    folder = source / "model comparison"
    folder.mkdir(parents=True)
    for i in range(27):
        (folder / f"part-{i}").write_bytes(bytes([i]))
    manifest = tmp_path / "expected.json"
    expected = run(skill, "manifest", source)
    manifest.write_text(json.dumps(expected))
    restored = shutil.copytree(source, tmp_path / "restored")
    for i in range(6):
        (restored / folder.name / f"part-{i}").unlink()
    args = ("verify", manifest, restored)
    result = run(skill, *args, status=1)
    assert len(result["missing"]) == 6 and result["observed_files"] == 21
    shutil.copytree(source, restored, dirs_exist_ok=True)
    assert run(skill, *args)["match"]
    (restored / folder.name / "part-0").write_bytes(b"x")
    (restored / ".extra").touch()
    result = run(skill, *args, status=1)
    assert result["changed"] == ["model comparison/part-0"]
    assert result["extra"] == [".extra"]
    assert run(skill, "manifest", source) == expected


@pytest.mark.parametrize("payload", [
    "garbage", "null", "{}", '{"format":"session-park-v1","files":{}}',
    '{"format":"session-park-v1","files":{"a":{},"a":{}}}',
    '{"format":"session-park-v1","files":{"../outside":{"bytes":1,"sha256":"bad"}}}',
])
def test_invalid_manifest_never_verifies(skill, tmp_path, payload):
    path = tmp_path / "manifest"
    path.write_text(payload)
    assert "error" in run(skill, "verify", path, tmp_path, status=2)


def test_empty_or_linked_source_is_not_a_backup(skill, tmp_path):
    payload = tmp_path / "payload"
    payload.mkdir()
    assert "error" in run(skill, "manifest", payload, status=2)
    (payload / "notes").write_text("reason for the experiment")
    (payload / "link").symlink_to(skill)
    assert "error" in run(skill, "manifest", payload, status=2)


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
    assert gists.index("**Search before creating.**") < gists.index("gh gist create")
    assert "Stop if the live revision differs from the recorded one" in gists


def test_private_repository_is_optional_and_checked(skill):
    private = interim_section(skill, "Private parking repository")
    assert "--json nameWithOwner,visibility" in private
    assert "before every push" in private
    assert "**not preserved**" in private


def test_lookup_uses_the_record_then_an_exact_park_id(skill):
    finding = interim_section(skill, "Finding saved material").lower()
    assert finding.index("recovery record") < finding.index("gists?per_page=100")
    assert "--visibility private" not in finding
    assert "made public" in finding


def test_finished_work_prompts_for_approved_cleanup(skill):
    cleanup = interim_section(skill, "Cleanup when finished")
    assert "Delete this gist once the work is completed and published" in cleanup
    assert "unchecked task" in cleanup
    assert cleanup.index("Ask the user") < cleanup.index("gh gist delete")


# Answers like the GitHub API from local data, so no test reaches the network.
# Reading one gist returns its contents even when --jq hides them, so that fails.
FAKE_GH = """\
import json, os, re, subprocess, sys

args = sys.argv[1:]
if args[:1] != ["api"]:
    sys.exit(f"not a metadata call: {args}")
paginate = "--paginate" in args
query = args[args.index("--jq") + 1]
(path,) = [a for a in args[1:] if a not in ("--paginate", "--jq", query)]
if re.fullmatch(r"gists/[^/?]+", path):
    sys.exit("this call downloads gist contents")
pages = json.loads(os.environ["FIXTURES"]).get(path, ["HTTP 404"])
for page in pages if paginate else pages[:1]:
    if isinstance(page, str):
        sys.exit(f"gh: {page}")
    done = subprocess.run(["jq", "-r", query], input=json.dumps(page), text=True)
    if done.returncode:
        sys.exit(1)
"""


@pytest.fixture
def offline(skill, tmp_path):
    jq = shutil.which("jq")
    if not jq:
        assert not os.environ.get("CI"), "CI must run these tests, so install jq"
        pytest.skip("jq is not installed")
    fake = tmp_path / "bin/gh"
    fake.parent.mkdir()
    fake.write_text(f"#!{sys.executable}\n{FAKE_GH}")
    fake.chmod(0o755)

    def call(heading, marker, fixtures, **variables):
        """Run the one documented block containing `marker`."""
        blocks = re.findall(r"```sh\n(.*?)```", interim_section(skill, heading), re.S)
        (block,) = [b for b in blocks if marker in b]
        return subprocess.run(
            ["sh", "-c", 'eval "$SETUP"; unset SETUP\n' + block],
            text=True, capture_output=True, timeout=40,
            env={
                "PATH": f"{fake.parent}:{Path(jq).parent}:/usr/bin:/bin",
                "FIXTURES": json.dumps(fixtures),
                # Plain shell variables, as an agent would set them.
                "SETUP": "; ".join(f"{k}='{v}'" for k, v in variables.items()),
            },
        )
    return call


GISTS = "gists?per_page=100"


def listed(description, gist="a1", public=False):
    files = {"00-session-park.md": {}, "cache.md": {}}
    return {"id": gist, "public": public, "description": description, "files": files}


@pytest.mark.parametrize("label, description, found", [
    ("octo/app.js/P9", "[session-park] octo/app.js/P9 cache", True),
    ("octo/app.js/P9", "[session-park] octo/app.js/P92 cache", False),
    ("octo/app.js/P9", "[session-park] octo/appxjs/P9 cache", False),
    ("labs/app/P1", "[session-park] octolabs/app/P1 cache", False),
    ("private-3f9a1c7e", "[session-park] private-3f9a1c7e cache", True),
    ("Octo/App/P9", "[Session-Park] octo/app/p9 cache", True),
    ("octo/app/P9", "[session-park] octo/app/P9", True),
    ("octo/app/P9", "about [session-park] octo/app/P9 cache", False),
    ("octo/app/P9", None, False),
])
def test_gist_search_matches_only_the_exact_label(offline, label, description, found):
    result = offline("Finding saved material", GISTS,
                     {GISTS: [[], [listed(description)]]}, label=label)
    assert result.returncode == 0, result.stderr
    assert result.stdout == (f"a1\tfalse\t{description}\t00-session-park.md,cache.md\n" if found else "")


def test_gist_search_shows_exposure_and_never_hides_a_failure(offline):
    def search(*pages, label="octo/app/P9"):
        return offline("Finding saved material", GISTS, {GISTS: pages}, label=label)

    exposed = listed("[session-park] octo/app/P9 cache", public=True)
    assert "a1\ttrue\t" in search([exposed]).stdout
    assert search([], "HTTP 502").returncode != 0
    missing_label = search([listed("[session-park] octo/app/P9 cache")], label="")
    assert missing_label.returncode != 0 and not missing_label.stdout


def test_verify_checks_revision_and_secrecy_without_contents(offline):
    def check(listing, commits=({"version": "abc123"},), gist="a1"):
        fixtures = {GISTS: listing}
        if commits:
            fixtures[f"gists/{gist}/commits?per_page=1"] = [list(commits)]
        return offline("Checking a gist without downloading it", "/commits?per_page=1",
                       fixtures, gist=gist)

    other = listed("[session-park] octo/app/P9 cache", gist="b2", public=True)
    secret, exposed = listed("x"), listed("x", public=True)
    assert check([[other], [secret]]).stdout.split() == ["abc123", "false"]
    assert check([[other], [exposed]]).stdout.split() == ["abc123", "true"]
    # Not in this account's list, so there is no secrecy answer to trust.
    assert check([[other]]).stdout.split() == ["abc123"]
    assert check(["HTTP 502"]).returncode != 0
    assert check([[other]], commits=None).returncode != 0
    assert check([[secret]], gist="").returncode != 0


def test_read_only_modes_never_download_gist_contents(skill):
    check = interim_section(skill, "Checking a gist without downloading it")
    for command in ("gh gist view", "gh gist clone", "gh api gists/<id>"):
        assert command in check.split("```sh", 1)[0]
    assert "Only `false` means secret" in check and "unknown" in check
    verify = interim_section(skill, "Gists").split("**Verify.**", 1)[1].split("**Link.**", 1)[0]
    assert "#checking-a-gist-without-downloading-it" in verify
    cleanup = interim_section(skill, "Cleanup when finished")
    assert "#checking-a-gist-without-downloading-it" in cleanup
    modes = (skill / "SKILL.md").read_text().split("## Workflow", 1)[0]
    assert "interim-files.md#checking-a-gist-without-downloading-it" in modes


def test_private_folder_lookup_lists_paths_only(offline):
    tree = "repos/me/parked-work/git/trees/HEAD?recursive=1"

    def find(page, **overrides):
        names = {"parking": "me/parked-work", "park_id": "octo/App/P9", **overrides}
        return offline("Finding saved material", "git/trees", {tree: [page]}, **names)

    def listing(*paths, kind="tree", truncated=False):
        entries = [{"path": p, "type": kind} for p in paths]
        return {"truncated": truncated, "tree": entries}

    assert find(listing("octo/app/P92", "octo/app/p9", "octo/app/P9/x")).stdout == "octo/app/p9\n"
    for absent in (listing("octo/app/P92"), listing("octo/app/P9", kind="blob")):
        result = find(absent)
        assert result.returncode == 0 and not result.stdout
    for unknown in (listing("octo/app/P9", truncated=True), "HTTP 404"):
        result = find(unknown)
        assert result.returncode != 0 and not result.stdout
    assert find(listing("octo/app/P9"), park_id="").returncode != 0


def test_commands_refuse_to_run_when_a_variable_was_lost(skill, tmp_path):
    # gh treats an empty repository as the current one, and an empty gist ID as
    # a request to pick one, so a lost variable must stop the command.
    log = tmp_path / "calls"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "gh").write_text(f'#!/bin/sh\necho "$*" >> "{log}"\n')
    (bin_dir / "gh").chmod(0o755)
    text = (skill / "references/interim-files.md").read_text()
    blocks = [b for b in re.findall(r"```sh\n(.*?)```", text, re.S) if "gh " in b]
    rows = re.findall(r"^\s*\| .* \| `(gh (?:gist edit|api) .*)` \|$", text, re.M)
    assert len(blocks) >= 8 and len(rows) == 4
    for command in blocks + rows:
        result = subprocess.run(
            ["sh", "-c", command], text=True, capture_output=True, cwd=tmp_path,
            env={"PATH": f"{bin_dir}:/usr/bin:/bin"},
        )
        assert result.returncode != 0, command
        assert not log.exists(), (command, log.read_text())


def test_privacy_check_names_the_repository_it_checked(skill):
    private = interim_section(skill, "Private parking repository")
    assert ".nameWithOwner, .visibility" in private
    assert "must be the parking repository" in private


def test_new_parking_repository_and_hidden_files_are_covered(skill):
    assert "`HTTP 409`" in interim_section(skill, "Finding saved material")
    assert "start with a dot" in interim_section(skill, "Gists")


def test_failed_temporary_folder_stops_the_setup(skill, tmp_path):
    blocks = re.findall(r"```sh\n(.*?)```", interim_section(skill, "Gists"), re.S)
    create = next(b for b in blocks if "mktemp -d" in b)
    result = subprocess.run(
        ["sh", "-c", create + '\nstatus=$?; printf "%s" "$upload"; exit $status'],
        text=True, capture_output=True,
        env={"PATH": "/usr/bin:/bin", "TMPDIR": str(tmp_path / "missing")},
    )
    assert result.returncode != 0 and not result.stdout


def test_gist_without_a_topic_can_be_repaired_before_verification(skill):
    gists = interim_section(skill, "Gists")
    # `gh gist edit --desc` wants a file to edit when a gist has several.
    repair = (
        '`gh api -X PATCH "gists/${gist:?}" '
        '-f description="[session-park] ${label:?} ${topic:?}" --silent`'
    )
    assert repair in gists and "--desc \"[session-park] ${label:?} ${topic:?}\"`" not in gists
    assert "add the missing topic" in gists.split("**Save.**", 1)[0]


def test_cleanup_keeps_a_record_stored_in_the_private_folder(skill):
    cleanup = interim_section(skill, "Cleanup when finished")
    assert "`README.md` is the recovery record, keep it" in cleanup
    assert cleanup.index("keep it") < cleanup.index("gh gist delete")


def test_private_folder_links_stay_out_of_public_records(skill):
    record = (skill / "references/recovery-record.md").read_text()
    state = record.split("## State and decisions", 1)[1].split("\n## ", 1)[0]
    assert "Never link a private folder from a public record" in state


def test_an_empty_search_is_not_proof_that_nothing_was_saved(skill):
    finding = interim_section(skill, "Finding saved material")
    assert "| The command failed | Unknown." in finding
    assert "gh api user --jq .login" in finding
    assert "never that nothing was saved" in finding


def test_neutral_label_is_generated_once_and_reused(skill):
    park_id = interim_section(skill, "Park ID")
    (command,) = re.findall(r"```sh\n(.*?)```", park_id, re.S)
    made = {
        subprocess.check_output(["sh", "-c", command], env={"PATH": "/usr/bin:/bin"}, text=True)
        for _ in range(3)
    }
    assert len(made) == 3
    assert all(re.fullmatch(r"private-[0-9a-f]{8}\n", label) for label in made)
    assert "Reuse a label the record already has" in park_id


def test_user_guide_says_credentials_are_never_saved():
    guide = (PACKAGE.parents[3] / "docs/skills/session-park.md").read_text()
    survives = guide.split("## What survives", 1)[1].split("\n## ", 1)[0]
    assert "**Credentials are never saved.**" in survives
    assert "how to retrieve" in survives


def test_private_source_is_not_named_in_the_cleanup_notice(skill):
    cleanup = interim_section(skill, "Cleanup when finished")
    template = cleanup.index("Recovery record: <link>")
    rule = cleanup.index("write the neutral label in place of `<park ID>` and omit")
    assert rule < template


def test_gist_commands_work_for_retries_updates_and_agents(skill):
    gists = interim_section(skill, "Gists")
    assert "last path segment" in gists
    assert gists.index("cleanup-when-finished") < gists.index("**Get approval.**")
    assert "every file the gist should contain afterwards" in gists
    assert "If a result has this topic, do not create another" in gists
    blocks = re.findall(r"```sh\n(.*?)```", gists, re.S)
    for block in blocks:
        # A revision check must finish before any edit is run.
        assert not ("gh api" in block and "gh gist edit" in block)
        assert block.count("gh gist edit") == 0
    verify = next(b for b in blocks if "gh gist clone" in b)
    assert ".history[0].version, .public, .description" in verify
    cleanup = interim_section(skill, "Cleanup when finished")
    assert 'gh gist delete "${gist:?}" --yes &&' in cleanup
    assert "printed no error" in cleanup
    assert cleanup.index("recorded revision") < cleanup.index("gh gist delete")


def test_workflow_searches_by_neutral_label_too(skill):
    assert "search by park ID or neutral label" in (skill / "SKILL.md").read_text()


def test_declining_any_destination_warns_of_loss_and_needs_acceptance(skill):
    proposal = (skill / "SKILL.md").read_text().split("### 2.", 1)[1].split("### 3.", 1)[0]
    assert "will be lost if declined" in proposal
    assert "interim-files.md#when-an-item-is-declined" in proposal
    declined = interim_section(skill, "When an item is declined")
    assert "every destination" in declined
    assert "will be lost" in declined and "Do you accept losing it?" in declined
    assert "Silence or approval of other items is not acceptance" in declined
    assert "never authorizes deleting the original" in declined


def test_declined_contents_stay_out_of_the_record(skill):
    declined = interim_section(skill, "When an item is declined")
    for detail in ("topic", "filename", "figures", "conclusions", "tasks"):
        assert detail in declined
    assert "From the moment the user declines" in declined
    assert "its own action ID" in declined and "exact text" in declined
    record = (skill / "references/recovery-record.md").read_text()
    assert "interim-files.md#when-an-item-is-declined" in record
    report = (skill / "SKILL.md").read_text().split("### 6.", 1)[1]
    assert "accepted losing" in report


def test_temporary_copies_are_removed_only_after_the_link_is_saved(skill, tmp_path):
    gists = interim_section(skill, "Gists")
    removal = gists.index("**Remove the temporary copies.**")
    assert gists.index("**Verify.**") < gists.index("**Link.**") < removal
    assert "keep the folder and report its path" in gists[removal:]
    assert "includes removing" in gists[:gists.index("**Get approval.**")]

    blocks = re.findall(r"```sh\n(.*?)```", gists, re.S)
    create = next(b for b in blocks if "mktemp -d" in b)
    remove = next(b for b in blocks if "rm -r" in b)
    # A literal path cannot expand to nothing in a shell that lost the variable.
    assert "$" not in remove and "session-park." in remove
    original = tmp_path / "note.md"
    original.write_text("keep me")
    script = (
        f'set -e\n{create}\ncp "{original}" "$upload/"\n'
        'for p in "$upload" "$clone" "$restored" "$manifest"; do\n'
        '  test "${p%/*}" = "$work"\ndone\n'
    )
    subprocess.run(
        ["sh", "-c", script], check=True,
        env={"PATH": "/usr/bin:/bin", "TMPDIR": str(tmp_path)},
    )
    (made,) = tmp_path.glob("session-park.*")
    subprocess.run(
        ["sh", "-c", re.sub(r"\S*session-park\.\S+", f"'{made}'", remove)], check=True,
    )
    assert not made.exists() and original.read_text() == "keep me"
