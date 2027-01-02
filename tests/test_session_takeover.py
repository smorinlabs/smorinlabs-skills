"""Tests for the session-takeover helper.

Run: uv run pytest tests/test_session_takeover.py -q
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "plugins/session/skills/session-takeover"


def load_module():
    loader = importlib.machinery.SourceFileLoader("session_takeover", str(SKILL / "scripts/session-takeover"))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("session_takeover", loader))
    loader.exec_module(mod)
    return mod


st = load_module()

OWN = {"in_rex": True, "session_id": "session:A", "block_id": "block:me", "basis": "",
       "agent": "claude", "conversation_id": "me"}
OUT = {**OWN, "in_rex": False, "session_id": None, "block_id": None}


def cand(cid, **kw):
    return {"where": "rex", "tool": "claude", "conversation_id": cid, "title": cid, "cwd": "/w",
            "state": "idle", "updated": "2026-12-31T00:00:00Z", **kw}


# ── arguments ────────────────────────────────────────────────────────────


def test_args_defaults_and_values():
    assert st.parse_args([]) == {"query": "", "rex": None, "session": None, "window": None, "tool": None}
    got = st.parse_args(["--rex", "--session", "web", "--tool", "codex", "login", "bug"])
    assert got == {"query": "login bug", "rex": True, "session": "web", "window": None, "tool": "codex"}
    assert st.parse_args(["--no-rex"])["rex"] is False


@pytest.mark.parametrize("argv", [["--rex", "--no-rex"], ["--no-rex", "--session", "x"],
                                  ["--no-rex", "--window", "x"], ["--session"], ["--tool", "vim"],
                                  ["--bogus"]])
def test_args_refused(argv):
    with pytest.raises(st.TakeoverRefusal):
        st.parse_args(argv)


def test_every_flag_is_in_the_argument_hint():
    hint = re.search(r'^argument-hint: "(.*)"$', (SKILL / "SKILL.md").read_text(), re.M).group(1)
    for flag in st.VALUE_FLAGS + st.BOOL_FLAGS:
        assert flag in hint
    assert "[query]" in hint


# ── where to search ──────────────────────────────────────────────────────


@pytest.mark.parametrize("own, rex, expected", [
    (OWN, None, ["siblings", "rex", "saved"]),
    (OUT, None, ["saved"]),
    (OUT, True, ["rex", "saved"]),
    (OWN, False, ["saved"]),
])
def test_scopes_follow_detection_unless_overridden(own, rex, expected):
    assert st.scopes(own, rex) == expected


def test_outside_rex_no_rex_command_runs(monkeypatch):
    monkeypatch.setattr(st.sm, "caller_identity", lambda *_: ("claude", "me"))
    monkeypatch.setattr(st.sm, "process_ancestors", lambda: [])
    monkeypatch.setattr(st.sm, "_run_json", lambda argv: pytest.fail(f"ran {argv}"))
    own = st.locate_self({})
    assert own["in_rex"] is False and own["conversation_id"] == "me"


def test_stale_rex_variables_do_not_count(monkeypatch):
    monkeypatch.setattr(st.sm, "caller_identity", lambda *_: ("claude", "me"))
    monkeypatch.setattr(st.sm, "process_ancestors", lambda: [])
    monkeypatch.setattr(st.sm, "list_blocks", lambda s: [])
    own = st.locate_self({"REX_SESSION": "session:A", "REX_BLOCK": "block:gone"})
    assert own["in_rex"] is False and "stale" in own["basis"]


# ── choosing ─────────────────────────────────────────────────────────────


def run_find(own, by_scope, **kw):
    calls = []

    def search(scope):
        calls.append(scope)
        return by_scope.get(scope, []), []
    opts = {"query": "", "rex": None, "session": None, "window": None, "tool": None, **kw}
    return st.find(own, opts, search), calls


def test_single_sibling_is_proposed_for_confirmation():
    got, calls = run_find(OWN, {"siblings": [cand("a")]})
    assert (got["decision"], got["scope"], calls) == ("confirm_one", "siblings", ["siblings"])


def test_several_siblings_ask_and_none_widens():
    got, _ = run_find(OWN, {"siblings": [cand("a"), cand("b")]})
    assert got["decision"] == "choose"
    got, calls = run_find(OWN, {"saved": [cand("s", where="saved")]})
    assert got["scope"] == "saved" and calls == ["siblings", "rex", "saved"]
    assert run_find(OUT, {})[0]["decision"] == "none"


def test_never_offers_itself_and_filters_by_query_and_tool():
    pool = {"siblings": [cand("me"), cand("x", title="Login bug"), cand("y", tool="codex", title="login")]}
    got, _ = run_find(OWN, pool, query="LOGIN", tool="claude")
    assert [c["conversation_id"] for c in got["candidates"]] == ["x"]


def test_named_window_never_widens_past_rex():
    got, calls = run_find(OUT, {"saved": [cand("s")]}, window="w")
    assert got["decision"] == "none" and calls == ["rex"]


def test_same_conversation_id_in_another_tool_is_not_self():
    got, _ = run_find(OWN, {"siblings": [cand("me", tool="codex")]})
    assert got["decision"] == "confirm_one"


def test_unidentified_tab_is_offered_not_hidden():
    got, _ = run_find(OWN, {"siblings": [cand(None), cand("b")]})
    assert got["decision"] == "choose"


# ── reading ──────────────────────────────────────────────────────────────


def write(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return str(path)


def user(text, **kw):
    return {"type": "user", "timestamp": "t", "cwd": "/r", "message": {"role": "user", "content": text}, **kw}


def test_read_claude(tmp_path):
    f = write(tmp_path / "c.jsonl", [
        user("build it"), user("hidden", isMeta=True), user("sub", isSidechain=True),
        user("<task-notification> done </task-notification>"),
        {"type": "assistant", "cwd": "/r2", "message": {"content": [
            {"type": "text", "text": "working"},
            {"type": "tool_use", "id": "1", "name": "Bash", "input": {"command": "ls"}},
            {"type": "tool_use", "id": "2", "name": "Bash", "input": {"command": "make deploy"}}]}},
        user([{"type": "tool_result", "tool_use_id": "1", "content": "ok"}]),
        {"type": "assistant", "isApiErrorMessage": True, "message": {"content": [
            {"type": "text", "text": "You've hit your 5-hour limit"}]}},
    ])
    got = st.read_transcript("claude", f)
    assert [p["text"] for p in got["prompts"]] == ["build it"]
    assert got["replies"][-1]["text"] == "working"
    assert "make deploy" in got["unfinished_tools"][0] and len(got["unfinished_tools"]) == 1
    assert got["last_error"]["text"].startswith("You've hit") and got["activity_after_error"] is False
    assert got["directories"] == ["/r", "/r2"]


def test_activity_after_a_limit_is_reported(tmp_path):
    f = write(tmp_path / "c.jsonl", [
        {"type": "assistant", "isApiErrorMessage": True, "message": {"content": "limit"}}, user("go on")])
    assert st.read_transcript("claude", f)["activity_after_error"] is True


def test_read_codex(tmp_path):
    def item(**p):
        return {"type": "response_item", "timestamp": "t", "payload": p}
    f = write(tmp_path / "x.jsonl", [
        {"type": "turn_context", "payload": {"cwd": "/r"}},
        item(type="message", role="user", content=[{"type": "input_text", "text": "# AGENTS.md instructions for /r"}]),
        item(type="message", role="user", content=[{"type": "input_text", "text": "fix login"}]),
        item(type="message", role="assistant", content=[{"type": "output_text", "text": "on it"}]),
        item(type="custom_tool_call", call_id="1", name="exec", input="pytest"),
    ])
    got = st.read_transcript("codex", f)
    assert [p["text"] for p in got["prompts"]] == ["fix login"]
    assert got["replies"][0]["text"] == "on it" and "pytest" in got["unfinished_tools"][0]


# ── the notice ───────────────────────────────────────────────────────────


def test_notice_is_one_line_and_says_where():
    text = st.notice("ab12cd34", "Claude Code", "new-id", "web", "login", "2026-12-31 09:00 PST")
    assert "\n" not in text and text.startswith("Session moved.")
    for part in ("ab12cd34", "new-id", "web", "login", "2026-12-31 09:00 PST", "Do not continue", "Acknowledged"):
        assert part in text


@pytest.mark.parametrize("screen, menu, prompt, draft", [
    ("done\n❯ \n────\n  auto mode on", False, False, ""),
    ("Do you want to proceed?\n❯ 1. Yes\n  2. No", True, True, ""),
    ("What do you want to do?\n› 1. Stop and wait\n  2. Upgrade", True, False, ""),
    ("done\n❯ half typed", False, False, "half typed"),
])
def test_screen_check(screen, menu, prompt, draft):
    got = st.screen_check(screen)
    assert (got["menu"], got["prompt"], got["draft"]) == (menu, prompt, draft)


class Fake:
    """A pane whose transcript records what is sent to it."""

    def __init__(self, tmp_path, state="idle", screen="❯ ", records=True):
        self.path = tmp_path / "old.jsonl"
        write(self.path, [user("build it")])
        self.state_, self.screen_, self.records = state, screen, records
        self.sent, self.closed, self.alive_ = [], None, True

    def problems(self, target): return []
    def state(self, target): return self.state_
    def screen(self, target): return self.screen_

    def send(self, target, text):
        self.sent.append(text)
        if self.records:
            with self.path.open("a") as fh:
                fh.write(json.dumps(user(text)) + "\n")
        return True

    def close(self, target):
        self.closed, self.alive_ = "pane" if target["panes"] > 1 else "window", False
        return True

    def alive(self, pid): return self.alive_
    def sleep(self, s): pass


def target(fake, **kw):
    return cand("old", transcript=str(fake.path), pid=5, session_id="session:A", window_id="window:1",
                block_id="block:1", panes=1, **kw)


HERE = {"agent": "claude", "conversation_id": "new", "session": "web", "window": "tab"}


def test_notify_records_a_receipt(tmp_path):
    f = Fake(tmp_path)
    got = st.notify(target(f), HERE, f)
    assert got["recorded"] is True and got["token"] in f.sent[0]


@pytest.mark.parametrize("kw", [{"state": "busy"}, {"state": "unknown"},
                                {"screen": "❯ 1. Yes\n  2. No"}, {"screen": "❯ draft"}])
def test_notify_sends_nothing_unless_the_agent_waits_at_an_empty_input(tmp_path, kw):
    f = Fake(tmp_path, **kw)
    with pytest.raises(st.TakeoverRefusal):
        st.notify(target(f), HERE, f)
    assert f.sent == []


def test_checked_screen_overrides_a_draft_but_never_a_menu(tmp_path):
    f = Fake(tmp_path, screen="❯ Try asking about tests")
    assert st.notify(target(f), HERE, f, screen_checked=True)["recorded"]
    f = Fake(tmp_path, screen="❯ 1. Yes\n  2. No")
    with pytest.raises(st.TakeoverRefusal):
        st.notify(target(f), HERE, f, screen_checked=True)


def test_unrecorded_notice_is_reported_not_assumed(tmp_path):
    f = Fake(tmp_path, records=False)
    assert st.notify(target(f), HERE, f)["recorded"] is False


def test_notify_refuses_itself_and_saved_sessions(tmp_path):
    f = Fake(tmp_path)
    for t in ({**target(f), "conversation_id": "new"}, {**target(f), "where": "saved"}):
        with pytest.raises(st.TakeoverRefusal):
            st.notify(t, HERE, f)


# ── closing ──────────────────────────────────────────────────────────────


def test_close_only_the_pane_when_the_tab_has_others(tmp_path):
    f = Fake(tmp_path)
    receipt = st.notify(target(f), HERE, f)
    receipt["target"]["panes"] = 2
    assert st.close(receipt, HERE, f)["agent_exited"] is True and f.closed == "pane"


def test_close_refused_after_new_input_or_while_busy(tmp_path):
    f = Fake(tmp_path)
    receipt = st.notify(target(f), HERE, f)
    f.state_ = "background"
    with pytest.raises(st.TakeoverRefusal, match="background"):
        st.close(receipt, HERE, f)
    f.state_ = "idle"
    with f.path.open("a") as fh:
        fh.write(json.dumps(user("actually, keep going here")) + "\n")
    with pytest.raises(st.TakeoverRefusal, match="typed"):
        st.close(receipt, HERE, f)
    assert f.closed is None


def test_close_without_a_recorded_notice_needs_the_flag(tmp_path):
    f = Fake(tmp_path, records=False)
    receipt = st.notify(target(f), HERE, f)
    with pytest.raises(st.TakeoverRefusal, match="notice"):
        st.close(receipt, HERE, f)
    assert st.close(receipt, HERE, f, without_notice=True)["agent_exited"]


# ── review findings on PR 168 ────────────────────────────────────────────


def rex_world(monkeypatch, argv0, rows=()):
    monkeypatch.setattr(st, "rex_sessions", lambda: [{"session_id": "session:A", "label": "web"}])
    monkeypatch.setattr(st, "inventory", lambda *a: list(rows))
    monkeypatch.setattr(st.sm, "_run_json", lambda argv: {"host_id": "h"})
    monkeypatch.setattr(st.sm, "list_blocks", lambda s: [
        {"block_id": "block:1", "window_id": "window:1", "host_id": "h"}])
    monkeypatch.setattr(st.sm, "list_windows", lambda s: [{"window_id": "window:1", "label": "tab"}])
    monkeypatch.setattr(st.sm, "block_process", lambda s, b: {
        "foreground": {"argv0": argv0, "pid": 5, "cwd": "/w"}})
    return st.rex_candidates(OWN, "siblings", st.parse_args([]))


def test_opencode_pane_is_named_as_unsupported(monkeypatch):
    found, skipped = rex_world(monkeypatch, "/opt/bin/opencode")
    assert found == [] and "OpenCode" in skipped[0] and "no agent running" not in skipped[0]


def test_rex_candidate_keeps_the_export_command(monkeypatch):
    monkeypatch.setattr(st, "pane_identity", lambda *a: ("m1", ""))
    monkeypatch.setattr(st, "agent_state", lambda *a: "idle")
    found, _ = rex_world(monkeypatch, "muse", [
        {"tool": "muse", "id": "m1", "export_command": "muse export --session m1"}])
    assert found[0]["export_command"] == "muse export --session m1"


def test_own_title_does_not_stop_the_transcript_search(monkeypatch, tmp_path):
    old = tmp_path / "old.jsonl"
    old.write_text("we fixed the login page\n")
    monkeypatch.setattr(st, "inventory", lambda *a: [
        {"tool": "claude", "id": "me", "title": "find the login session"},
        {"tool": "claude", "id": "old", "title": "Untitled", "transcript": str(old)}])
    opts = st.parse_args(["login"])
    got = st.find(OUT, opts, lambda scope: st.saved_candidates(opts, OUT))
    assert [c["conversation_id"] for c in got["candidates"]] == ["old"]


def test_unknown_own_id_does_not_hide_an_unidentified_sibling():
    own = {**OWN, "agent": "muse", "conversation_id": None}
    got, _ = run_find(own, {"siblings": [cand(None, tool="muse")]})
    assert got["decision"] == "confirm_one"


def test_failed_digest_is_refused(tmp_path):
    with pytest.raises(st.TakeoverRefusal):
        st.read_transcript("borg1", str(tmp_path / "missing.jsonl"))


BOX = "done\n────\n❯ {}\n────\n  auto mode on"


@pytest.mark.parametrize("typed, ok", [
    ("Session moved. Reply only: Acknowledged.", True),
    ("Session moved. Reply\n  only: Acknowledged.", True),
    ("Session moved. Reply only: Acknowledged. wait, one more", False),
    ("Session moved. Reply only: Acknowledged.\n  wait", False),
    ("hold on Session moved. Reply only: Acknowledged.", False),
])
def test_input_box_must_hold_only_the_notice(typed, ok):
    assert st.holds_only(BOX.format(typed), "Session moved. Reply only: Acknowledged.") is ok


def test_text_submitted_together_with_the_notice_counts_as_typed(tmp_path):
    f = Fake(tmp_path)
    receipt = st.notify(target(f), HERE, f)
    write(f.path, [user(receipt["notice"] + " and fix the footer")])
    with pytest.raises(st.TakeoverRefusal, match="typed"):
        st.close(receipt, HERE, f)


def test_close_needs_consent_when_later_input_cannot_be_checked(tmp_path):
    f = Fake(tmp_path)
    receipt = st.notify(target(f, tool="borg1"), HERE, f)
    with pytest.raises(st.TakeoverRefusal, match="input-unchecked"):
        st.close(receipt, HERE, f)
    assert st.close(receipt, HERE, f, input_unchecked=True)["agent_exited"]


@pytest.mark.parametrize("without_notice", [False, True])
def test_close_refuses_over_an_unsent_draft(tmp_path, without_notice):
    f = Fake(tmp_path)
    receipt = st.notify(target(f), HERE, f)
    f.screen_ = "❯ half typed"
    with pytest.raises(st.TakeoverRefusal, match="unsent"):
        st.close(receipt, HERE, f, without_notice=without_notice)
    assert f.closed is None
    assert st.close(receipt, HERE, f, without_notice, screen_checked=True)["agent_exited"]


def test_close_without_notice_accepts_the_candidate_itself(tmp_path):
    f = Fake(tmp_path)
    with pytest.raises(st.TakeoverRefusal, match="notice"):
        st.close(target(f), HERE, f)
    assert st.close(target(f), HERE, f, without_notice=True)["agent_exited"]


NOTE = "Session moved. Reply only: Acknowledged."
CODEX = "────\n› {}\n{}  GPT-6 · /w\n  {}? for shortcuts   1 warning"


@pytest.mark.parametrize("after, ok", [
    (BOX.format(f"{NOTE}\n\n  one more thing"), False),       # blank line inside the box
    (BOX.format(f"my draft\n  > {NOTE}"), False),             # an indented line is not the box's start
    (BOX.format(f"{NOTE}\n  ── more"), False),                # nor is an indented rule its end
    (CODEX.format(NOTE, "\n", ""), True),                     # no lower border: known footer
    (CODEX.format(NOTE, "", ""), True),                       # footer directly below
    (CODEX.format(NOTE, "\n  and the footer\n", ""), False),  # no lower border: unknown text
    (CODEX.format(NOTE, "\n  a\n", ""), False),               # nor a short piece of the footer
    (CODEX.format(NOTE, "\n  Codex\n", ""), False),           # nor text from elsewhere on screen
    (f"┌ Input (Enter: send) ──\n│{NOTE[:20]} │\n│{NOTE[20:]}   │\n└────", True),  # borg1
    (f"┌ Input (Enter: send) ──\n│{NOTE} │\n│wait │\n└────", False),
    ("no box here", False),
])
def test_input_box_layouts(after, ok):
    before = CODEX.format("Ask Codex to do anything", "\n", "for agents · ")
    assert st.holds_only(after, NOTE, before) is ok


def test_draft_in_a_framed_box_is_seen_and_a_missing_box_is_not_called_empty():
    assert st.screen_check("┌ Input ──\n│half typed │\n└──")["draft"] == "half typed"
    assert st.screen_check("┌ Input ──\n│ │\n└──")["draft"] == ""
    assert st.screen_check("just some output")["box"] is False
    assert st.screen_check("done\n❯ ")["box"] is True


def test_close_refuses_when_no_input_box_is_visible(tmp_path):
    f = Fake(tmp_path)
    receipt = st.notify(target(f), HERE, f)
    f.screen_ = "just some output"
    with pytest.raises(st.TakeoverRefusal, match="input box"):
        st.close(receipt, HERE, f)


@pytest.mark.parametrize("draft", ["\n  unsent draft", "my draft text\n  >", "\n\n  > quoted"])
def test_every_line_of_the_input_box_counts_as_a_draft(draft):
    assert st.screen_check(BOX.format(draft))["draft"]
    assert st.screen_check(BOX.format(""))["draft"] == ""
