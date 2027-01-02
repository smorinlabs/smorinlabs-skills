"""Tests for the session-chain review-rules pilot (P84 phase 2).

`review_rules: pilot` applies to one link at a time. Links without it must
behave exactly as before, and no pilot rule may clear a commit without a
reviewer PASS on that exact commit.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from test_session_chain import (
    _git,
    _install_configurable_reviewers,
    _make_verdict_header,
    chain_ctl,
    run_cli,
)
from test_session_chain_sturdiness import Chain

PASS = _make_verdict_header("PASS") + "ok\n"


def FAIL(n: int = 1, **kw: Any) -> str:
    return _make_verdict_header("FAIL", important=n, **kw) + "[IMPORTANT] a.py:1 broken\n"


class Review:
    """One launched link with scripted reviewers."""

    def __init__(self, tmp_path: Path, *, rules: str | None = "pilot", reviewers: tuple[str, ...] = ("claude",), kind: str = "implement", **link: Any) -> None:
        extra = {"review_rules": rules} if rules else {}
        self.ch = Chain(
            tmp_path,
            reviewers=[{"cli": c} for c in reviewers],
            links=[{"id": "P01", "kind": kind, "title": "One", "branch": "feat/p01", **extra, **link}],
        )
        self.cfg = tmp_path / "rev.json"
        _install_configurable_reviewers(self.ch.bin_dir, self.cfg)
        self.prompt = tmp_path / "p.md"
        self.prompt.write_text("Evidence: the caller already checks this.\n")
        self.att, self.wt, self.launch = self.ch.start()
        self.commit("a.py", "A = 1\n")

    def commit(self, name: str, text: str) -> str:
        (self.wt / name).write_text(text)
        _git(self.wt, "add", "-A")
        _git(self.wt, "commit", "-m", f"edit {name}")
        return _git(self.wt, "rev-parse", "HEAD")

    def reply(self, **by_cli: Any) -> None:
        self.cfg.write_text(json.dumps({c: v if isinstance(v, dict) else {"output": v} for c, v in by_cli.items()}))

    def review(self, *extra: str) -> tuple[int, dict[str, Any]]:
        code, out, _ = self.ch.cli("review", "--link", "P01", "--attempt", self.att, "--prompt-file", str(self.prompt), *extra)
        return code, out

    def ready(self) -> bool:
        code, out, _ = self.ch.cli("complete", "--link", "P01", "--attempt", self.att, "--outcome", "merged", "--check-ready")
        assert code == 0 or out["error"]["code"] in ("review_required", "review_verdict_failed"), out
        return code == 0

    def main_moves(self, files: dict[str, str]) -> None:
        """Someone else lands work on the default branch."""
        for name, text in files.items():
            (self.ch.repo / name).write_text(text)
        _git(self.ch.repo, "add", "-A")
        _git(self.ch.repo, "commit", "-m", "other work")
        _git(self.ch.repo, "push", "origin", "main")

    def merge_main(self, resolve: dict[str, str] | None = None) -> str:
        _git(self.wt, "fetch", "origin")
        try:
            _git(self.wt, "merge", "--no-commit", "--no-ff", "origin/main")
        except subprocess.CalledProcessError as exc:
            assert "CONFLICT" in exc.stdout, exc.stderr
        for name, text in (resolve or {}).items():
            (self.wt / name).write_text(text)
        _git(self.wt, "add", "-A")
        _git(self.wt, "commit", "-m", "merge main")
        return _git(self.wt, "rev-parse", "HEAD")


def _patch(out: dict[str, Any]) -> str:
    return "".join(Path(p).read_text() for p in out["receipt"]["artifacts"]["diff_patch_paths"])


def _prompt_sent(out: dict[str, Any]) -> str:
    return Path(out["receipt"]["effective_prompt_path"]).read_text()


# ── the switch ────────────────────────────────────────────────────────────


def test_links_are_standard_unless_switched(tmp_path: Path):
    assert chain_ctl.link_is_pilot({}) is False
    assert chain_ctl.link_is_pilot({"review_rules": "standard"}) is False
    r = Review(tmp_path, rules=None)
    brief = next(r.ch.dir.glob("runs/P01/*/brief.md")).read_text()
    assert "Pilot Review Rules" not in brief and "${" not in brief


def test_pilot_brief_carries_the_rules(tmp_path: Path):
    r = Review(tmp_path)
    brief = next(r.ch.dir.glob("runs/P01/*/brief.md")).read_text()
    assert "Pilot Review Rules" in brief and "${" not in brief
    _, st, _ = r.ch.cli("status")
    assert st["links"][0]["review_rules"] == "pilot"


def test_unknown_rules_are_refused(tmp_path: Path):
    with pytest.raises(AssertionError, match="review_rules"):
        Chain(tmp_path, links=[{"id": "P01", "kind": "implement", "title": "One", "branch": "feat/p01", "review_rules": "loose"}])


@pytest.mark.parametrize(
    ("link", "reviewers"),
    [
        ({"kind": "implement", "branch": "feat/p01", "review_rules": "pilot"}, []),
        ({"kind": "closeout", "review_rules": "pilot"}, [{"cli": "claude"}]),
        ({"kind": "implement", "branch": "feat/p01", "review_rules": ""}, [{"cli": "claude"}]),
    ],
)
def test_pilot_needs_a_reviewer_and_a_reviewed_link(tmp_path: Path, link: dict[str, Any], reviewers: list[Any]):
    with pytest.raises(AssertionError, match="review"):
        Chain(tmp_path, reviewers=reviewers, links=[{"id": "P01", "title": "One", **link}])


def test_owner_switches_a_link_that_has_not_launched(tmp_path: Path):
    ch = Chain(tmp_path, reviewers=[{"cli": "claude"}], links=[{"id": "P01", "kind": "implement", "title": "One", "branch": "feat/p01"}])
    st = ch.state()
    st["links"][0].pop("review_rules", None)  # a chain made by an older version
    (ch.dir / "chain.json").write_text(json.dumps(st, indent=2) + "\n")
    md = ch.dir / "CHAIN.md"
    md.write_text(md.read_text().replace("## Owner Pre-Approvals\n", "## Owner Pre-Approvals\n\n- Fix all valid findings before merging.\n"))

    switch = ("review-budget", "--link", "P01", "--review-rules", "pilot", "--reason", "try it")
    assert ch.cli(*switch)[1]["error"]["code"] == "operator_required"
    before = md.read_text()
    code, out, _ = ch.cli(*switch, "--operator")
    assert code == 0 and out["review_rules"] == "pilot"
    assert ch.state()["links"][0]["review_rules"] == "pilot"
    # The owner is told about the contradiction; their text is never edited.
    assert "Fix all valid findings" in out["warnings"][0]["detail"] and md.read_text() == before

    ch.start()
    assert ch.cli(*switch, "--operator")[1]["error"]["code"] == "illegal_transition"
    code, out, _ = ch.cli("review-budget", "--link", "P01", "--review-rules", "standard", "--reason", "stop", "--operator")
    assert code == 0 and out["review_rules"] == "standard"
    # The worker still has the old brief, so the owner is told to pass the change on.
    assert [w["code"] for w in out["warnings"]] == ["WORKER_BRIEF_OUTDATED"]


@pytest.mark.parametrize(
    ("text", "conflict"),
    [
        ("- Fix all valid findings.", True),
        ("- Address every reviewer finding before merge", True),
        ("- fix any confirmed findings, no exceptions", True),
        ("- Never defer findings.", True),
        ("- Merge when green.", False),
        ("- Fix valid findings that break this link's promise.", False),
        ("- None recorded yet", False),
    ],
)
def test_pre_approval_conflicts_are_recognised(text: str, conflict: bool):
    assert bool(chain_ctl.pre_approval_conflicts(text)) is conflict


def test_init_warns_only_when_a_pilot_link_meets_conflicting_pre_approvals(tmp_path: Path):
    ch = Chain(tmp_path)
    pa = tmp_path / "pa.md"
    pa.write_text("- Fix all valid findings.\n")
    for rules, expected in (("pilot", 1), ("standard", 0)):
        spec = {
            "chain_id": f"c-{rules}",
            "repo": str(ch.repo),
            "worktree_root": str(tmp_path / f"wt-{rules}"),
            "links": [{"id": "Q", "kind": "implement", "title": "Q", "branch": f"feat/{rules}", "review_rules": rules}],
        }
        code, out, err = run_cli(["init", "--spec", "-", "--dir", str(tmp_path / rules), "--owner-pre-approvals-file", str(pa)], env=ch.env, stdin_text=json.dumps(spec))
        assert code == 0, (out, err)
        assert len(out["warnings"]) == expected


# ── merges of the default branch ──────────────────────────────────────────


def test_merge_review_shows_the_resolution_and_not_what_main_brought(tmp_path: Path):
    r = Review(tmp_path)
    r.reply(claude=PASS)
    assert r.review()[0] == 0
    r.main_moves({"a.py": "A = 2\n", "unrelated.py": "NOISE = 1\n" * 500})
    r.commit("later.py", "LATER = 1\n")
    r.merge_main({"a.py": "A = 3\n", "sneaky.py": "EXTRA = 1\n"})
    code, out = r.review()
    patch, prompt = _patch(out), _prompt_sent(out)
    assert code == 0
    assert "+A = 3" in patch and "+LATER = 1" in patch
    assert "+EXTRA = 1" in patch, "an unrelated edit hidden in the merge commit must be shown"
    assert "NOISE" not in patch
    assert "conflict markers" in prompt.lower()
    listing = Path(out["receipt"]["artifacts"]["changed_files_path"]).read_text()
    assert "unrelated.py" in listing and "Changed on both sides" in listing
    # Work that arrived from main is not this link's churn.
    assert out["receipt"]["diff_vs_prev_review"]["insertions"] < 20


def test_standard_links_keep_the_plain_range_after_a_merge(tmp_path: Path):
    r = Review(tmp_path, rules=None)
    r.reply(claude=PASS)
    assert r.review()[0] == 0
    r.main_moves({"unrelated.py": "NOISE = 1\n"})
    r.merge_main()
    code, out = r.review()
    assert code == 0 and "+NOISE = 1" in _patch(out) and out["review_rules"] == "standard"


def test_a_merge_after_the_last_round_gets_one_more_and_only_one(tmp_path: Path):
    r = Review(tmp_path, max_review_rounds=1)
    r.reply(claude=PASS)
    assert r.review()[0] == 0 and r.ready()
    r.main_moves({"a.py": "A = 2\n"})
    r.merge_main({"a.py": "A = 3\n"})
    assert not r.ready(), "a merge is never cleared without a review of the merge commit"
    code, out = r.review()
    assert code == 0 and out["merge_round"] is True
    assert out["convergence"]["completed_rounds"] == out["convergence"]["effective_cap"] == 2
    assert r.ready()

    r.main_moves({"b.py": "B = 1\n"})
    r.merge_main()
    code, out = r.review()
    assert out["error"]["code"] == "review_round_cap_exceeded" and not r.ready()
    # An owner grant still adds exactly one round on top.
    assert r.ch.cli("review-budget", "--link", "P01", "--operator", "--grant", "1", "--reason", "go")[0] == 0
    assert r.review()[0] == 0 and r.ready()


def test_a_failed_merge_round_does_not_clear(tmp_path: Path):
    r = Review(tmp_path, max_review_rounds=1)
    r.reply(claude=PASS)
    r.review()
    r.main_moves({"b.py": "B = 1\n"})
    r.merge_main()
    r.reply(claude=FAIL())
    code, out = r.review()
    assert code == 0 and out["next_step"] == "CAP_REACHED_MUST_BLOCK" and not r.ready()
    r.reply(claude=PASS)
    assert r.review()[1]["error"]["code"] == "review_round_cap_exceeded"


def test_an_outage_does_not_use_up_the_merge_round(tmp_path: Path):
    r = Review(tmp_path, max_review_rounds=1)
    r.reply(claude=PASS)
    r.review()
    r.main_moves({"b.py": "B = 1\n"})
    r.merge_main()
    r.reply(claude={"mode": "exec_error"})
    assert r.review()[1]["error"]["code"] == "all_reviewers_failed" and not r.ready()
    # Own work added after the outage must not ride on the merge round.
    r.commit("own.py", "OWN = 1\n")
    r.reply(claude=PASS)
    assert r.review()[1]["error"]["code"] == "review_round_cap_exceeded"
    _git(r.wt, "reset", "--hard", "HEAD~1")
    assert r.review()[0] == 0 and r.ready()


def _own_commit(r: Review) -> None:
    r.main_moves({"b.py": "B = 1\n"})
    r.merge_main()
    r.commit("own.py", "OWN = 1\n")


def _large_resolution(r: Review) -> None:
    r.main_moves({"b.py": "B = 1\n"})
    r.merge_main({"big.py": "X = 1\n" * 201})


def _binary_resolution(r: Review) -> None:
    r.main_moves({"b.py": "B = 1\n"})
    r.merge_main({"blob.bin": "\x00\x01"})


def _unlanded_branch(r: Review) -> None:
    """`origin/main` is a local ref, so a worker's copy of it proves nothing."""
    _git(r.wt, "checkout", "-b", "side", "HEAD~1")
    side = r.commit("side.py", "SIDE = 1\n")
    _git(r.wt, "checkout", "feat/p01")
    _git(r.wt, "update-ref", "refs/remotes/origin/main", side)
    _git(r.wt, "merge", "--no-ff", "-m", "merge main", side)


