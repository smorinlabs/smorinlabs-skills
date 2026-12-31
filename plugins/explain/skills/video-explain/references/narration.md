# Shared local narration

Start with the project's approved recording or its rebuild notes. Record the
engine, model, voice, speaking speed and any pronunciation choices. For a new
English production use Kokoro-82M v1.0. Try the US English voices `af_heart`
and `am_michael` on the same difficult sentence. Choose for clarity and keep
the selection consistent through a series. Preserve user choices.

## Provision once per user

Set `SKILL_DIR` to the directory containing this skill's SKILL.md. Use the
[voice helper](../scripts/kokoro_voice.py) with Python 3.10 or later on
macOS or Linux. The first install uses `uv` to provide Python 3.12,
`kokoro-onnx==0.6.1` and Pillow. It uses `curl` to fetch the two public
English model files from the upstream Kokoro ONNX release. The files total
about 354 MB. No project script or audio goes to the model host.

```sh
voice="$SKILL_DIR/scripts/kokoro_voice.py"
python3 "$voice" location
python3 "$voice" check
```

`check` is offline and produces a short test for each voice in temporary
storage. If it reports an incomplete install, run setup when permitted.
Use `setup --from-dir DIR` to reuse matching model files from another approved
location. Missing or mismatched assets can trigger a download in setup.

```sh
python3 "$voice" setup
```

The default root on macOS is `~/Library/Application Support/video-explain`.
Linux uses `$XDG_DATA_HOME/video-explain` or `~/.local/share/video-explain`.
An absolute `VIDEO_EXPLAIN_HOME` overrides the root for all commands.
Use the same location across projects on one computer.

| Location relative to that root | Contents |
|---|---|
| `models/kokoro-82m/onnx-1.0-r1.1/` | English v1.0 weights and voices from the model-files-v1.1 release. |
| `runtimes/kokoro-onnx-0.6.1-py312/` | Isolated interpreter and libraries. A runtime upgrade can reuse the same weights. |

Setup serializes installers. It skips the network when the installation
checks out. It checks the SHA-256 digest of each file before replacement.
Downloads can continue on slow links. A transfer below 1 KiB per second
for 60 seconds times out. If the runtime has lost its Python interpreter,
setup saves the incomplete directory, reports its location and rebuilds it.

Keep voice models and environments outside source control and deliverable
archives. Store recordings, scripts, pronunciation maps and review notes in
the project. Never share private narration through the common store.

## Record the project

Run from the project directory. Use a new output folder for each audition.

```sh
python3 "$voice" sample --out audition \
  --text "After the failed build, which version did the laptop keep?"
```

Listen to both WAV files. Test product names, units, abbreviations and isolated
words at the intended pace. A dictionary such as `{"SQL": "sequel"}` changes
the spoken form only. Verify that the selected reading is correct for the
audience. For a batch, obtain the interpreter with `python3 "$voice" python`
and import the helper once. This example saves a take and prints its timing.

```sh
py="$(python3 "$voice" python)" &&
"$py" -I - "$SKILL_DIR/scripts" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
from kokoro_voice import Narrator
speaker = Narrator()
take = speaker.take(Path("line.wav"), "Read the SQL query.", "af_heart",
                    speed=1.0, terms={"SQL": "sequel"})
print(take["samples"] / take["sample_rate"], "seconds")
PY
```

Retain the returned caption and spoken spelling. Mark important reveals at the
word they explain. Split a cue or align words to recorded speech if the action
falls mid-sentence. Keep a prediction pause before an answer. Normalize the
complete track in two passes. A starting point for a web video is −16 integrated
loudness units relative to full scale (LUFS) with true peak at or below −1.5 dB
relative to full scale. Measure again after encoding. Follow the destination's
specification where it differs.

## Failure and review

- Distinguish a missing runtime, a failed download, a failed checksum and an
  empty recording. Report which failed. Never substitute direct eSpeak speech
  for a requested Kokoro export. A phoneme helper during synthesis is different
  from the engine that generates the waveform.
- Listen to the actual MP4. Compare names, numbers, pauses and the last word
  with the caption sheet and visible change. Test a deliberately delayed copy
  against the original mix. Sound under a caption alone cannot identify a
  word or a voice. See [production checks](production.md).
- Keep the release identifier, voice and speed, pronunciation map and measured
  timing in the project. Rebuild voice, visuals and captions together on change.

The pinned digests come from the assets for
`https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1`.
The wrapper is published at `https://pypi.org/project/kokoro-onnx/0.6.1/`.
