"""`execution.pre_command`: a command that runs in the worker's shell before its agent (P87)."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from test_session_chain import CHAIN_CTL, _make_verdict_header, base_spec, chain_ctl, clean_env, make_base_shims, make_repo_with_origin, run_cli
from test_session_chain_sturdiness import Chain

SECRET = "s3cret-value-never-stored"


def run_wrapper(tmp_path: Path, command: str, *agent: str, shell: str = "/bin/bash", env: dict[str, str] | None = None, release: bool = True):
    """Run the real wrapper as Rex would, printing instead of leaving a shell open."""
    cdir, ev, wt = tmp_path / "cdir", tmp_path / "ev", tmp_path / "wt"
    for d in (cdir, ev, wt):
        d.mkdir(exist_ok=True)
    (ev / ("release" if release else "abort")).write_text("x")
    argv = chain_ctl.worker_shell_cmd(shell, cdir, ev / "release", ev / "abort", ev / "exited", list(agent), pre_command=command)
    argv[2] = argv[2].replace('exec "$0" -il', 'printf "after=%s wrapper=%s\\n" "${DEMO_KEY:-none}" "$$"')
    base = {"HOME": str(tmp_path), "PATH": os.environ["PATH"], "TERM": "dumb"}
    res = subprocess.run(argv, cwd=wt, env={**base, **(env or {})}, capture_output=True, text=True, timeout=30)
    return res, ev


def show(expr: str) -> list[str]:
    return [sys.executable, "-c", f"import os,sys; print('agent', {expr})"]


# ── 1. the wrapper ───────────────────────────────────────────────────────


def test_agent_sees_the_variables_and_the_shell_left_behind_does_not(tmp_path: Path):
    res, ev = run_wrapper(tmp_path, f"export DEMO_KEY={SECRET}; echo {SECRET}; echo {SECRET} >&2", *show("os.environ['DEMO_KEY'][:3]"))
    assert "agent s3c" in res.stdout and "after=none" in res.stdout
    assert SECRET not in res.stdout + res.stderr
    assert (ev / "exited").read_text().strip() == "0"
    assert json.loads((ev / "pre-command-env.json").read_text()) == ["DEMO_KEY"]
    assert (ev / "pre-command-env.json").stat().st_mode & 0o777 == 0o600
    assert not (ev / "pre-command-failed").exists()
    assert all(SECRET not in p.read_text() for p in ev.iterdir())


def test_overwritten_and_multi_line_variables_are_recorded_by_name(tmp_path: Path):
    _, ev = run_wrapper(tmp_path, "export OLD=new; export MULTI='a\nFAKE=b'; export PATH=\"$PATH:/x\"", *show("1"), env={"OLD": "old", "SAME": "1"})
    assert json.loads((ev / "pre-command-env.json").read_text()) == ["MULTI", "OLD"]


@pytest.mark.parametrize(("command", "code"), [("false", 1), ("exit 7", 7), ("exit 0", 0), ("no-such-command-here", 127)])
def test_a_failing_command_never_starts_the_agent(tmp_path: Path, command: str, code: int):
    res, ev = run_wrapper(tmp_path, command, *show("'STARTED'"))
    assert "STARTED" not in res.stdout and "pre_command failed" in res.stdout and f"exit {code}" in res.stdout
    assert (ev / "exited").read_text().strip() == str(code) and (ev / "pre-command-failed").exists()


def test_the_agent_keeps_its_folder_arguments_and_exit_code(tmp_path: Path):
    res, ev = run_wrapper(tmp_path, "cd /; set -- changed", sys.executable, "-c", "import os,sys; print(os.getcwd(), sys.argv[1:]); sys.exit(5)", "a b", "$HOME")
    assert os.path.realpath(tmp_path / "wt") in res.stdout and "['a b', '$HOME']" in res.stdout
    assert (ev / "exited").read_text().strip() == "5" and not (ev / "pre-command-failed").exists()


def test_a_sourced_file_does_not_see_the_agents_arguments(tmp_path: Path):
    (tmp_path / "setup.sh").write_text('export SEEN="$#"\n')
    res, _ = run_wrapper(tmp_path, f". '{tmp_path}/setup.sh'", *show("os.environ['SEEN']"))
    assert "agent 0" in res.stdout


SHELLS = [s for s in ("/bin/bash", "/bin/zsh", "/bin/sh") if os.access(s, os.X_OK)]


@pytest.mark.parametrize("shell", SHELLS)
def test_the_agent_replaces_the_subshell(tmp_path: Path, shell: str):
    """Rex reports the leader of the foreground process group. A shell there reads as an agent that has already exited."""
    res, _ = run_wrapper(tmp_path, "true", *show("os.getppid()"), shell=shell)
    wrapper_pid = int(re.search(r"wrapper=(\d+)", res.stdout).group(1))
    assert f"agent {wrapper_pid}\n" in res.stdout


@pytest.mark.parametrize("shell", SHELLS)
def test_output_of_an_exit_handler_stays_hidden(tmp_path: Path, shell: str):
    res, _ = run_wrapper(tmp_path, f"trap 'echo {SECRET}' EXIT", *show("sys.stdin.read()"), shell=shell)
    assert "agent" in res.stdout and SECRET not in res.stdout + res.stderr
    res, _ = run_wrapper(tmp_path, f"trap 'echo {SECRET}' EXIT; exit 4", *show("1"), shell=shell)
    assert "exit 4" in res.stdout and SECRET not in res.stdout + res.stderr


@pytest.mark.parametrize("shell", [s for s in SHELLS if s != "/bin/sh"])
def test_declared_exports_reach_the_agent(tmp_path: Path, shell: str):
    res, ev = run_wrapper(tmp_path, "typeset -x DEMO_KEY=$(printf new)", *show("os.environ['DEMO_KEY']"), shell=shell, env={"DEMO_KEY": "old"})
    assert "agent new" in res.stdout and json.loads((ev / "pre-command-env.json").read_text()) == ["DEMO_KEY"]


@pytest.mark.parametrize(("shell", "rc"), [("/bin/bash", ".bash_profile"), ("/bin/zsh", ".zshrc")])
def test_a_shell_that_stops_on_errors_still_reports_the_failure(tmp_path: Path, shell: str, rc: str):
    if shell not in SHELLS:
        pytest.skip(f"{shell} is not installed")
    (tmp_path / rc).write_text("set -e\n")
    res, ev = run_wrapper(tmp_path, "exit 7", *show("1"), shell=shell, env={"ZDOTDIR": str(tmp_path)})
    assert "pre_command failed (exit 7)" in res.stdout and (ev / "exited").read_text().strip() == "7"


def test_an_aborted_launch_never_runs_the_command(tmp_path: Path):
    run_wrapper(tmp_path, f"touch '{tmp_path}/ran'", *show("1"), release=False)
    assert not (tmp_path / "ran").exists()


@pytest.mark.parametrize(("shell", "rc"), [("zsh", ".zshrc"), ("bash", ".bash_profile")])
def test_shell_aliases_work(tmp_path: Path, shell: str, rc: str):
    path = shutil.which(shell)
    if path is None:
        pytest.skip(f"{shell} is not installed")
    (tmp_path / rc).write_text("alias loadkeys='export DEMO_KEY=ok'\n")
    res, _ = run_wrapper(tmp_path, "loadkeys", *show("os.environ['DEMO_KEY']"), shell=path, env={"ZDOTDIR": str(tmp_path)})
    assert "agent ok" in res.stdout, (res.stdout, res.stderr)


def test_without_a_command_the_launch_is_unchanged(tmp_path: Path):
    argv = chain_ctl.worker_shell_cmd("/bin/sh", tmp_path, tmp_path / "r", tmp_path / "a", tmp_path / "e", ["agy", "-i", "x"], pre_command=None)
    assert argv == ["/bin/sh", "-ilc", chain_ctl.CHAIN_SHELL_WRAPPER, "/bin/sh", str(tmp_path), str(tmp_path / "r"), str(tmp_path / "a"), str(tmp_path / "e"), "agy", "-i", "x"]


def test_a_reference_to_a_secret_is_not_a_secret():
    assert chain_ctl.validate_pre_command(" export API_KEY=$(op read op://x/y) ") == "export API_KEY=$(op read op://x/y)"


# ── 2. init: authorisation, validation, trial run ────────────────────────


class Init:
    def __init__(self, tmp_path: Path) -> None:
        self.tmp, self.dir = tmp_path, tmp_path / "chain"
        self.repo, _ = make_repo_with_origin(tmp_path)
        bin_dir, _ = make_base_shims(tmp_path)
        self.env = clean_env(tmp_path, bin_dir=bin_dir)

    def __call__(self, *args: str, execution: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
        spec = base_spec(self.repo, self.tmp / "wt")
        spec["execution"] = {**spec.get("execution", {}), **(execution or {})}
        code, out, _ = run_cli(["init", "--spec", "-", "--dir", str(self.dir), *args], env=self.env, stdin_text=json.dumps(spec))
        return code, out


def error_code(out: dict[str, Any]) -> str:
    err = out["error"]
    return err["code"] if isinstance(err, dict) else out.get("code", err)


def test_init_needs_the_flag_and_stores_the_command(tmp_path: Path):
    init = Init(tmp_path)
    for flags in ((), ("--pre-command", "something else")):
        code, out = init(*flags, execution={"pre_command": "true"})
        assert code == 2 and error_code(out) == "pre_command_unauthorized"
    assert not (init.dir / "chain.json").exists()
    code, out = init("--pre-command", "true", execution={"pre_command": "true"})
    assert code == 0, out
    assert out["effective_policy"]["execution"]["pre_command"] == "true"
    assert json.loads((init.dir / "chain.json").read_text())["execution"]["pre_command"] == "true"
    assert "`true`" in (init.dir / "CHAIN.md").read_text()


@pytest.mark.parametrize("bad", ["", "  ", "one\ntwo", "a\x00b", "export API_KEY=" + "sk-" + "a" * 20, "loadkeys --token sk-" + "a" * 20, "x" * 1001])
def test_init_refuses_unusable_commands(tmp_path: Path, bad: str):
    if "\x00" in bad:
        with pytest.raises(chain_ctl.ChainError):
            chain_ctl.validate_pre_command(bad)
        return
    code, out = Init(tmp_path)("--pre-command", bad)
    assert code == 2 and error_code(out) in ("schema_error", "pre_command_has_secret")
    assert "a" * 20 not in json.dumps(out)


def test_init_tries_the_command_first_and_creates_nothing_when_it_fails(tmp_path: Path):
    init = Init(tmp_path)
    code, out = init("--pre-command", f"echo {SECRET}; exit 3")
    assert code != 0 and error_code(out) == "pre_command_failed" and "exit 3" in json.dumps(out)
    assert not init.dir.exists()
    code, out = init("--pre-command", f"touch '{tmp_path}/ran'", "--dry-run")
    assert code == 0 and not (tmp_path / "ran").exists()
    assert out["preview_first_launch"][-1] and any("touch" in a for a in out["preview_first_launch"])


def test_a_trial_that_times_out_fails_even_if_the_shell_then_exits_cleanly(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    def slow(cmd: list[str], **_: Any):
        Path(cmd[5]).write_text("[]")
        return chain_ctl.RunResult(0, "", "", True, 60.0)

    monkeypatch.setattr(chain_ctl, "run_bounded", slow)
    with pytest.raises(chain_ctl.ChainError, match="did not finish"):
        chain_ctl.try_pre_command("sleep 61", cwd=str(tmp_path))


def test_init_warns_when_keys_reach_an_agent_other_than_borg1_or_muse(tmp_path: Path):
    codes = lambda out: [w["code"] for w in out["warnings"]]  # noqa: E731
    init = Init(tmp_path)
    assert "PRE_COMMAND_KEYS" in codes(init("--pre-command", "export DEMO_KEY=x", "--dry-run", execution={"agent": "claude"})[1])
    assert "PRE_COMMAND_KEYS" not in codes(init("--pre-command", "export DEMO_KEY=x", "--dry-run", execution={"agent": "borg1"})[1])
    code, out = init("--pre-command", "export DEMO_KEY=x", execution={"agent": "claude"})
    assert code == 0 and "DEMO_KEY" in json.dumps(out["warnings"])
    init.dir = tmp_path / "chain2"
    code, out = init("--pre-command", "export NODE_VERSION=22", execution={"agent": "claude"})
    assert code == 0 and "PRE_COMMAND_KEYS" not in codes(out)


def test_a_chain_without_the_setting_still_loads_and_launches_as_before(tmp_path: Path):
    ch = Chain(tmp_path)
    assert "pre_command" not in ch.state()["execution"]
    ch.start()
    cmd = json.loads(ch.rex_state.read_text())["launches"][0]["cmd"]
    assert cmd[2] == chain_ctl.CHAIN_SHELL_WRAPPER


# ── 3. a running chain ───────────────────────────────────────────────────


def started(tmp_path: Path) -> tuple[Chain, str, Path, Path]:
    ch = Chain(tmp_path, reviewers=[{"cli": "claude"}, {"cli": "codex"}])
    ch.set_execution(pre_command="loadkeys")
    att, wt, _ = ch.start()
    return ch, att, wt, ch.dir / "runs" / "P01" / att


def test_next_puts_the_command_in_the_launch_and_a_restart_does_too(tmp_path: Path):
    ch, _, _, ev = started(tmp_path)
    cmd = json.loads(ch.rex_state.read_text())["launches"][0]["cmd"]
    assert cmd[2] == chain_ctl.CHAIN_PRE_COMMAND_WRAPPER and "loadkeys" in cmd and str(ev / "pre-command-env.json") in cmd


def test_status_says_the_command_failed(tmp_path: Path):
    ch, _, wt, ev = started(tmp_path)
    (ev / "exited").write_text("3\n")
    (ev / "pre-command-failed").write_text("")
    st = json.loads(ch.rex_state.read_text())
    block = ch.state()["links"][0]["attempts"][-1]["rex_block_id"]
    st.setdefault("process", {})[block] = {"foreground": {"argv0": "zsh", "pid": 9, "cwd": str(ch.dir)}}
    ch.rex_state.write_text(json.dumps(st))
    _, out, _ = ch.cli("status")
    assert "pre_command failed (exit 3)" in json.dumps(out), out
    res = subprocess.run([sys.executable, str(CHAIN_CTL), "status", "--dir", str(ch.dir), "-o", "text"], env=ch.env, capture_output=True, text=True, timeout=30)
    assert "pre_command failed (exit 3)" in res.stdout, res.stdout


def reviewer_that_reports_its_environment(ch: Chain) -> Path:
    log = ch.tmp / "reviewer-env.txt"
    for name in ("claude", "codex"):
        shim = ch.bin_dir / name
        shim.write_text(
            f"#!{sys.executable}\nimport os,sys\nopen({str(log)!r},'a').write(','.join(sorted(os.environ))+'\\n')\n"
            f"text={_make_verdict_header()!r}\nif '-o' in sys.argv: open(sys.argv[sys.argv.index('-o')+1],'w').write(text)\nprint(text)\n"
        )
        shim.chmod(0o755)
    return log


def test_reviewers_do_not_get_the_commands_variables(tmp_path: Path):
    ch, att, wt, ev = started(tmp_path)
    log = reviewer_that_reports_its_environment(ch)
    prompt = ch.tmp / "prompt.md"
    prompt.write_text("Review it")
    args = ("review", "--link", "P01", "--attempt", att, "--prompt-file", str(prompt))
    # Without the record of names nothing can be removed, so the review does not run.
    code, out, _ = ch.cli(*args, cwd=wt, DEMO_KEY=SECRET)
    assert code != 0 and error_code(out) == "pre_command_env_missing" and not log.exists()
    (ev / "pre-command-env.json").write_text('["DEMO_KEY"]')
    code, out, err = ch.cli(*args, cwd=wt, DEMO_KEY=SECRET, KEEP_ME="1")
    assert log.exists(), (out, err)
    names = log.read_text().splitlines()[0].split(",")
    assert "DEMO_KEY" not in names and "KEEP_ME" in names and "PATH" in names


def test_the_login_check_uses_the_same_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    ch, _, _, ev = started(tmp_path)
    (ev / "pre-command-env.json").write_text('["DEMO_KEY"]')
    seen: list[dict[str, str]] = []
    monkeypatch.setenv("DEMO_KEY", SECRET)
    monkeypatch.setattr(chain_ctl.shutil, "which", lambda _: "/bin/true")
    monkeypatch.setattr(chain_ctl, "run_bounded", lambda *a, **k: seen.append(k["env"]) or chain_ctl.RunResult(0, "OK", "", False, 0.1))
    data = ch.state()
    chain_ctl._check_reviewer_logins(data, data["links"][0])
    assert seen and all("DEMO_KEY" not in env and "PATH" in env for env in seen)


def test_a_missing_record_fails_the_login_check_without_running_a_reviewer(tmp_path: Path):
    ch, _, wt, ev = started(tmp_path)
    log = reviewer_that_reports_its_environment(ch)
    code, out, _ = ch.cli("preflight", "--probe-auth", cwd=wt, DEMO_KEY=SECRET)
    assert "pre_command_env_missing" in json.dumps(out) and not log.exists()
    (ev / "pre-command-env.json").write_text('["DEMO_KEY"]')
    ch.cli("preflight", "--probe-auth", cwd=wt, DEMO_KEY=SECRET)
    assert all("DEMO_KEY" not in ln.split(",") for ln in log.read_text().splitlines())


def test_a_record_lost_during_a_review_does_not_expose_keys_to_the_next_reviewer(tmp_path: Path):
    ch, att, wt, ev = started(tmp_path)
    log = reviewer_that_reports_its_environment(ch)
    names = ev / "pre-command-env.json"
    names.write_text('["DEMO_KEY"]')
    (ch.bin_dir / "claude").write_text(f"#!/bin/sh\nrm -f '{names}'\nexit 1\n")
    prompt = ch.tmp / "prompt.md"
    prompt.write_text("Review it")
    ch.cli("review", "--link", "P01", "--attempt", att, "--prompt-file", str(prompt), cwd=wt, DEMO_KEY=SECRET)
    assert not names.exists() and "DEMO_KEY" not in log.read_text().split(",")


def test_a_damaged_record_of_an_attempt_that_never_started_is_ignored(tmp_path: Path):
    ch, _, _, ev = started(tmp_path)
    (ev / "pre-command-env.json").write_text("")
    data = ch.state()
    data["links"][0]["attempts"][0]["acked_at"] = None
    assert chain_ctl.pre_command_env_names(data) == set()
