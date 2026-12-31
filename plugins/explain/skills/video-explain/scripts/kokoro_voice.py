"""Shared offline English narration. Only 'setup' may use the network."""
import argparse
from contextlib import contextmanager
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import wave

# English v1.0 model in the model-files-v1.1 release, with duration support.
RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1"
MODEL = "kokoro-v1.0.onnx"
VOICES = "voices-v1.0.bin"
DIGESTS = {
    MODEL: "beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a",
    VOICES: "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
}
VERSION = "0.6.1"
DEFAULTS = ("af_heart", "am_michael")


def home():
    override = os.environ.get("VIDEO_EXPLAIN_HOME")
    if override:
        location = Path(override).expanduser()
        if not location.is_absolute():
            raise ValueError("VIDEO_EXPLAIN_HOME must be absolute")
        return location
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/video-explain"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "video-explain"


def assets():
    return home() / "models/kokoro-82m/onnx-1.0-r1.1"


def python():
    return home() / f"runtimes/kokoro-onnx-{VERSION}-py312/bin/python"


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def verified(path):
    return path.is_file() and digest(path) == DIGESTS[path.name]


def ensure_file(path, source=None):
    """Keep an existing file until its replacement passes the pinned digest."""
    if verified(path):
        return
    with tempfile.TemporaryDirectory(dir=path.parent) as stage:
        candidate = Path(stage) / path.name
        if source and verified(source / path.name):
            import shutil
            shutil.copyfile(source / path.name, candidate)
        else:
            subprocess.run(["curl", "-fSL", "--retry", "2", "--connect-timeout", "20",
                            "--speed-limit", "1024", "--speed-time", "60",
                            "--proto", "=https", "--proto-redir",
                            "=https", "--output", str(candidate), f"{RELEASE}/{path.name}"],
                           check=True)
        if not verified(candidate):
            raise ValueError(f"Checksum mismatch for {path.name}. Kept the previous file.")
        candidate.replace(path)


@contextmanager
def setup_lock():
    import fcntl
    home().mkdir(parents=True, exist_ok=True)
    with (home() / "setup.lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def runtime_ready():
    if not python().is_file():
        return False
    probe = ("import kokoro_onnx, numpy, PIL, importlib.metadata as m; "
             f"raise SystemExit(m.version('kokoro-onnx') != '{VERSION}')")
    return subprocess.run([python(), "-I", "-c", probe], capture_output=True).returncode == 0


def ready():
    return all(verified(assets() / n) for n in DIGESTS) and runtime_ready()


def setup(source=None):
    # The read-only fast path also works in a sandbox after provisioning.
    if ready():
        return
    with setup_lock():
        if ready():
            return
        assets().mkdir(parents=True, exist_ok=True)
        for name in DIGESTS:
            ensure_file(assets() / name, source)
        if not runtime_ready():
            runtime = python().parents[1]
            runtime.parent.mkdir(parents=True, exist_ok=True)
            if not python().is_file():
                if runtime.exists() or runtime.is_symlink():
                    backup = Path(tempfile.mkdtemp(prefix=f"{runtime.name}-previous-",
                                                   dir=runtime.parent)) / "runtime"
                    runtime.rename(backup)
                    print(f"Saved incomplete runtime at {backup}", file=sys.stderr)
                subprocess.run(["uv", "venv", "--python", "3.12", runtime], check=True)
            subprocess.run(["uv", "pip", "install", "--python", python(),
                            f"kokoro-onnx=={VERSION}", "pillow>=11,<14"], check=True)
        if not ready():
            raise ValueError("Shared runtime or model validation failed")


def spoken_text(caption, terms):
    text = " ".join(caption.split())
    if not isinstance(terms, dict) or not all(
        isinstance(k, str) and k.strip() and isinstance(v, str) and v.strip()
        for k, v in terms.items()
    ):
        raise ValueError("Pronunciations must map nonempty terms to spoken spellings")
    if terms:
        names = "|".join(map(re.escape, sorted(terms, key=len, reverse=True)))
        text = re.sub(r"(?<!\w)(?:" + names + r")(?!\w)", lambda m: terms[m.group()], text)
    if not text.strip():
        raise ValueError("Missing spoken text")
    return text


class Narrator:
    """Reuse one model for the whole production in the shared interpreter."""

    def __init__(self):
        if not all(verified(assets() / n) for n in DIGESTS):
            raise ValueError("Missing or damaged Kokoro data. Run kokoro_voice.py setup.")
        if importlib.metadata.version("kokoro-onnx") != VERSION:
            raise ValueError("Use the interpreter reported by kokoro_voice.py python")
        from kokoro_onnx import Kokoro
        self.engine = Kokoro(str(assets() / MODEL), str(assets() / VOICES))

    def take(self, path, caption, voice, speed=1.0, terms=None):
        import numpy as np
        text = spoken_text(caption, {} if terms is None else terms)
        if voice not in DEFAULTS or not 0.5 <= speed <= 2:
            raise ValueError("Choose af_heart or am_michael and a speed between 0.5 and 2")
        samples, rate = self.engine.create(text, voice=voice, speed=speed, lang="en-us")
        samples = np.asarray(samples).reshape(-1)
        if (rate <= 0 or samples.size < rate / 10 or not np.isfinite(samples).all()
                or np.max(np.abs(samples)) < 0.01):
            raise ValueError("Kokoro produced no usable samples")
        with Path(path).open("xb") as out, wave.open(out, "wb") as wav:
            wav.setparams((1, 2, rate, 0, "NONE", "not compressed"))
            wav.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
        return {"caption": caption, "spoken": text, "voice": voice, "speed": speed,
                "sample_rate": rate, "samples": int(samples.size)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["setup", "check", "python", "sample", "location"])
    p.add_argument("--from-dir", type=Path, help="Import matching weights during setup")
    p.add_argument("--out", type=Path, help="New sample directory")
    p.add_argument("--text", default="Check the first result. Does the second example agree?")
    args = p.parse_args()
    if args.action == "location":
        print(home())
        return
    if args.action == "setup":
        setup(args.from_dir)
    if not ready():
        raise ValueError(f"Incomplete Kokoro installation at {home()}. Run kokoro_voice.py setup.")
    if args.action == "python":
        print(python())
        return
    if args.action == "sample" and args.out is None:
        p.error("sample requires --out")
    if Path(sys.executable).absolute() != python().absolute():
        # Keep execution isolated from an unrelated project's Python packages.
        os.execv(str(python()), [str(python()), "-I", "-B", str(Path(__file__).resolve()),
                                *sys.argv[1:]])
    narrator = Narrator()
    with tempfile.TemporaryDirectory() as scratch:
        folder = Path(scratch)
        if args.action == "sample":
            folder = args.out
            folder.mkdir(parents=True, exist_ok=False)
        for voice in DEFAULTS:
            item = narrator.take(folder / (voice + ".wav"), args.text, voice)
            print(json.dumps(item, ensure_ascii=False))
    print("Kokoro ready")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as e:
        sys.exit(f"Kokoro unavailable: {e}")
