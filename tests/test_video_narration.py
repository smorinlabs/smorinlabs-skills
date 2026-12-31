"""Offline tests of shared setup. Fixtures exercise installer behavior without a model."""
import hashlib
import importlib.util
from pathlib import Path
import shutil
import subprocess

import pytest

MODULE = (Path(__file__).resolve().parents[1] /
          "plugins/explain/skills/video-explain/scripts/kokoro_voice.py")


@pytest.fixture
def voice(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("voice", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setenv("VIDEO_EXPLAIN_HOME", str(tmp_path / "shared folder"))
    return module


def seed(voice, directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name in voice.DIGESTS:
        data = ("test " + name).encode()
        voice.DIGESTS[name] = hashlib.sha256(data).hexdigest()
        (directory / name).write_bytes(data)


def test_reuse_across_projects_without_network(voice, tmp_path, monkeypatch):
    seed(voice, tmp_path / "offline")
    monkeypatch.setattr(voice, "runtime_ready", lambda: True)
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("unexpected subprocess"))
    voice.setup(tmp_path / "offline")
    first = voice.assets()
    for project in ("first", "second"):
        folder = tmp_path / project
        folder.mkdir()
        monkeypatch.chdir(folder)
        voice.setup()
        assert voice.ready() and voice.assets() == first
        assert not list(folder.iterdir())


def test_replace_only_damaged_voice_file(voice, tmp_path, monkeypatch):
    seed(voice, voice.assets())
    original = voice.assets() / voice.MODEL
    before = original.stat().st_ino
    saved = voice.assets() / voice.VOICES
    good = saved.read_bytes()
    saved.write_bytes(b"damaged")
    calls = []

    def download(cmd, check):
        assert cmd[0] == "curl" and check
        assert "--max-time" not in cmd
        assert cmd[cmd.index("--connect-timeout") + 1] == "20"
        assert cmd[cmd.index("--speed-limit") + 1] == "1024"
        assert cmd[cmd.index("--speed-time") + 1] == "60"
        calls.append(cmd[-1])
        Path(cmd[-2]).write_bytes(good)
    monkeypatch.setattr(voice, "runtime_ready", lambda: True)
    monkeypatch.setattr(subprocess, "run", download)
    voice.setup()
    assert calls == [voice.RELEASE + "/" + voice.VOICES]
    assert original.stat().st_ino == before
    assert voice.ready()


def test_setup_recovers_missing_interpreter(voice, monkeypatch):
    seed(voice, voice.assets())
    runtime = voice.python().parents[1]
    runtime.mkdir(parents=True)
    (runtime / "sentinel").write_text("preserve")
    calls = []

    def install(cmd, check):
        assert check
        calls.append(cmd[:2])
        if cmd[:2] == ["uv", "venv"]:
            assert cmd[2:] == ["--python", "3.12", runtime]
            assert not runtime.exists()
            voice.python().parent.mkdir(parents=True)
            voice.python().touch()

    monkeypatch.setattr(voice, "runtime_ready", lambda: voice.python().is_file())
    monkeypatch.setattr(subprocess, "run", install)
    voice.setup()
    voice.setup()
    assert calls == [["uv", "venv"], ["uv", "pip"]]
    assert [p.read_text() for p in runtime.parent.rglob("sentinel")] == ["preserve"]
    assert voice.ready()


@pytest.mark.parametrize("interrupt", [False, True])
def test_failed_replacement_preserves_old_file(voice, monkeypatch, interrupt):
    seed(voice, voice.assets())
    path = voice.assets() / voice.MODEL
    path.write_bytes(b"old")

    def incomplete(cmd, check):
        Path(cmd[-2]).write_bytes(b"short")
        if interrupt:
            raise subprocess.CalledProcessError(6, "curl")
    monkeypatch.setattr(subprocess, "run", incomplete)
    with pytest.raises(subprocess.CalledProcessError if interrupt else ValueError):
        voice.setup()
    assert path.read_bytes() == b"old"
    assert set(p.name for p in voice.assets().iterdir()) == set(voice.DIGESTS)


def test_missing_install_is_offline(voice, monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("unexpected subprocess"))
    with pytest.raises(ValueError, match="Missing or damaged"):
        voice.Narrator()
    assert not voice.home().exists()


def test_terms_preserve_caption_and_word_boundaries(voice):
    caption = "SQL Server uses SQL.\nNoSQL is different."
    terms = {"SQL": "sequel", "SQL Server": "sequel server", "server": "host"}
    assert voice.spoken_text(caption, terms) == "sequel server uses sequel. NoSQL is different."
    assert caption.startswith("SQL Server")
    with pytest.raises(ValueError):
        voice.spoken_text("yes", {"yes": ""})


def test_reject_relative_store(voice, monkeypatch):
    monkeypatch.setenv("VIDEO_EXPLAIN_HOME", "project")
    with pytest.raises(ValueError, match="absolute"):
        voice.home()


def test_change_runtime_preserves_models(voice, monkeypatch):
    seed(voice, voice.assets())
    data = voice.assets()
    runtime = voice.python()
    monkeypatch.setattr(voice, "VERSION", "next-version")
    assert voice.python() != runtime
    assert voice.assets() == data
    assert all(voice.verified(data / name) for name in voice.DIGESTS)


def test_local_kokoro_if_provisioned(voice, monkeypatch, tmp_path):
    monkeypatch.delenv("VIDEO_EXPLAIN_HOME")
    if not voice.ready():
        pytest.skip("No provisioned default Kokoro runtime")
    subprocess.run([shutil.which("python3"), str(MODULE), "sample",
                    "--out", str(tmp_path / "takes")], check=True)
    for name in voice.DEFAULTS:
        assert (tmp_path / "takes" / (name + ".wav")).stat().st_size > 1000
