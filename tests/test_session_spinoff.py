"""Tests for the session-spinoff helper (plugins/session/skills/session-spinoff/scripts/spinoff-plan).

Run: uv run pytest tests/test_session_spinoff.py -q
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "plugins" / "session" / "skills" / "session-spinoff" / "scripts" / "spinoff-plan"


def load_module():
    loader = importlib.machinery.SourceFileLoader("spinoff_plan", str(SCRIPT))
    spec = importlib.util.spec_from_loader("spinoff_plan", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


sp = load_module()


# ── P66-TS01: argument gate ──────────────────────────────────────────────


@pytest.mark.parametrize(
    "argv, expected",
    [
        ([], {"idea": "", "placement": "ask", "session": None, "name": None,
              "repo": None, "agent": None, "dry_run": False}),
        (["fix", "the", "worktree", "bug"], {"idea": "fix the worktree bug", "placement": "ask"}),
        (["--new"], {"placement": "new"}),
        (["--session", "flox-cli-prs"], {"placement": "session", "session": "flox-cli-prs"}),
        (["--name", "fix-repo-finder"], {"placement": "new", "name": "fix-repo-finder"}),
        (["--new", "--name", "x"], {"placement": "new", "name": "x"}),
        (["--repo", "shelf", "--codex"], {"repo": "shelf", "agent": "codex"}),
        (["--muse", "idea", "--dry-run"], {"agent": "muse", "idea": "idea", "dry_run": True}),
        (["--claude"], {"agent": "claude"}),
        (["--agy", "fix", "hooks"], {"agent": "agy", "idea": "fix hooks"}),
    ],
)
def test_parse_args_accepts(argv, expected):
    got = sp.parse_args(argv)
    for key, value in expected.items():
        assert got[key] == value, (key, got)


@pytest.mark.parametrize(
    "argv, fragment",
    [
        (["--new", "--session", "s"], "--new"),
        (["--name", "n", "--session", "s"], "--name"),
        (["--claude", "--codex"], "agent"),
        (["--codex", "--codex"], "agent"),
        (["--branch", "b"], "unknown"),
        (["--session"], "needs a value"),
        (["--name"], "needs a value"),
        (["--repo"], "needs a value"),
        (["--session", "--new"], "needs a value"),
    ],
)
def test_parse_args_refuses(argv, fragment):
    with pytest.raises(sp.SpinoffArgError) as exc:
        sp.parse_args(argv)
    assert fragment in str(exc.value)


def test_cli_args_verb_refusal_exits_2():
    proc = subprocess.run([sys.executable, str(SCRIPT), "args", "--", "--new", "--session", "s"],
                          capture_output=True, text=True)
    assert proc.returncode == 2
    assert "--new" in proc.stderr


def test_slugify():
    assert sp.slugify("Fix: repo-finder mis-reports Worktrees!") == "fix-repo-finder-mis-reports-worktrees"
    assert len(sp.slugify("a " * 100, max_len=40)) <= 40
    assert not sp.slugify("a " * 100, max_len=40).endswith("-")


def test_detect_agent():
    assert sp.detect_agent({"foreground": {"argv0": "claude"}}) == "claude"
    assert sp.detect_agent({"foreground": {"argv0": "/opt/homebrew/bin/codex"}}) == "codex"
    assert sp.detect_agent({"foreground": {"argv0": "muse"}}) == "muse"
    assert sp.detect_agent({"foreground": {"argv0": "/opt/local/bin/agy"}}) == "agy"
    assert sp.detect_agent({"foreground": {"argv0": "zsh"}}) is None
    assert sp.detect_agent({}) is None


# ── P66-TS02: classification (tiers from facts; the LLM orders within a tier) ──

TARGET = "/code/shelf/.git"


def tab(cwd, repo_dir, agent=None):
    return {"cwd": cwd, "repo_dir": repo_dir, "agent": agent}


def session(sid, label, tabs):
    return {"session_id": sid, "label": label,
            "windows": [{"window_id": f"w-{sid}", "label": "t", "tabs": tabs}]}


def test_classify_repo_match_is_tier_1():
    sessions = [
        session("s1", "hailwire-design", [tab("/code/hailwire", "/code/hailwire/.git", "claude")]),
        session("s2", "shelf-tags", [tab("/code/shelf-wt", TARGET, "codex")]),
        session("s3", "misc", []),
    ]
    out = sp.classify_sessions(sessions, TARGET)
    assert [s["session_id"] for s in out] == ["s2", "s1", "s3"]
    assert [s["tier"] for s in out] == [1, 2, 2]
    assert out[0]["repo_tabs"] == 1
    assert out[0]["agents"] == ["codex"]
    assert "1 tab in this repo" in out[0]["facts"]


def test_classify_more_repo_tabs_first_within_tier_1():
    sessions = [
        session("s1", "a", [tab("/x", TARGET)]),
        {"session_id": "s2", "label": "b", "windows": [
            {"window_id": "w1", "tabs": [tab("/x", TARGET)]},
            {"window_id": "w2", "tabs": [tab("/y", TARGET)]},
        ]},
    ]
    out = sp.classify_sessions(sessions, TARGET)
    assert [s["session_id"] for s in out] == ["s2", "s1"]
    assert "2 tabs in this repo" in out[0]["facts"]


def test_classify_keeps_rex_order_in_tier_2_and_every_session():
    sessions = [session(f"s{i}", f"l{i}", []) for i in range(5)]
    out = sp.classify_sessions(sessions, TARGET)
    assert [s["session_id"] for s in out] == [f"s{i}" for i in range(5)]
    assert all(s["tier"] == 2 for s in out)


# ── P66-TS03: command builder ────────────────────────────────────────────

BASE_PLAN = {
    "repo": "/code/shelf",
    "default_branch": "main",
    "branch": "feat/shelf-tags",
    "worktree": "/code/shelf-shelf-tags",
    "agent": "codex",
    "brief": "Add tags to shelf.\nDone when: tags round-trip.",
    "tab_label": "shelf-tags",
    "client": "client:abc",
}


def assert_shell_wrapped(launch, agent_argv):
    """The agent runs inside a login shell that becomes an interactive prompt when it exits."""
    assert "--shell=none" in launch[:launch.index("--")]
    shell, flag, script, arg0, *rest = launch[launch.index("--") + 1:]
    assert (flag, script, arg0) == ("-ilc", sp.SHELL_FALLBACK, shell)
    assert rest == agent_argv


def test_commands_new_session():
    plan = {**BASE_PLAN, "placement": "new", "name": "shelf-tags"}
    cmds = sp.build_commands(plan)
    assert cmds["worktree"][:4] == ["git", "-C", "/code/shelf", "fetch"]
    assert cmds["worktree_add"] == ["git", "-C", "/code/shelf", "worktree", "add", "-b",
                                    "feat/shelf-tags", "/code/shelf-shelf-tags", "origin/main"]
    launch = cmds["launch"]
    assert launch[:3] == ["rex", "new", "shelf-tags"]
    assert launch[launch.index("-c") + 1] == "/code/shelf-shelf-tags"
    assert_shell_wrapped(launch, ["codex", BASE_PLAN["brief"]])
    assert "--json" in launch


def test_commands_existing_session():
    plan = {**BASE_PLAN, "placement": "session", "session": "session:xyz"}
    launch = sp.build_commands(plan)["launch"]
    assert launch[:5] == ["rex", "window", "new", "-s", "session:xyz"]
    assert launch[5] == "shelf-tags"
    assert_shell_wrapped(launch, ["codex", BASE_PLAN["brief"]])


def test_commands_agy_uses_interactive_prompt_flag():
    plan = {**BASE_PLAN, "agent": "agy", "placement": "new", "name": "shelf-tags"}
    launch = sp.build_commands(plan)["launch"]
    assert_shell_wrapped(launch, ["agy", "-i", BASE_PLAN["brief"]])


def test_jump_command():
    jump = sp.jump_command("client:abc", "session:xyz", "window:123")
    assert jump == ["rex", "-C", "client:abc", "do", "session.select",
                    "session_id=session:xyz", "window_id=window:123"]


def test_cli_commands_verb_is_pure(tmp_path):
    """`commands` only prints; it never runs git or rex (what --dry-run relies on)."""
    plan = {**BASE_PLAN, "placement": "new", "name": "shelf-tags", "repo": str(tmp_path)}
    proc = subprocess.run([sys.executable, str(SCRIPT), "commands"], input=json.dumps(plan),
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    assert out["launch"][:2] == ["rex", "new"]
    assert "shell" in out and "rex new" in out["shell"]["launch"]
    assert list(tmp_path.iterdir()) == []


# ── review fixes (skill-reviewer, 2026-11-13) ────────────────────────────


def test_default_branch_with_origin_prefix_is_stripped():
    plan = {**BASE_PLAN, "placement": "new", "name": "n", "default_branch": "origin/main"}
    assert sp.build_commands(plan)["worktree_add"][-1] == "origin/main"


def test_relative_worktree_resolves_against_repo():
    plan = {**BASE_PLAN, "placement": "new", "name": "n", "worktree": "../shelf-tags"}
    cmds = sp.build_commands(plan)
    assert cmds["worktree_add"][-2] == "/code/shelf-tags"
    assert cmds["launch"][cmds["launch"].index("-c") + 1] == "/code/shelf-tags"


@pytest.mark.parametrize("drop", ["name", "repo", "agent", "branch"])
def test_commands_missing_key_exits_2(drop):
    plan = {**BASE_PLAN, "placement": "new", "name": "n"}
    del plan[drop]
    proc = subprocess.run([sys.executable, str(SCRIPT), "commands"], input=json.dumps(plan),
                          capture_output=True, text=True)
    assert proc.returncode == 2 and drop in proc.stderr


def test_session_placement_needs_session():
    plan = {**BASE_PLAN, "placement": "session"}
    with pytest.raises(sp.SpinoffArgError):
        sp.build_commands(plan)


def test_brief_file_carries_multiline_quoted_text(tmp_path):
    brief = 'Fix "worktree" detection.\nError: can\'t parse {"kind": 1}\n'
    f = tmp_path / "brief.md"
    f.write_text(brief)
    plan = {k: v for k, v in BASE_PLAN.items() if k != "brief"}
    plan.update(placement="new", name="n")
    proc = subprocess.run([sys.executable, str(SCRIPT), "commands", "--brief-file", str(f)],
                          input=json.dumps(plan), capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    launch = json.loads(proc.stdout)["launch"]
    assert launch[-1] == brief


def test_commands_bad_json_exits_2():
    proc = subprocess.run([sys.executable, str(SCRIPT), "commands"], input="{not json",
                          capture_output=True, text=True)
    assert proc.returncode == 2


# ── smoke-test finding: idea text that mentions flags ────────────────────


def test_unknown_dashword_inside_idea_is_idea_text():
    got = sp.parse_args(["--new", "--claude", "add", "a", "--version", "flag", "--dry-run"])
    assert got["idea"] == "add a --version flag"
    assert got["dry_run"] is True and got["placement"] == "new"


def test_unknown_flag_before_idea_is_still_refused():
    with pytest.raises(sp.SpinoffArgError):
        sp.parse_args(["--verbose", "fix", "it"])


def test_bare_double_dash_ends_flags():
    got = sp.parse_args(["--codex", "--", "document", "--new", "and", "--session"])
    assert got["agent"] == "codex"
    assert got["placement"] == "ask"
    assert got["idea"] == "document --new and --session"


def test_cli_args_verb_keeps_inner_double_dash():
    proc = subprocess.run([sys.executable, str(SCRIPT), "args", "--", "--muse", "--", "x", "--new"],
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    assert out["idea"] == "x --new" and out["agent"] == "muse"


# ── P66-TS06: directories (session dirs shown, launch dir chosen and verified) ──


def test_classify_lists_each_sessions_dirs_once():
    sessions = [session("s1", "a", [tab("/code/shelf", TARGET), tab("/code/shelf", TARGET),
                                    tab("/code/other", "/code/other/.git"), tab(None, None)])]
    out = sp.classify_sessions(sessions, TARGET)
    assert out[0]["dirs"] == ["/code/shelf", "/code/other"]


def test_launch_dir_defaults_to_worktree():
    plan = {**BASE_PLAN, "placement": "new", "name": "n"}
    launch = sp.build_commands(plan)["launch"]
    assert launch[launch.index("-c") + 1] == "/code/shelf-shelf-tags"


@pytest.mark.parametrize("launch_dir, expected", [
    ("packages/api", "/code/shelf-shelf-tags/packages/api"),   # subdir, relative to the worktree
    ("/code", "/code"),                                          # parent, for multi-repo ideas
])
def test_launch_dir_subdir_or_parent(launch_dir, expected):
    plan = {**BASE_PLAN, "placement": "new", "name": "n", "launch_dir": launch_dir}
    cmds = sp.build_commands(plan)
    assert cmds["launch"][cmds["launch"].index("-c") + 1] == expected
    assert cmds["launch_dir"] == expected


def test_launch_dir_outside_worktree_line_is_refused():
    plan = {**BASE_PLAN, "placement": "new", "name": "n", "launch_dir": "/elsewhere/repo"}
    with pytest.raises(sp.SpinoffArgError) as exc:
        sp.build_commands(plan)
    assert "launch_dir" in str(exc.value)


def test_check_launch_matches_cwd_and_agent():
    proc = {"foreground": {"argv0": "codex", "cwd": "/code/shelf-shelf-tags"}}
    got = sp.check_launch(proc, "/code/shelf-shelf-tags", "codex")
    assert got == {"ok": True, "cwd": "/code/shelf-shelf-tags", "agent": "codex",
                   "cwd_ok": True, "agent_ok": True}


def test_check_launch_flags_wrong_dir_and_agent():
    proc = {"foreground": {"argv0": "zsh", "cwd": "/tmp/x"}}
    got = sp.check_launch(proc, "/code/shelf-shelf-tags", "codex")
    assert got["ok"] is False and got["cwd_ok"] is False and got["agent_ok"] is False


# ── P73-TS07: Muse's launcher execs muse-bin-<version>, so that is the foreground argv0 ──


def test_detect_agent_recognises_the_versioned_muse_binary():
    proc = {"foreground": {"argv0": "/opt/tools/bin/muse-bin-1.4.20-R8619.1"}}
    assert sp.detect_agent(proc) == "muse"


def test_check_launch_accepts_a_muse_launch():
    proc = {"foreground": {"argv0": "/opt/tools/bin/muse-bin-1.4.20-R8619.1",
                           "cwd": "/code/shelf-shelf-tags"}}
    got = sp.check_launch(proc, "/code/shelf-shelf-tags", "muse")
    assert got["ok"] is True and got["agent"] == "muse" and got["agent_ok"] is True


# ── P66-TS07: transcript evidence + label fact (sessions started in a parent dir) ──


def fake_root_of(path):
    if path.startswith("/code/shelf"):          # /code/shelf and /code/shelf-wt are one repo
        return TARGET
    if path.startswith("/code/other"):
        return "/code/other/.git"
    return None


def test_repo_hits_collapses_worktrees_and_ignores_non_repo_paths():
    text = ('{"file_path": "/code/shelf/a.py"} git -C /code/shelf-wt status '
            '"/code/other/x" /code/shelf/b.py /nowhere/z')
    hits = sp.repo_hits(text, "/code", fake_root_of)
    assert hits == {TARGET: 3, "/code/other/.git": 1}


def test_transcript_hits_put_a_parent_started_tab_in_tier_1():
    s = session("s1", "rslpb-p02-merge", [{**tab("/code", None, "claude"), "touched": {TARGET: 5}}])
    out = sp.classify_sessions([s], TARGET)
    assert out[0]["tier"] == 1
    assert "agent touched this repo 5× recently" in out[0]["facts"]


def test_transcript_hits_below_threshold_stay_tier_2_but_are_shown():
    s = session("s1", "x", [{**tab("/code", None, "claude"), "touched": {TARGET: 2}}])
    out = sp.classify_sessions([s], TARGET)
    assert out[0]["tier"] == 2
    assert "agent touched this repo 2× recently" in out[0]["facts"]


def test_tier_1_orders_started_in_repo_then_hits():
    started = session("a", "a", [tab("/code/shelf", TARGET)])
    busy = session("b", "b", [{**tab("/code", None, "codex"), "touched": {TARGET: 40}}])
    light = session("c", "c", [{**tab("/code", None, "codex"), "touched": {TARGET: 4}}])
    out = sp.classify_sessions([light, busy, started], TARGET)
    assert [s["session_id"] for s in out] == ["a", "b", "c"]


@pytest.mark.parametrize("label, repo, expected", [
    ("review-shelf-p27", "shelf", True),
    ("shelf", "shelf", True),
    ("bookshelf-ideas", "shelf", False),
    ("T8-muse-lost-sessions", "lost-sessions", True),
    ("lost-and-found-sessions", "lost-sessions", False),
    ("anything", "", False),
])
def test_label_names_repo(label, repo, expected):
    assert sp.label_names_repo(label, repo) is expected


def test_label_fact_never_sets_the_tier():
    out = sp.classify_sessions([session("s1", "review-shelf-p27", [])], TARGET)
    assert out[0]["tier"] == 2
    assert "label names this repo" in out[0]["facts"]


# ── PR #103 review (CodeRabbit) ──────────────────────────────────────────


def test_repo_tabs_counts_windows_not_panes():
    s = {"session_id": "s1", "label": "x", "windows": [
        {"window_id": "w1", "tabs": [tab("/code/shelf", TARGET)] * 4},   # one tab split into 4 panes
        {"window_id": "w2", "tabs": [tab("/code/shelf", TARGET)]},
    ]}
    out = sp.classify_sessions([s], TARGET)
    assert out[0]["repo_tabs"] == 2
    assert "2 tabs in this repo" in out[0]["facts"]


def test_existing_session_launch_keeps_focus():
    plan = {**BASE_PLAN, "placement": "session", "session": "session:xyz"}
    assert "--focus=false" in sp.build_commands(plan)["launch"]


def test_snapshot_refuses_when_rex_listing_fails(monkeypatch):
    monkeypatch.setattr(sp, "git_common_dir", lambda path: TARGET)
    monkeypatch.setattr(sp, "_run_json", lambda argv: None)
    with pytest.raises(sp.SpinoffArgError) as exc:
        sp.snapshot("/code/shelf")
    assert "rex ls" in str(exc.value)


# ── P72: the tab falls back to a shell prompt when the agent exits ───────


def test_launch_uses_login_shell(monkeypatch):
    monkeypatch.setenv("SHELL", "/opt/homebrew/bin/bash")
    launch = sp.build_commands({**BASE_PLAN, "placement": "new", "name": "n"})["launch"]
    assert launch[launch.index("--") + 1] == "/opt/homebrew/bin/bash"
    monkeypatch.delenv("SHELL")
    launch = sp.build_commands({**BASE_PLAN, "placement": "new", "name": "n"})["launch"]
    assert launch[launch.index("--") + 1] == "/bin/zsh"


# ── P73-TS08: a non-Bourne $SHELL (fish, tcsh) rejects the wrapper, so it never receives it ──


@pytest.mark.parametrize(
    "env_shell, expected",
    [("/bin/zsh", "/bin/zsh"), ("/opt/homebrew/bin/bash", "/opt/homebrew/bin/bash"),
     ("/bin/sh", "/bin/sh"), ("/bin/dash", "/bin/dash"), ("/bin/ksh", "/bin/ksh"),
     ("/opt/homebrew/bin/fish", "/bin/zsh"), ("/bin/tcsh", "/bin/zsh"),
     ("/usr/local/bin/nu", "/bin/zsh"), ("", "/bin/zsh"), (None, "/bin/zsh")],
)
def test_launch_shell_is_bourne_family_or_zsh(env_shell, expected):
    assert sp.launch_shell(env_shell) == expected


def test_launch_never_hands_the_wrapper_to_a_non_bourne_shell(monkeypatch):
    monkeypatch.setenv("SHELL", "/opt/homebrew/bin/fish")
    launch = sp.build_commands({**BASE_PLAN, "placement": "new", "name": "n"})["launch"]
    assert_shell_wrapped(launch, [BASE_PLAN["agent"], BASE_PLAN["brief"]])
    assert launch[launch.index("--") + 1] == "/bin/zsh"
    assert not any("fish" in part for part in launch)


def test_shell_fallback_runs_agent_verbatim_then_execs_shell(tmp_path):
    """After the agent exits, the wrapper execs "$0" -il, the shell that becomes the prompt."""
    record = tmp_path / "shell-args"
    fake_shell = tmp_path / "fake-shell"
    fake_shell.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > "{record}"\n')
    fake_shell.chmod(0o755)
    brief = 'line one\n"quoted" $HOME `x` \'single\''
    proc = subprocess.run(["/bin/sh", "-c", sp.SHELL_FALLBACK + "; echo NOT-REACHED", str(fake_shell),
                           "printf", "%s", brief],
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == brief  # agent argv verbatim; exec replaced the wrapper, so nothing after ran
    assert record.read_text().splitlines() == ["-il"]


# ── P76: Rex kickoff monitoring and --monitor-only flag ──────────────────


def test_parse_args_monitor_only_flag():
    assert sp.parse_args([])["monitor_only"] is False
    got = sp.parse_args(["--new", "--claude", "--monitor-only", "fix", "flaky", "tests"])
    assert got["monitor_only"] is True
    assert got["placement"] == "new"
    assert got["agent"] == "claude"
    assert got["idea"] == "fix flaky tests"
    # Bare -- stops flag parsing, so --monitor-only after -- stays part of idea text.
    escaped = sp.parse_args(["--agy", "--", "document", "--monitor-only"])
    assert escaped["monitor_only"] is False
    assert escaped["idea"] == "document --monitor-only"


@pytest.mark.parametrize(
    "screen",
    [
        # Claude Code workspace trust dialog (also contains "Yes, proceed" and "Esc to cancel")
        "Quick safety check: Is this a project you created or one you trust?\n"
        "Do you trust the files in this folder?\n"
        "❯ 1. Yes, proceed\n"
        "  2. No, exit\n"
        "Esc to cancel",
        # Codex directory trust dialog
        "Do you trust the contents of this directory?\n"
        "Working with untrusted contents can be risky.\n"
        "> 1. Yes, continue\n"
        "  2. No, quit",
        # Muse workspace trust prompt
        "Workspace trust required to load its skills and rules.\n"
        "Trust this workspace? [y/N]",
        # Antigravity (agy) folder trust / MCP trust prompt
        "Trust this folder before running tools?\n"
        "1. Yes, I trust this folder\n"
        "2. No",
        "New MCP server found in .mcp.json\n"
        "Enable this MCP server for this session?",
    ],
)
def test_classify_screen_detects_trust_blockers_across_agents(screen):
    got = sp.classify_screen(screen)
    assert got["blocker_kind"] == "trust"
    assert got["matched_lines"]


@pytest.mark.parametrize(
    "screen",
    [
        # Claude Code tool permission prompt
        "Bash command: uv run pytest -q\n"
        "Do you want to proceed?\n"
        "❯ 1. Yes\n"
        "  2. Yes, and don't ask again for uv run pytest\n"
        "  3. No",
        # Codex exec approval prompt
        "Would you like to run the following command?\n"
        "  git status\n"
        "Press enter to confirm or esc to cancel",
        # Muse tool approval prompt
        "Tool approval required for bash:\n"
        "  1. Approve once\n"
        "  2. Always allow",
        # Antigravity (agy) tool permission prompt
        "Permission required: run_command\n"
        "Allow this tool? [y/N]",
    ],
)
def test_classify_screen_detects_permission_blockers_across_agents(screen):
    got = sp.classify_screen(screen)
    assert got["blocker_kind"] == "permission"
    assert got["matched_lines"]


@pytest.mark.parametrize(
    "screen",
    [
        "Error: Authentication failed. Please sign in to continue.",
        "Error: Missing API key in environment",
        "zsh: command not found: codex",
        "API error: rate limit exceeded",
    ],
)
def test_classify_screen_detects_auth_or_startup_errors(screen):
    got = sp.classify_screen(screen)
    assert got["blocker_kind"] == "auth_or_error"
    assert got["matched_lines"]


def test_classify_screen_ignores_normal_output_and_stale_scrollback():
    normal = "\n".join([
        "Reading plugins/session/skills/session-spinoff/SKILL.md...",
        "Running uv run pytest tests/test_session_spinoff.py -q",
        "42 passed in 0.81s",
        "Editing README.md to describe kickoff monitoring.",
    ])
    assert sp.classify_screen(normal) == {"blocker_kind": None, "matched_lines": []}

    # An earlier trust prompt scrolled above PROMPT_WINDOW_LINES should not re-trigger.
    stale = "Do you trust the files in this folder?\n" + "\n".join(
        f"Working line {i}: applying patch and running tests" for i in range(sp.PROMPT_WINDOW_LINES + 5)
    )
    assert sp.classify_screen(stale) == {"blocker_kind": None, "matched_lines": []}


def test_classify_screen_honors_ignore_kinds():
    screen = "Do you trust the files in this folder?\nRunning tests now..."
    assert sp.classify_screen(screen, ignore_kinds={"trust"})["blocker_kind"] is None


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def now(self) -> float:
        return self.t

    def sleep(self, dt: float) -> None:
        self.t += max(0.0, dt)


def test_watch_pane_returns_immediately_on_trust_blocker():
    clock = FakeClock()
    proc = {"foreground": {"argv0": "claude", "cwd": "/code/wt"}}
    screen = "Do you trust the files in this folder?\n❯ 1. Yes, proceed"
    got = sp.watch_pane(
        "s1", "b1", "/code/wt", "claude",
        timeout=45, interval=3, idle_threshold=20,
        get_process=lambda: proc, capture_screen=lambda: screen,
        now=clock.now, sleep=clock.sleep,
    )
    assert got["ok"] is False
    assert got["status"] == "blocker_detected"
    assert got["blocker_kind"] == "trust"
    assert got["elapsed_seconds"] == 0.0
    assert "Do you trust" in got["screen_tail"]


def test_watch_pane_detects_later_permission_prompt():
    clock = FakeClock()
    proc = {"foreground": {"argv0": "/opt/tools/bin/muse-bin-1.4.20", "cwd": "/code/wt"}}
    screens = iter([
        "Reading brief...",
        "Inspecting files...",
        "Approval required for shell command\n1. Approve once\n2. Allow for this session",
    ])
    last = ""

    def cap():
        nonlocal last
        last = next(screens, last)
        return last

    got = sp.watch_pane(
        "s1", "b1", "/code/wt", "muse",
        timeout=45, interval=3, idle_threshold=20,
        get_process=lambda: proc, capture_screen=cap,
        now=clock.now, sleep=clock.sleep,
    )
    assert got["ok"] is False
    assert got["status"] == "blocker_detected"
    assert got["blocker_kind"] == "permission"
    assert got["screen_changes"] == 2
    assert got["elapsed_seconds"] == 6.0


def test_watch_pane_active_through_timeout_when_output_keeps_changing():
    clock = FakeClock()
    proc = {"foreground": {"argv0": "/opt/homebrew/bin/codex", "cwd": "/code/wt"}}
    counter = {"n": 0}

    def cap():
        counter["n"] += 1
        return f"Step {counter['n']}: running tests..."

    got = sp.watch_pane(
        "s1", "b1", "/code/wt", "codex",
        timeout=12, interval=3, idle_threshold=20,
        get_process=lambda: proc, capture_screen=cap,
        now=clock.now, sleep=clock.sleep,
    )
    assert got["ok"] is True
    assert got["status"] == "active"
    assert got["screen_changes"] >= 3
    assert got["elapsed_seconds"] == 12.0


def test_watch_pane_returns_idle_when_screen_stops_changing():
    clock = FakeClock()
    proc = {"foreground": {"argv0": "/opt/local/bin/agy", "cwd": "/code/wt"}}
    got = sp.watch_pane(
        "s1", "b1", "/code/wt", "agy",
        timeout=60, interval=3, idle_threshold=10,
        get_process=lambda: proc, capture_screen=lambda: "Done. Waiting for next prompt.",
        now=clock.now, sleep=clock.sleep,
    )
    assert got["ok"] is True
    assert got["status"] == "idle"
    assert got["idle_seconds"] == 10.0


def test_watch_pane_detects_wrong_dir_exit_and_gone():
    clock = FakeClock()
    got_dir = sp.watch_pane(
        "s1", "b1", "/code/wt", "claude",
        timeout=10, interval=3,
        get_process=lambda: {"foreground": {"argv0": "claude", "cwd": "/code/other"}},
        capture_screen=lambda: "starting",
        now=clock.now, sleep=clock.sleep,
    )
    assert got_dir["ok"] is False and got_dir["status"] == "wrong_dir"

    # Exited back to fallback login shell after agent was seen running.
    clock2 = FakeClock()
    procs = iter([
        {"foreground": {"argv0": "claude", "cwd": "/code/wt"}},
        {"foreground": {"argv0": "/bin/zsh", "cwd": "/code/wt"}},
    ])
    got_exit = sp.watch_pane(
        "s1", "b1", "/code/wt", "claude",
        timeout=20, interval=3,
        get_process=lambda: next(procs),
        capture_screen=lambda: "Error: crashed",
        now=clock2.now, sleep=clock2.sleep,
    )
    assert got_exit["ok"] is False and got_exit["status"] == "exited"

    # A transient non-shell child process without last_exit does not falsely report exited.
    clock3 = FakeClock()
    procs3 = iter([
        {"foreground": {"argv0": "claude", "cwd": "/code/wt"}},
        {"foreground": {"argv0": "pytest", "cwd": "/code/wt"}},
        {"foreground": {"argv0": "claude", "cwd": "/code/wt"}},
    ])
    step = {"i": 0}

    def cap3():
        step["i"] += 1
        return f"running {step['i']}"

    got_child = sp.watch_pane(
        "s1", "b1", "/code/wt", "claude",
        timeout=6, interval=3, idle_threshold=20,
        get_process=lambda: next(procs3),
        capture_screen=cap3,
        now=clock3.now, sleep=clock3.sleep,
    )
    assert got_child["ok"] is True and got_child["status"] == "active"

    # Pane closed / gone.
    got_gone = sp.watch_pane(
        "s1", "b1", "/code/wt", "claude",
        get_process=lambda: None, capture_screen=lambda: "",
        now=FakeClock().now, sleep=FakeClock().sleep,
    )
    assert got_gone["ok"] is False and got_gone["status"] == "gone"


def test_watch_pane_starting_timeout_and_bad_args():
    clock = FakeClock()
    got = sp.watch_pane(
        "s1", "b1", "/code/wt", "claude",
        timeout=6, interval=3,
        get_process=lambda: {"foreground": {"argv0": "zsh", "cwd": "/code/wt"}},
        capture_screen=lambda: "loading shell...",
        now=clock.now, sleep=clock.sleep,
    )
    assert got["ok"] is False and got["status"] == "starting"

    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "watch", "--session", "s1", "--block", "b1",
         "--expect-dir", "/code/wt", "--agent", "claude", "--timeout", "-1"],
        capture_output=True, text=True,
    )
    assert proc.returncode == 2
    assert "--timeout" in proc.stderr


# ── P77: optional --yolo (full bypass) and --trust (CLI folder trust) ────


def test_parse_args_yolo_and_trust_flags():
    default = sp.parse_args([])
    assert default["yolo"] is False and default["trust"] is False

    trust_only = sp.parse_args(["--new", "--codex", "--trust", "fix", "flaky", "tests"])
    assert trust_only["yolo"] is False
    assert trust_only["trust"] is True
    assert trust_only["agent"] == "codex"
    assert trust_only["idea"] == "fix flaky tests"

    # --yolo implies --trust.
    yolo = sp.parse_args(["--claude", "--yolo", "rewrite", "parser"])
    assert yolo["yolo"] is True
    assert yolo["trust"] is True
    assert yolo["agent"] == "claude"
    assert yolo["idea"] == "rewrite parser"

    # Passing both --yolo and --trust is valid.
    both = sp.parse_args(["--muse", "--yolo", "--trust", "ship", "it"])
    assert both["yolo"] is True and both["trust"] is True

    # Bare -- stops flag parsing, so --yolo / --trust after -- stay in idea text.
    escaped = sp.parse_args(["--agy", "--", "document", "--yolo", "and", "--trust"])
    assert escaped["yolo"] is False and escaped["trust"] is False
    assert escaped["idea"] == "document --yolo and --trust"


# ── P86: interactive permissions and explicit Standard ──────────────────


def test_skill_dialog_and_plan_agree_on_permission_modes():
    skill = (SCRIPT.parents[1] / "SKILL.md").read_text()
    dialog, commands = skill.split("### 6. ", 1)[1].split("### 7. ", 1)
    questions = [line.split("**")[1] for line in dialog.splitlines() if line.startswith("- **")]
    assert questions == ["Placement", "Agent", "Launch directory", "Permissions"]
    assert "`permission_mode` is `ask`" in dialog
    # A host without a usable dialog must still collect the same answers before planning.
    fallback = " ".join(dialog.split())
    assert "ask the remaining questions in plain text" in fallback
    assert "wait for the user's answers before step 7" in fallback
    choices = [line.split("|") for line in dialog.splitlines() if line.startswith("| **")]
    assert [(row[1].strip(" *"), row[3].strip(" `")) for row in choices] == [
        ("Standard (Recommended)", "standard"), ("Trust workspace", "trust"), ("YOLO", "yolo"),
    ]
    # Copying the example must not forward the false booleans from an unanswered prompt.
    template = json.loads(commands.split("<<'JSON'\n", 1)[1].split("\nJSON", 1)[0])
    assert "permission_mode" in template and "yolo" not in template and "trust" not in template


@pytest.mark.parametrize(
    "flags, mode, yolo, trust",
    [
        ([], "ask", False, False),
        (["--monitor-only", "--dry-run"], "ask", False, False),
        (["--no-yolo"], "standard", False, False),
        (["--trust"], "trust", False, True),
        (["--no-yolo", "--trust"], "trust", False, True),
        (["--trust", "--no-yolo"], "trust", False, True),
        (["--yolo"], "yolo", True, True),
        (["--trust", "--yolo"], "yolo", True, True),
        (["--yolo", "--trust"], "yolo", True, True),
    ],
)
def test_permission_question_is_independent_of_other_choices(flags, mode, yolo, trust):
    got = sp.parse_args(["--session", "existing", "--muse", "fix", *flags, "tests"])
    assert got["idea"] == "fix tests"
    assert got["permission_mode"] == mode
    assert got["yolo"] is yolo and got["trust"] is trust
    assert got["monitor_only"] is ("--monitor-only" in flags)


def test_quoted_permission_flags_after_separator_leave_question_open():
    got = sp.parse_args(["--", "compare", "--no-yolo", "--trust", "--yolo"])
    assert got["idea"] == "compare --no-yolo --trust --yolo"
    assert got["permission_mode"] == "ask"


@pytest.mark.parametrize("flags", [["--yolo", "--no-yolo"], ["--no-yolo", "--trust", "--yolo"]])
def test_conflicting_permission_flags_stop_before_planning(flags):
    proc = subprocess.run([sys.executable, str(SCRIPT), "args", "--", *flags],
                          capture_output=True, text=True)
    assert proc.returncode == 2 and not proc.stdout
    assert "--yolo and --no-yolo conflict" in proc.stderr


@pytest.mark.parametrize("agent", sp.AGENTS)
@pytest.mark.parametrize("flag, mode, yolo, trust", [
    ("--no-yolo", "standard", False, False),
    ("--trust", "trust", False, True),
    ("--yolo", "yolo", True, True),
])
def test_question_and_explicit_flag_use_same_launch(agent, flag, mode, yolo, trust):
    plan = {**BASE_PLAN, "agent": agent, "placement": "new", "name": "n"}
    parsed = sp.parse_args([f"--{agent}", flag])
    assert parsed["permission_mode"] == mode
    answer = sp.build_commands({**plan, "permission_mode": mode})
    legacy = sp.build_commands({**plan, "yolo": yolo, "trust": trust})
    assert answer == legacy
    assert answer["permission_mode"] == mode


@pytest.mark.parametrize("fields", [
    {"permission_mode": "ask"}, {"permission_mode": None}, {"permission_mode": "yes"},
    {"permission_mode": "standard", "yolo": True},
    {"permission_mode": "standard", "trust": True},
    {"permission_mode": "trust", "yolo": True},
    {"permission_mode": "yolo", "yolo": False},
])
def test_commands_refuses_unanswered_or_inconsistent_permissions(fields):
    plan = {**BASE_PLAN, "placement": "new", "name": "n", **fields}
    with pytest.raises(sp.SpinoffArgError, match="permission_mode"):
        sp.build_commands(plan)


@pytest.mark.parametrize(
    "agent, expected_argv, cli_trust_applied",
    [
        ("claude", ["claude", BASE_PLAN["brief"]], False),
        ("codex", ["codex", "-c", 'projects={"/code/shelf-shelf-tags"={trust_level="trusted"}}', BASE_PLAN["brief"]], True),
        ("muse", ["muse", "--trust-workspace", BASE_PLAN["brief"]], True),
        ("agy", ["agy", "--settings", '{"trustedWorkspaces":["/code/shelf-shelf-tags"]}', "-i", BASE_PLAN["brief"]], True),
        ("borg1", ["borg1", "--trust", "-i", BASE_PLAN["brief"]], True),
    ],
)
def test_commands_trust_only_across_all_agents(agent, expected_argv, cli_trust_applied):
    plan = {**BASE_PLAN, "agent": agent, "placement": "new", "name": "n", "trust": True}
    cmds = sp.build_commands(plan)
    assert_shell_wrapped(cmds["launch"], expected_argv)
    assert cmds["yolo"] is False
    assert cmds["trust"] is True
    assert cmds["cli_trust_applied"] is cli_trust_applied
    if agent == "claude":
        assert cmds["cli_trust_note"] and "claude" in cmds["cli_trust_note"].lower()
    else:
        assert cmds["cli_trust_note"] is None


@pytest.mark.parametrize(
    "agent, expected_argv, cli_trust_applied",
    [
        (
            "claude",
            [
                "claude",
                "--dangerously-skip-permissions",
                "--settings",
                '{"sandbox":{"enabled":false}}',
                BASE_PLAN["brief"],
            ],
            False,
        ),
        (
            "codex",
            [
                "codex",
                "--dangerously-bypass-approvals-and-sandbox",
                "-c",
                'projects={"/code/shelf-shelf-tags"={trust_level="trusted"}}',
                BASE_PLAN["brief"],
            ],
            True,
        ),
        ("muse", ["muse", "--yolo", BASE_PLAN["brief"]], True),
        (
            "agy",
            [
                "agy",
                "--dangerously-skip-permissions",
                "--settings",
                '{"trustedWorkspaces":["/code/shelf-shelf-tags"]}',
                "-i",
                BASE_PLAN["brief"],
            ],
            True,
        ),
        ("borg1", ["borg1", "--dangerously-skip-permissions", "-i", BASE_PLAN["brief"]], True),
    ],
)
def test_commands_yolo_full_bypass_and_implied_trust_across_all_agents(
    agent, expected_argv, cli_trust_applied
):
    # Even when plan omits "trust", yolo=True implies trust=True.
    plan = {**BASE_PLAN, "agent": agent, "placement": "new", "name": "n", "yolo": True}
    cmds = sp.build_commands(plan)
    assert_shell_wrapped(cmds["launch"], expected_argv)
    assert cmds["yolo"] is True
    assert cmds["trust"] is True
    assert cmds["cli_trust_applied"] is cli_trust_applied
    if agent == "claude":
        assert cmds["cli_trust_note"]
    else:
        assert cmds["cli_trust_note"] is None


def test_commands_default_omits_yolo_and_trust_flags():
    for agent in sp.AGENTS:
        plan = {**BASE_PLAN, "agent": agent, "placement": "new", "name": "n"}
        cmds = sp.build_commands(plan)
        expected = [agent, "-i", BASE_PLAN["brief"]] if agent in ("agy", "borg1") else [agent, BASE_PLAN["brief"]]
        assert_shell_wrapped(cmds["launch"], expected)
        assert cmds["yolo"] is False
        assert cmds["trust"] is False
        assert cmds["cli_trust_applied"] is False
        assert cmds["cli_trust_note"] is None


def test_borg1_spinoff_args_and_detect_agent():
    parsed = sp.parse_args(["--new", "--borg1", "--yolo", "port", "parser"])
    assert parsed["agent"] == "borg1"
    assert parsed["yolo"] is True and parsed["trust"] is True
    assert parsed["idea"] == "port parser"

    with pytest.raises(sp.SpinoffArgError):
        sp.parse_args(["--borg1", "--claude"])

    assert sp.detect_agent({"foreground": {"argv0": "/home/alex/.cargo/bin/borg1"}}) == "borg1"
    assert sp.detect_agent({"foreground": {"argv0": "borg1"}}) == "borg1"


def test_commands_trust_covers_both_launch_dir_and_worktree_when_different():
    codex_plan = {
        **BASE_PLAN, "agent": "codex", "placement": "new", "name": "n",
        "launch_dir": "packages/api", "trust": True,
    }
    assert_shell_wrapped(
        sp.build_commands(codex_plan)["launch"],
        [
            "codex",
            "-c",
            'projects={"/code/shelf-shelf-tags/packages/api"={trust_level="trusted"},'
            '"/code/shelf-shelf-tags"={trust_level="trusted"}}',
            BASE_PLAN["brief"],
        ],
    )

    agy_plan = {
        **BASE_PLAN, "agent": "agy", "placement": "new", "name": "n",
        "launch_dir": "/code", "yolo": True,
    }
    assert_shell_wrapped(
        sp.build_commands(agy_plan)["launch"],
        [
            "agy",
            "--dangerously-skip-permissions",
            "--settings", '{"trustedWorkspaces":["/code","/code/shelf-shelf-tags"]}',
            "-i", BASE_PLAN["brief"],
        ],
    )


def test_commands_trust_escapes_special_chars_in_paths():
    import tomllib

    path = '/code/🚀/my.repo "v1"\\sub\t\x7f'
    plan = {
        **BASE_PLAN, "agent": "codex", "placement": "new", "name": "n",
        "worktree": path, "trust": True,
    }
    cmds = sp.build_commands(plan)
    override = 'projects={"/code/🚀/my.repo \\"v1\\"\\\\sub\\t\\u007f"={trust_level="trusted"}}'
    assert_shell_wrapped(cmds["launch"], ["codex", "-c", override, BASE_PLAN["brief"]])
    assert "\\ud83d" not in override.lower()
    assert tomllib.loads(override) == {"projects": {path: {"trust_level": "trusted"}}}


@pytest.mark.parametrize("bad_field, bad_val", [("yolo", "false"), ("trust", 1), ("agent", "unknown")])
def test_commands_rejects_invalid_yolo_trust_or_agent(bad_field, bad_val):
    plan = {**BASE_PLAN, "placement": "new", "name": "n", bad_field: bad_val}
    with pytest.raises(sp.SpinoffArgError) as exc:
        sp.build_commands(plan)
    assert bad_field in str(exc.value)


def test_cli_args_and_commands_roundtrip_yolo():
    args_proc = subprocess.run(
        [sys.executable, str(SCRIPT), "args", "--", "--new", "--codex", "--yolo", "fix", "it"],
        capture_output=True, text=True,
    )
    assert args_proc.returncode == 0, args_proc.stderr
    parsed = json.loads(args_proc.stdout)
    assert parsed["yolo"] is True and parsed["trust"] is True

    plan = {**BASE_PLAN, "placement": "new", "name": "n", "yolo": parsed["yolo"], "trust": parsed["trust"]}
    cmd_proc = subprocess.run(
        [sys.executable, str(SCRIPT), "commands"],
        input=json.dumps(plan), capture_output=True, text=True,
    )
    assert cmd_proc.returncode == 0, cmd_proc.stderr
    out = json.loads(cmd_proc.stdout)
    assert "--dangerously-bypass-approvals-and-sandbox" in out["shell"]["launch"]
    assert "trust_level=" in out["shell"]["launch"]
    assert out["cli_trust_applied"] is True


# ── P91: monitoring length ───────────────────────────────────────────────


@pytest.mark.parametrize("argv, mode, seconds", [
    ([], "kickoff", None),
    (["--monitor-only"], "kickoff", None),
    (["--no-monitor"], "none", None),
    (["--monitor-for", "1h"], "duration", 3600),
    (["--monitor-for", "90m", "--monitor-only"], "duration", 5400),
    (["--monitor-for", "45s"], "duration", 45),
    (["--monitor-until-done"], "until_done", None),
    (["--", "document", "--no-monitor"], "kickoff", None),
])
def test_monitor_modes(argv, mode, seconds):
    got = sp.parse_args(argv)
    assert (got["monitor"], got["monitor_seconds"]) == (mode, seconds)


@pytest.mark.parametrize("argv", [
    ["--no-monitor", "--monitor-only"],
    ["--no-monitor", "--monitor-for", "1h"],
    ["--no-monitor", "--monitor-until-done"],
    ["--monitor-for", "1h", "--monitor-until-done"],
    ["--monitor-for"],
    ["--monitor-for", "0m"],
    ["--monitor-for", "60"],
    ["--monitor-for", "soon"],
])
def test_monitor_conflicts_and_bad_durations(argv):
    with pytest.raises(sp.SpinoffArgError):
        sp.parse_args(argv)


def test_every_flag_is_in_the_argument_hint():
    text = (SCRIPT.parent.parent / "SKILL.md").read_text()
    hint = next(line for line in text.splitlines() if line.startswith("argument-hint:"))
    for flag in sp.VALUE_FLAGS + sp.BOOL_FLAGS:
        assert flag in hint, flag


def _watch(screens, since_hash, **kw):
    clock = {"t": 0.0}
    frames = iter(screens)
    last = {"s": ""}

    def capture():
        last["s"] = next(frames, last["s"])
        return last["s"]

    def sleep(s):
        assert s > 0, "the watch must not spin"
        clock["t"] += s
    return sp.watch_pane(
        "s", "b", "/w", "claude", since_hash=since_hash,
        get_process=lambda: {"foreground": {"argv0": "claude", "cwd": "/w"}},
        capture_screen=capture, now=lambda: clock["t"], sleep=sleep,
        **{"timeout": 60, "interval": 1, "idle_threshold": 5, **kw})


def test_watch_does_not_report_an_already_reported_screen_again():
    blocked = "Do you want to proceed?"
    first = _watch([blocked], None)
    assert first["status"] == "blocker_detected"
    again = _watch([blocked], first["screen_hash"])
    assert again["status"] == "active" and again["elapsed_seconds"] >= 60
    moved = _watch([blocked, blocked, "Do you want to delete it?"], first["screen_hash"])
    assert moved["status"] == "blocker_detected" and moved["elapsed_seconds"] < 60


def test_watch_reports_a_blocker_that_returns_after_the_screen_changed():
    blocked = "Do you want to proceed?"
    first = _watch([blocked], None)
    again = _watch([blocked, "working", blocked], first["screen_hash"])
    assert again["status"] == "blocker_detected"


def test_a_failed_capture_is_not_a_screen_change():
    blocked = "Do you want to proceed?"
    first = _watch([blocked], None)
    got = _watch([blocked, None, blocked], first["screen_hash"])
    assert got["status"] == "active" and got["screen_changes"] == 0


def test_repeated_failed_captures_are_reported_as_unreadable_not_idle():
    got = _watch([None], None)
    assert got["status"] == "unreadable" and got["ok"] is False
    assert got["elapsed_seconds"] == 5 and got["idle_seconds"] == 0
    assert got["screen_tail"] == "" and got["screen_hash"] is None


def test_an_unreadable_screen_returns_the_last_one_that_was_read():
    got = _watch(["working", None], None)
    assert got["status"] == "unreadable"
    assert got["screen_tail"] == "working" and got["screen_hash"]
    assert got["idle_seconds"] == 0  # nothing was seen after the first look


def test_an_already_reported_screen_does_not_hide_an_unreadable_one():
    first = _watch(["Do you want to proceed?"], None)
    got = _watch(["Do you want to proceed?", None], first["screen_hash"])
    assert got["status"] == "unreadable"


def test_occasional_failed_captures_do_not_reset_the_idle_clock():
    got = _watch(["done", None, "done", None, "done", None, "done"], None)
    assert got["status"] == "idle"
    assert got["idle_seconds"] == 6 and got["screen_changes"] == 0  # second 5 was unreadable


def test_a_capture_that_recovers_is_not_unreadable():
    got = _watch([None, None, "Do you want to proceed?"], None)
    assert got["status"] == "blocker_detected"


def test_a_blank_screen_is_readable():
    got = _watch([""], None)
    assert got["status"] == "idle"


@pytest.mark.parametrize(("failed_at_the_end", "status"), [(1, "active"), (2, "unreadable")])
def test_only_repeated_failures_at_the_end_of_a_cycle_are_unreadable(failed_at_the_end, status):
    frames = ["working"] * (61 - failed_at_the_end) + [None] * failed_at_the_end
    got = _watch(frames, None, idle_threshold=0)
    assert got["elapsed_seconds"] == 60 and got["status"] == status
    assert got["screen_tail"] == "working"


def test_a_single_look_that_fails_is_unreadable():
    assert _watch([None], None, timeout=0)["status"] == "unreadable"


def test_the_real_capture_command_failing_is_unreadable(monkeypatch):
    clock = {"t": 0.0}
    monkeypatch.setattr(sp.subprocess, "run", lambda argv, **kw: subprocess.CompletedProcess(argv, 1, "", "no"))
    got = sp.watch_pane(
        "s", "b", "/w", "claude", timeout=60, interval=1, idle_threshold=5,
        get_process=lambda: {"foreground": {"argv0": "claude", "cwd": "/w"}},
        now=lambda: clock["t"], sleep=lambda s: clock.update(t=clock["t"] + max(s, 0.01)))
    assert got["status"] == "unreadable"
