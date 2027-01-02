"""Exercise the shipped example and media checker from a standalone copy."""

import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "plugins/explain/skills/video-explain"


@pytest.fixture
def project(tmp_path):
    skill = shutil.copytree(SKILL, tmp_path / "standalone")
    guide = (skill / "references/production.md").read_text()
    plan = json.loads(guide.split("```json\n")[1].split("```")[0])
    (tmp_path / "cues.json").write_text(json.dumps(plan))
    return tmp_path


def check(project, *args, success=True):
    process = subprocess.run(
        [sys.executable, "standalone/scripts/check_video.py", "cues.json", *args],
        cwd=project, text=True, capture_output=True,
    )
    assert process.returncode == (0 if success else 1), (process.stdout, process.stderr)
    assert "Traceback" not in process.stderr
    return process.stdout if success else process.stderr


def test_links_work_without_siblings(project):
    skill = project / "standalone"
    for source in skill.rglob("*.md"):
        for target in re.findall(r"\]\(([^)]+)\)", source.read_text()):
            file = (source.parent / target).resolve()
            assert file.is_relative_to(skill) and file.is_file()


def test_roundtrip_and_no_clobber(project):
    report = check(project, "--write-srt", "movie.srt")
    assert "00:00:04,500 | count" in report
    caption = project / "movie.srt"
    assert "00:00:02,800 --> 00:00:05,500" in caption.read_text()
    check(project, "--check-srt", "movie.srt")
    caption.write_text("old version")
    assert "differ" in check(project, "--check-srt", "movie.srt", success=False)
    check(project, "--write-srt", "movie.srt", success=False)
    assert caption.read_text() == "old version"


@pytest.mark.parametrize(("change", "error"), [
    ({"sources": []}, "sources"),
    ({"sources": ["missing"]}, "sources"),
    ({"answers": ["unknown"]}, "answers"),
    ({"answers": []}, "Unanswered"),
    ({"start": 2.4}, "overlaps"),
    ({"frame": 5.5}, "outside"),
    ({"end": float("nan")}, "finite"),
    ({"text": "A\n\nB"}, "subtitle"),
    ({"text": " "}, "text"),
    ({"show": ""}, "show"),
])
def test_reject_incomplete_story_before_export(project, change, error):
    source = project / "cues.json"
    plan = json.loads(source.read_text())
    plan["cues"][1].update(change)
    source.write_text(json.dumps(plan))
    assert error in check(project, "--write-srt", "out.srt", success=False)
    assert not (project / "out.srt").exists()


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")),
                    reason="Media smoke test requires ffmpeg and ffprobe")
def test_real_export_and_damaged_variants(project):
    # A calibration tone exercises signal detection. Speech still needs review.
    def export(name, audio=None, duration=6):
        command = ["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                   f"color=c=teal:s=160x90:r=10:d={duration}"]
        if audio:
            command.extend(["-f", "lavfi", "-i", audio, "-c:a", "aac"])
        subprocess.run([*command, "-c:v", "mpeg4", name], cwd=project, check=True)

    export("film.mp4", "sine=frequency=440:duration=6")
    check(project, "--video", "film.mp4", "--frames", "stills")
    assert sorted(p.name for p in (project / "stills").glob("*.png")) == [
        "001.png", "002.png"
    ]
    check(project, "--video", "film.mp4", "--frames", "stills", success=False)
    export("draft.mp4")
    assert "Missing audio" in check(project, "--video", "draft.mp4", success=False)
    assert "SILENT PREVIEW" in check(project, "--video", "draft.mp4", "--silent-preview")
    export("short.mp4", duration=3)
    assert "past video" in check(project, "--video", "short.mp4", success=False)
    export("drift.mp4", "sine=frequency=440:duration=5")
    assert "differs" in check(project, "--video", "drift.mp4", success=False)
    export("silent.mp4", "anullsrc=r=44100:cl=mono:d=6")
    assert "silent" in check(project, "--video", "silent.mp4", success=False)
    export("lost-line.mp4", "sine=frequency=440:duration=1,apad=whole_dur=6")
    assert "Cue 2 at" in check(project, "--video", "lost-line.mp4", success=False)
    export("late.mp4", "sine=frequency=440:duration=3,adelay=3000:all=1")
    assert "Cue 1 at" in check(project, "--video", "late.mp4", success=False)


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")),
                    reason="Frame selection requires ffmpeg and ffprobe")
@pytest.mark.parametrize(("times", "early_audio"), [
    ((4.49, 4.50), False), ((4.51, 4.59), False), ((4.49, 4.50), True),
])
def test_stills_show_frame_on_screen_at_cue(project, times, early_audio):
    # At 10 fps only the final frame is white. Both cues may land on it.
    subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
        "color=black:s=160x90:r=10:d=4.6,drawbox=color=white:t=fill:enable='eq(n,45)'",
        "-c:v", "mpeg4", "reveal.mp4",
    ], cwd=project, check=True)
    path = project / "cues.json"
    plan = json.loads(path.read_text())
    for cue, t in zip(plan["cues"], times):
        cue.update(start=t, frame=t, end=t + 0.005)
    path.write_text(json.dumps(plan))
    if early_audio:
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-itsoffset", "0.2", "-i", "reveal.mp4",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=4.8",
            "-c:v", "copy", "-c:a", "aac", "offset.mp4",
        ], cwd=project, check=True)
        check(project, "--video", "offset.mp4", "--frames", "stills")
    else:
        check(project, "--video", "reveal.mp4", "--silent-preview", "--frames", "stills")
    for i, t in enumerate(times, 1):
        pixels = subprocess.check_output([
            "ffmpeg", "-nostdin", "-v", "error", "-i", f"stills/{i:03}.png",
            "-pix_fmt", "gray", "-f", "rawvideo", "-",
        ], cwd=project)
        assert len(pixels) == 160 * 90
        assert (pixels[0] > 128) == (t >= 4.5)


@pytest.mark.skipif(not all(shutil.which(tool) for tool in ("espeak-ng", "ffmpeg", "ffprobe")),
                    reason="Local narration test requires eSpeak NG, ffmpeg and ffprobe")
def test_narrated_export(project):
    cues = json.loads((project / "cues.json").read_text())["cues"]
    check(project, "--write-srt", "talk.srt")
    command = ["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
               "color=c=teal:s=160x90:r=10:d=6"]
    delayed = []
    for i, cue in enumerate(cues, 1):
        take = f"take{i}.wav"
        subprocess.run(["espeak-ng", "-v", "en-us", "-w", take, "--", cue["text"]],
                       cwd=project, check=True)
        command.extend(["-i", take])
        delayed.append(f"[{i}:a]adelay={round(cue['start'] * 1000)}:all=1[a{i}]")
    mix = ";".join([*delayed, "[a1][a2]amix=inputs=2,apad=whole_dur=6,atrim=duration=6[out]"])
    subprocess.run([*command, "-filter_complex", mix, "-map", "0:v", "-map", "[out]",
                    "-c:v", "mpeg4", "-c:a", "aac", "talk.mp4"], cwd=project, check=True)
    report = check(project, "--video", "talk.mp4", "--check-srt", "talk.srt")
    assert "signal in 2 cues" in report
