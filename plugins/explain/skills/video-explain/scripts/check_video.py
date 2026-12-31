"""Check cue coverage, make captions and inspect a local export. Python 3.10+."""

import argparse
from bisect import bisect_right
from fractions import Fraction
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sentence(value):
    return isinstance(value, str) and bool(value.strip())


def seconds(value):
    return type(value) in (float, int) and math.isfinite(value) and value >= 0


def validate(plan):
    require(isinstance(plan, dict), "Expected a JSON object")
    questions = plan.get("questions")
    sources = plan.get("sources")
    for name, items in (("questions", questions), ("sources", sources)):
        require(isinstance(items, dict) and items and all(
            sentence(key) and sentence(value) for key, value in items.items()
        ), f"{name} needs named entries with nonempty text")
    cues = plan.get("cues")
    require(isinstance(cues, list) and cues, "Expected a nonempty cues array")
    covered = set()
    last = 0
    for i, cue in enumerate(cues, 1):
        label = f"Cue {i}"
        require(isinstance(cue, dict), f"{label} must be an object")
        start, end, frame = (cue.get(k) for k in ("start", "end", "frame"))
        require(all(seconds(t) for t in (start, end, frame)),
                f"{label} needs finite, nonnegative times in seconds")
        require(start >= last and start <= frame < end and
                round(start * 1000) < round(end * 1000),
                f"{label} overlaps, is empty or has a review frame outside its interval")
        for key in ("text", "show"):
            require(sentence(cue.get(key)), f"{label} needs {key}")
        require("\n\n" not in cue["text"] and "\r" not in cue["text"]
                and "-->" not in cue["text"] and cue["text"] == cue["text"].strip()
                and all(s.strip() for s in cue["text"].splitlines()),
                f"{label} contains invalid subtitle text")
        for field, known in (("sources", sources), ("answers", questions)):
            refs = cue.get(field, [])
            require(isinstance(refs, list) and (field != "sources" or refs)
                    and all(sentence(k) and k in known for k in refs),
                    f"{label} has missing or unknown {field}")
        covered.update(cue.get("answers", []))
        last = end
    missing = sorted(set(questions) - covered)
    require(not missing, f"Unanswered questions: {', '.join(missing)}")
    return cues


def timestamp(seconds):
    hours, rest = divmod(round(seconds * 1000), 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    whole, ms = divmod(rest, 1000)
    return f"{hours:02}:{minutes:02}:{whole:02},{ms:03}"


def captions(cues):
    return "\n\n".join(
        f"{i}\n{timestamp(c['start'])} --> {timestamp(c['end'])}\n{c['text']}"
        for i, c in enumerate(cues, 1)
    ) + "\n"


def run(*args):
    require(shutil.which(args[0]), f"Missing executable: {args[0]}")
    return subprocess.run(args, text=True, capture_output=True, check=True)


def check_signal(logs, cues, offset, length):
    """Catch missing lines on a narration track. Noise can still pass this test."""
    # silencedetect sees audio starting at zero. Align it with the video clock.
    quiet = []
    start = None
    for event, time in re.findall(r"silence_(start|end):\s*([\d.eE+-]+)", logs):
        if event == "start":
            start = offset + float(time)
        elif start is not None:
            quiet.append((start, offset + float(time)))
            start = None
    if start is not None:
        quiet.append((start, offset + length))
    # A single click or a little encoder bleed is insufficient for a spoken cue.
    index = 0
    for i, cue in enumerate(cues, 1):
        left = max(cue["start"], offset)
        right = min(cue["end"], offset + length)
        active = right - left
        while index < len(quiet) and quiet[index][1] <= left:
            index += 1
        for j in range(index, len(quiet)):
            begin, end = quiet[j]
            if begin >= right:
                break
            active -= min(right, end) - max(left, begin)
        minimum = min(0.1, (cue["end"] - cue["start"]) / 4)
        require(active >= minimum, f"Cue {i} at {timestamp(cue['start'])} has too little audible signal")


def extract_stills(movie, video, cues, frames, base, local):
    # A seek can advance to the next picture. Use presentation timestamps
    # to find the frame still on screen, even at a variable frame rate.
    stream = str(video["index"])
    data = json.loads(run("ffprobe", "-v", "error", *local, "-select_streams", stream,
                          "-show_entries", "frame=best_effort_timestamp", "-of", "json",
                          movie).stdout)
    pts = [int(f["best_effort_timestamp"]) for f in data["frames"]]
    require(pts and all(a <= b for a, b in zip(pts, pts[1:])),
            "Cannot verify video presentation order")
    tick = Fraction(video["time_base"])
    require(tick > 0, "Invalid video time base")
    start = int(video.get("start_pts", pts[0]))
    indices = []
    for i, cue in enumerate(cues, 1):
        at = start + Fraction(str(cue["frame"])) / tick
        index = bisect_right(pts, at) - 1
        require(index >= 0 and cue["frame"] < float(video["duration"]), f"No frame at cue {i}")
        indices.append(index)

    # Decode the selected frames once. Two cues can share a picture.
    selected = {n: i for i, n in enumerate(sorted(set(indices)), 1)}
    expr = "+".join(f"eq(n\\,{n})" for n in selected)
    # FFmpeg 4.4 only supports -vsync. FFmpeg 9 removed it.
    options = run("ffmpeg", "-hide_banner", "-h", "full").stdout
    sync = ("-fps_mode", "passthrough") if "-fps_mode" in options else ("-vsync", "0")
    frames.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=frames) as stage:
        pattern = str(Path(stage).resolve()).replace("%", "%%") + "/%d.png"
        run(*base, "-v", "error", "-i", movie, "-map", f"0:{stream}",
            "-vf", f"select={expr}", *sync, "-n", pattern)
        for i, index in enumerate(indices, 1):
            src = Path(stage) / f"{selected[index]}.png"
            require(src.is_file() and src.stat().st_size, f"No frame at cue {i}")
            shutil.copyfile(src, frames / f"{i:03}.png")