def _merge_driver(r: Review) -> None:
    _git(r.wt, "config", "merge.keep.driver", "true")
    r.main_moves({"b.py": "B = 1\n"})
    r.merge_main()


def _hand_merge(r: Review) -> None:
    r.main_moves({"a.py": "A = 2\n"})
    r.merge_main({"a.py": "A = 1\nA = 2\n"})


def _union_attribute_added_later(r: Review) -> None:
    """Built-in `union` would replay this hand-made result as automatic."""
    _hand_merge(r)
    info = Path(_git(r.wt, "rev-parse", "--path-format=absolute", "--git-path", "info/attributes"))
    info.parent.mkdir(exist_ok=True)
    info.write_text("*.py merge=union\n")


def _union_by_default(r: Review) -> None:
    _hand_merge(r)
    _git(r.wt, "config", "merge.default", "union")


def _replaced_merge(r: Review) -> None:
    r.main_moves({"b.py": "B = 1\n"})
    clean = r.merge_main()
    _git(r.wt, "reset", "--hard", "HEAD~1")
    real = r.merge_main({"evil.py": "E = 1\n" * 300})
    _git(r.wt, "replace", real, clean)


@pytest.mark.parametrize(
    "change",
    [_own_commit, _large_resolution, _binary_resolution, _unlanded_branch, _merge_driver, _union_attribute_added_later, _union_by_default, _replaced_merge],
)
def test_the_extra_round_is_refused_for_anything_but_a_small_merge_of_main(tmp_path: Path, change):
    r = Review(tmp_path, max_review_rounds=1)
    r.reply(claude=PASS)
    r.review()
    change(r)
    _code, out = r.review()
    assert out["error"]["code"] == "review_round_cap_exceeded", out
    assert out["error"]["details"]["merge_round_refused"]
    assert not r.ready()


