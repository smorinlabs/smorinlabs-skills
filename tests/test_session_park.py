"""Exercise the shipped standalone skill against disposable local evidence."""

import json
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