def inspect_movie(path, cues, silent, tolerance, frames):
    require(path.is_file(), "Video must be a local file")
    movie = str(path.resolve())
    local = ["-protocol_whitelist", "file"]
    data = json.loads(run("ffprobe", "-v", "error", *local, "-show_streams",
                          "-of", "json", movie).stdout)
    streams = data["streams"]
    videos = [s for s in streams if s["codec_type"] == "video"
              and not s.get("disposition", {}).get("attached_pic")]
    audio = [s for s in streams if s["codec_type"] == "audio"]
    require(videos, "No video stream")
    video = videos[0]
    duration = float(video.get("duration", "nan"))
    require(seconds(duration) and duration > 0, "Cannot verify video stream duration")
    require(cues[-1]["end"] <= duration + 0.001, "Caption extends past video")
    print(f"Video: {video['width']}x{video['height']}, {duration:.3f}s")
    if silent:
        require(not audio, "Unexpected audio in silent preview")
    else:
        require(audio, "Missing audio stream (use --silent-preview only for a silent draft)")
    base = ["ffmpeg", "-nostdin", "-xerror", *local]
    decode = [*base, "-v", "info" if audio else "error", "-nostats",
              "-i", movie, "-map", f"0:{video['index']}"]
    if audio:
        track = audio[0]
        length = float(track.get("duration", "nan"))
        require(seconds(length) and length > 0, "Cannot verify audio stream duration")
        offset = float(track["start_time"]) - float(video["start_time"])
        require(max(abs(offset), abs(offset + length - duration)) <= tolerance,
                f"Audio start or end differs from video by over {tolerance}s")
        decode.extend(["-map", f"0:{track['index']}", "-af",
                       "asetpts=PTS-STARTPTS,silencedetect=noise=-52dB:d=0.05,volumedetect"])
    logs = run(*decode, "-f", "null", "-").stderr
    if audio:
        peak = re.search(r"max_volume: ([\d.-]+) dB", logs)
        require(peak and float(peak[1]) > -90, "Audio is silent or unmeasurable")
        check_signal(logs, cues, offset, length)
        print(f"Audio: {length:.3f}s, peak {peak[1]} dBFS, signal in {len(cues)} cues. "
              "Check the words and timing by ear.")
    else:
        print("SILENT PREVIEW. Speech and sync unverified.")
    if frames is not None:
        extract_stills(movie, video, cues, frames, base, local)
        print(f"Inspect {len(cues)} stills in {frames}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--write-srt", type=Path, help="Create a new SubRip caption file")
    parser.add_argument("--check-srt", type=Path, help="Compare a sidecar to the cue sheet")
    parser.add_argument("--video", type=Path, help="Inspect local video and first audio track")
    parser.add_argument("--frames", type=Path, help="New directory for timed review frames")
    parser.add_argument("--silent-preview", action="store_true", help="Expect a draft without audio")
    parser.add_argument("--tolerance", type=float, default=0.25,
                        help="Allowed difference between stream boundaries, in seconds")
    args = parser.parse_args()
    if not args.video and (args.frames or args.silent_preview):
        parser.error("--frames and --silent-preview require --video")
    if not seconds(args.tolerance):
        parser.error("--tolerance must be finite and nonnegative")
    cues = validate(json.loads(args.plan.read_text(encoding="utf-8")))
    srt = captions(cues)
    if args.check_srt:
        require(args.check_srt.read_text(encoding="utf-8-sig").rstrip("\n") == srt.rstrip("\n"),
                "Caption text, numbering or times differ from the cue sheet")
    if args.video:
        inspect_movie(args.video, cues, args.silent_preview, args.tolerance, args.frames)
    if args.write_srt:
        with args.write_srt.open("x", encoding="utf-8") as output:
            output.write(srt)
    for i, c in enumerate(cues, 1):
        if c.get("answers"):
            print(f"{i:03} at {timestamp(c['frame'])} | {', '.join(c['answers'])} | {c['show']}")
    print(f"Checked {len(cues)} cues. Review evidence and visual coverage separately.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        print(f"{exc.cmd[0]} failed: {exc.stderr[-500:]}", file=sys.stderr)
        sys.exit(1)
    except (OSError, ValueError, KeyError, OverflowError) as exc:
        print(f"Check failed: {exc}", file=sys.stderr)
        sys.exit(1)