def test_choosing_one_side_of_a_binary_file_is_not_a_small_merge(tmp_path: Path):
    r = Review(tmp_path, max_review_rounds=1)
    r.commit("blob.bin", "\x00ours")
    r.reply(claude=PASS)
    r.review()
    r.main_moves({"blob.bin": "\x00main"})
    r.merge_main({"blob.bin": "\x00ours"})
    _, out = r.review()
    assert "binary" in out["error"]["details"]["merge_round_refused"] and not r.ready()


def test_a_submodule_change_in_the_merge_is_shown_whatever_the_local_settings(tmp_path: Path):
    r = Review(tmp_path)
    r.reply(claude=PASS)
    r.review()
    r.main_moves({"b.py": "B = 1\n"})
    _git(r.wt, "config", "diff.ignoreSubmodules", "all")
    _git(r.wt, "fetch", "origin")
    _git(r.wt, "merge", "--no-commit", "--no-ff", "origin/main")
    _git(r.wt, "update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},vendored")
    _git(r.wt, "commit", "-m", "merge main")
    _, out = r.review()
    assert "Subproject commit" in _patch(out)


def test_a_replay_that_fails_quietly_is_never_taken_as_an_empty_merge(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Without room for temporary objects Git prints an error, exits 0 and shows no changes."""
    r = Review(tmp_path)
    r.reply(claude=PASS)
    r.review()
    anchor = _git(r.wt, "rev-parse", "HEAD")
    _hand_merge(r)
    head = _git(r.wt, "rev-parse", "HEAD")
    st = r.ch.state()
    att = st["links"][0]["attempts"][-1]
    real = chain_ctl.run_bounded
    found = chain_ctl.inspect_default_merges(st, att, r.wt, anchor, head)
    assert found["proven"] and found["resolution_lines"] > 0

    def full_disk(cmd: list[str], **kw: Any) -> Any:
        res = real(cmd, **kw)
        if "--remerge-diff" in cmd:
            res.stdout, res.stderr = "", "error: unable to create temporary object directory\n"
        return res

    monkeypatch.setattr(chain_ctl, "run_bounded", full_disk)
    assert chain_ctl.inspect_default_merges(st, att, r.wt, anchor, head)["proven"] is False
    target = {"mode": "delta", "diff_range": f"{anchor}..{head}", "range_base": anchor, "default_merges": found}
    with pytest.raises(chain_ctl.ChainError, match="merge evidence"):
        chain_ctl.generate_review_diff_artifacts(r.wt, tmp_path / "ev", target, anchor, head, None)


def test_a_binary_file_forced_to_text_does_not_pass_as_a_small_resolution(tmp_path: Path):
    r = Review(tmp_path, max_review_rounds=1)
    r.reply(claude=PASS)
    r.review()
    r.main_moves({".gitattributes": "*.bin diff\n"})
    r.merge_main({"blob.bin": "\x00\x01"})
    _, out = r.review()
    assert out["error"]["code"] == "review_round_cap_exceeded", out


def test_the_extra_round_needs_an_earlier_pass(tmp_path: Path):
    r = Review(tmp_path, max_review_rounds=1)
    r.reply(claude=FAIL())
    r.review()
    r.main_moves({"b.py": "B = 1\n"})
    r.merge_main()
    assert r.review()[1]["error"]["code"] == "review_round_cap_exceeded"


@pytest.mark.parametrize("change", [_unlanded_branch, _merge_driver, _union_attribute_added_later])
def test_an_unproven_merge_is_reviewed_in_full(tmp_path: Path, change):
    r = Review(tmp_path)
    r.reply(claude=PASS)
    r.review()
    change(r)
    code, out = r.review()
    assert code == 0 and any(ln in _patch(out) for ln in ("+SIDE = 1", "+B = 1", "+A = 2"))


def test_standard_links_get_no_merge_round(tmp_path: Path):
    r = Review(tmp_path, rules=None, max_review_rounds=1)
    r.reply(claude=PASS)
    r.review()
    r.main_moves({"b.py": "B = 1\n"})
    r.merge_main()
    assert r.review()[1]["error"]["code"] == "review_round_cap_exceeded"


# ── early stop ────────────────────────────────────────────────────────────


@pytest.mark.parametrize(("rules", "stops"), [("pilot", False), (None, True)])
def test_size_alone_stops_only_standard_links(tmp_path: Path, rules: str | None, stops: bool):
    r = Review(tmp_path, rules=rules)
    out: dict[str, Any] = {}
    for n in (3, 2, 1):
        r.reply(claude=FAIL(n))
        _, out = r.review()
        r.commit(f"fix{n}.py", "F = 1\n" * 10)
    conv = out["convergence"]
    assert conv["early_stop_triggered"] is stops
    assert any(s.startswith("cumulative_churn_high") for s in conv["ratchet_reasons"]), "the signal is still reported"


def test_findings_that_do_not_shrink_still_stop_a_pilot_link(tmp_path: Path):
    r = Review(tmp_path)
    out: dict[str, Any] = {}
    for n in range(3):
        r.reply(claude=FAIL(2))
        _, out = r.review()
        r.commit(f"fix{n}.py", "F = 1\n")
    assert out["convergence"]["early_stop_triggered"] is True


# ── malformed replies ─────────────────────────────────────────────────────


def test_a_malformed_reply_goes_to_the_next_reviewer_and_is_not_a_round(tmp_path: Path):
    r = Review(tmp_path, reviewers=("claude", "codex"))
    r.reply(claude="I think it is fine.\n", codex=PASS)
    code, out = r.review()
    assert code == 0 and out["receipt"]["winner"]["cli"] == "codex" and r.ready()
    assert out["convergence"]["completed_rounds"] == 1
    assert "I think it is fine" in Path(out["malformed_replies"][0]).read_text()


def test_only_malformed_replies_never_clear_and_are_bounded(tmp_path: Path):
    r = Review(tmp_path)
    r.reply(claude="PASS, looks good\n")
    codes = [r.review()[1]["error"]["code"] for _ in range(4)]
    assert codes == ["all_reviewers_failed"] * 3 + ["review_infra_failure_cap"]
    assert not r.ready()


def test_a_contradictory_reply_still_counts_as_a_round(tmp_path: Path):
    r = Review(tmp_path, reviewers=("claude", "codex"))
    r.reply(claude=_make_verdict_header("PASS", critical=1) + "x\n", codex=PASS)
    code, out = r.review()
    assert code == 0 and out["receipt"]["winner"]["cli"] == "claude" and not r.ready()


def test_standard_links_keep_a_malformed_reply_as_a_round(tmp_path: Path):
    r = Review(tmp_path, rules=None, reviewers=("claude", "codex"))
    r.reply(claude="fine\n", codex=PASS)
    code, out = r.review()
    assert code == 0 and out["parsed_verdict"]["parse_status"] == "malformed" and not r.ready()


# ── one re-judgment by the same reviewer ──────────────────────────────────


def test_the_same_reviewer_may_withdraw_a_finding_once(tmp_path: Path):
    r = Review(tmp_path, reviewers=("claude", "codex"))
    r.reply(claude={"mode": "exec_error"}, codex=FAIL())
    _, first = r.review()
    # claude works again, but the finding belongs to codex.
    r.reply(claude=FAIL(3), codex=PASS)
    code, out = r.review()
    assert code == 0 and out["receipt"]["winner"]["cli"] == "codex"
    assert out["rejudges"] == first["review_id"]
    assert "+A = 1" in _patch(out), "the reviewer must see the change it judged, not an empty delta"
    assert "the caller already checks this" in _prompt_sent(out)
    assert out["convergence"]["completed_rounds"] == 2 and r.ready()


def test_a_second_attempt_on_the_same_commit_cannot_clear(tmp_path: Path):
    r = Review(tmp_path)
    r.reply(claude=FAIL())
    r.review()
    r.review()
    r.reply(claude=PASS)
    code, out = r.review()
    assert code == 0 and out["parsed_verdict"]["parse_status"] == "empty_delta_after_fail" and not r.ready()


def test_an_outage_does_not_use_up_the_re_judgment_or_reach_another_reviewer(tmp_path: Path):
    r = Review(tmp_path, reviewers=("claude", "codex"))
    r.reply(claude=FAIL(), codex=PASS)
    r.review()
    r.reply(claude={"mode": "exec_error"}, codex=PASS)
    assert r.review()[1]["error"]["code"] == "all_reviewers_failed" and not r.ready()
    r.reply(claude=PASS)
    assert r.review()[0] == 0 and r.ready()


@pytest.mark.parametrize("outage", [False, True])
def test_a_passed_second_judgment_survives_another_review(tmp_path: Path, outage: bool):
    r = Review(tmp_path, max_review_rounds=6)
    r.reply(claude=FAIL())
    r.review()
    r.reply(claude=PASS)
    r.review()
    if outage:
        r.reply(claude={"mode": "exec_error"})
        r.review()
        assert not r.ready()
        r.reply(claude=PASS)
    assert r.review()[0] == 0 and r.ready()
    # A new finding on the same commit counts again, and the second judgment is spent.
    r.reply(claude=FAIL())
    r.review()
    r.reply(claude=PASS)
    assert r.review()[0] == 0 and not r.ready()


def test_an_escalation_belongs_to_the_owner_not_a_re_judgment(tmp_path: Path):
    r = Review(tmp_path)
    r.reply(claude=_make_verdict_header("FAIL", escalated=1) + "[ESCALATED] fenced file\n")
    r.review()
    r.reply(claude=PASS)
    code, out = r.review()
    assert code == 0 and not out.get("rejudges") and not r.ready()


@pytest.mark.parametrize("first", [FAIL(), _make_verdict_header("FAIL", escalated=1) + "[ESCALATED] fenced\n"])
def test_another_reviewer_cannot_clear_a_failed_audit_of_merged_links(tmp_path: Path, first: str):
    ch = Chain(
        tmp_path,
        reviewers=[{"cli": "claude"}, {"cli": "codex"}],
        links=[
            {"id": "P01", "kind": "implement", "title": "One", "branch": "feat/p01"},
            {"id": "R01", "kind": "adversarial-review", "title": "Audit", "branch": "chore/r01", "depends_on": ["P01"], "review_rules": "pilot"},
        ],
    )
    cfg, prompt = tmp_path / "rev.json", tmp_path / "p.md"
    _install_configurable_reviewers(ch.bin_dir, cfg)
    prompt.write_text("audit\n")
    att, wt, _ = ch.start()
    (wt / "feat.py").write_text("OK = 1\n")
    _git(wt, "add", "-A")
    _git(wt, "commit", "-m", "feat")
    cfg.write_text(json.dumps({"claude": {"output": PASS}}))
    assert ch.cli("review", "--link", "P01", "--attempt", att, "--prompt-file", str(prompt))[0] == 0
    _git(wt, "push", "origin", "HEAD:refs/heads/main")
    code, out, _ = ch.cli("complete", "--link", "P01", "--attempt", att, "--outcome", "merged")
    assert code == 0, out
    att, _, _ = ch.start()
    audit = ("review", "--link", "R01", "--attempt", att, "--prompt-file", str(prompt))
    cfg.write_text(json.dumps({"claude": {"output": first}, "codex": {"output": PASS}}))
    ch.cli(*audit)
    if "ESCALATED: 0" in first:
        assert ch.cli(*audit)[1]["rejudges"]
    cfg.write_text(json.dumps({"claude": {"mode": "exec_error"}, "codex": {"output": PASS}}))
    code, out, _ = ch.cli(*audit)
    assert code == 0 and out["parsed_verdict"]["parse_status"] == "empty_delta_after_fail"
    assert out["convergence"]["latest_cleared"] is False


def test_a_new_blocker_after_the_second_judgment_is_not_forgotten():
    def rev(verdict: str, *, coverage: str = "COMPLETE", critical: int = 0, rejudges: str | None = None) -> dict[str, Any]:
        text = _make_verdict_header(verdict, critical=critical).replace("COVERAGE: COMPLETE", f"COVERAGE: {coverage}")
        return {"ok": True, "head_sha": "a", "rejudges": rejudges, "parsed_verdict": chain_ctl.parse_review_verdict(text)}

    def stands(*reviews: dict[str, Any]) -> bool:
        return chain_ctl._commit_stands_failed({"attempts": [{"reviews": list(reviews)}]}, "a")

    failed, withdrawn = rev("FAIL", critical=1), rev("PASS", rejudges="x")
    partial = rev("FAIL", critical=1, coverage="PARTIAL")
    assert stands(failed) and not stands(failed, withdrawn)
    assert stands(failed, withdrawn, partial, rev("PASS"))
    assert not stands(failed, withdrawn, rev("FAIL", coverage="PARTIAL"))  # only the coverage was short
    assert not stands(partial)  # an incomplete first review may simply be run again


def test_punctuation_after_a_url_does_not_break_redaction():
    text = chain_ctl.redact_text("remote: Failed to connect to proxy (http://user:pw@localhost:8080).")
    assert "Failed to connect" in text and "pw" not in text


def test_altered_findings_give_no_re_judgment(tmp_path: Path):
    r = Review(tmp_path)
    r.reply(claude=FAIL())
    _, out = r.review()
    Path(out["receipt"]["winner"]["output_path"]).write_text("nothing to see\n")
    r.reply(claude=PASS)
    assert not r.review()[1].get("rejudges") and not r.ready()


def test_a_garbled_reply_does_not_block_the_link(tmp_path: Path):
    """Replies may hold Windows line endings, accents or bytes that are not text."""
    r = Review(tmp_path)
    raw = FAIL().replace("\n", "\r\n").encode() + "caf\u00e9\r\n".encode() + b"\xff\xfe\n"
    (r.ch.bin_dir / "claude").write_text(f"#!{sys.executable}\nimport sys\nsys.stdout.buffer.write({raw!r})\n")
    code, first = r.review()
    assert code == 0 and first["parsed_verdict"]["verdict"] == "FAIL"
    code, again = r.review()
    assert code == 0 and again["rejudges"] == first["review_id"]
    r.commit("fix.py", "F = 1\n")
    assert r.review()[0] == 0


def test_rules_cannot_change_while_a_review_runs(tmp_path: Path):
    r = Review(tmp_path)
    st = r.ch.state()
    gone = subprocess.Popen(["true"])
    gone.wait()
    for pid, blocked in ((os.getpid(), True), (gone.pid, False)):
        st["links"][0]["attempts"][-1]["pending_review"] = {"review_id": "rev-x", "pid": pid}
        (r.ch.dir / "chain.json").write_text(json.dumps(st, indent=2) + "\n")
        _, out, _ = r.ch.cli("review-budget", "--link", "P01", "--review-rules", "standard", "--reason", "stop", "--operator")
        assert (out.get("error", {}).get("code") == "review_in_progress") is blocked


def test_a_worker_cannot_be_its_own_only_reviewer(tmp_path: Path):
    with pytest.raises(AssertionError, match="no reviewer that may review it"):
        Chain(tmp_path, execution={"agent": "claude"}, reviewers=[{"cli": "claude"}], links=[{"id": "P01", "kind": "implement", "title": "One", "branch": "feat/p01", "review_rules": "pilot"}])


def test_a_pilot_link_whose_reviewers_were_removed_does_not_load(tmp_path: Path):
    r = Review(tmp_path)
    st = r.ch.state()
    st["reviewers"] = []
    (r.ch.dir / "chain.json").write_text(json.dumps(st, indent=2) + "\n")
    _, out, _ = r.ch.cli("complete", "--link", "P01", "--attempt", r.att, "--outcome", "merged", "--check-ready")
    assert out["error"]["code"] == "no_reviewers"


def test_the_full_range_fallback_ignores_replaced_commits(tmp_path: Path):
    r = Review(tmp_path)
    r.reply(claude=PASS)
    r.review()
    _replaced_merge(r)
    _, out = r.review()
    assert "+E = 1" in _patch(out)


def test_local_settings_cannot_hide_a_submodule_from_an_ordinary_round(tmp_path: Path):
    r = Review(tmp_path)
    _git(r.wt, "config", "diff.ignoreSubmodules", "all")
    _git(r.wt, "update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},sub")
    _git(r.wt, "commit", "-m", "pin submodule")
    r.reply(claude=PASS)
    _, out = r.review()
    assert "Subproject commit" in _patch(out)


def test_returning_to_a_failed_commit_does_not_reopen_it(tmp_path: Path):
    r = Review(tmp_path, max_review_rounds=6)
    r.reply(claude=FAIL())
    r.review()
    r.review()
    r.commit("other.py", "O = 1\n")
    r.review()
    _git(r.wt, "reset", "--hard", "HEAD~1")
    r.reply(claude=PASS)
    assert r.review()[0] == 0 and not r.ready()


def test_a_shallow_clone_falls_back_to_the_full_range(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    r = Review(tmp_path)
    anchor = _git(r.wt, "rev-parse", "HEAD")
    r.main_moves({"b.py": "B = 1\n"})
    head = r.merge_main()

    def no_common_ancestor(*_a: Any) -> Any:
        raise chain_ctl.ChainError("no merge base", code="git_error", exit_code=1)

    monkeypatch.setattr(chain_ctl, "_merge_sides", no_common_ancestor)
    st = r.ch.state()
    assert chain_ctl.inspect_default_merges(st, st["links"][0]["attempts"][-1], r.wt, anchor, head)["proven"] is False


def test_a_second_judgment_of_a_merge_shows_no_less_if_git_settings_change(tmp_path: Path):
    r = Review(tmp_path)
    r.reply(claude=PASS)
    r.review()
    _hand_merge(r)
    r.reply(claude=FAIL())
    _, first = r.review()
    assert " A = 2" in _patch(first)
    info = Path(_git(r.wt, "rev-parse", "--path-format=absolute", "--git-path", "info/attributes"))
    info.parent.mkdir(exist_ok=True)
    info.write_text("*.py merge=union\n")
    _, refused = r.review()
    assert refused["error"]["code"] == "merge_evidence_unavailable"
    info.unlink()
    _, again = r.review()
    assert again["rejudges"] == first["review_id"] and _patch(again) == _patch(first)
    assert again["convergence"]["completed_rounds"] == 3


def test_a_re_judgment_respects_the_cap(tmp_path: Path):
    r = Review(tmp_path, max_review_rounds=1)
    r.reply(claude=FAIL())
    r.review()
    r.reply(claude=PASS)
    assert r.review()[1]["error"]["code"] == "review_round_cap_exceeded" and not r.ready()


def test_an_altered_receipt_gives_no_re_judgment(tmp_path: Path):
    r = Review(tmp_path)
    r.reply(claude=FAIL())
    _, out = r.review()
    receipt = Path(out["receipt_path"])
    receipt.write_text(receipt.read_text().replace(out["receipt"]["head_sha"], "0" * 40, 1))
    r.reply(claude=PASS)
    _code, again = r.review()
    assert not again.get("rejudges") and not r.ready()


def test_standard_links_get_no_re_judgment(tmp_path: Path):
    r = Review(tmp_path, rules=None)
    r.reply(claude=FAIL())
    r.review()
    r.reply(claude=PASS)
    assert r.review()[1]["parsed_verdict"]["parse_status"] == "empty_delta_after_fail" and not r.ready()


def test_dry_run_previews_the_merge_evidence_without_writing(tmp_path: Path):
    r = Review(tmp_path, max_review_rounds=1)
    r.reply(claude=PASS)
    r.review()
    r.main_moves({"b.py": "B = 1\n"})
    r.merge_main()
    before = (r.ch.dir / "chain.json").read_text()
    code, out = r.review("--dry-run")
    assert code == 0 and out["audit_target"]["default_merges"]["merge_only"] is True
    assert (out["next_round"], out["effective_cap"], out["rounds_remaining"]) == (2, 2, 1)
    assert (r.ch.dir / "chain.json").read_text() == before
    assert _git(r.ch.repo, "for-each-ref", "refs/session-chain") == ""
