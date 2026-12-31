# Production and checks

## Choose the least complicated method that shows the answer

| Evidence or teaching need | Production path | First thing to test |
|---|---|---|
| Exact behavior of an interface | Capture a reproducible action in an isolated example. Crop around the change. | Viewer can see the input, response and resulting state. Remove notifications and identifiers. |
| Invisible mechanism or comparison | Animate original diagrams, shapes or data in a browser, drawing library or existing motion project. | Freeze the hardest change. Check direction, scale, labels and what stayed fixed. |
| A physical process | Film it or animate a model that respects its constraints. Label simplifications. | Check the intermediate frames against the same measurements as the endpoints. |
| An existing approved page or talk | Reuse its claims and examples. Convert each interaction into a deliberate prediction and reveal. | The timeline still makes sense without a mouse or presenter. |

Keep the renderer replaceable. Check fonts, available voices, media rights,
storage and export support before building a batch. Cache only reusable assets
inside the permitted workspace. Use the [shared local narrator](narration.md)
for English unless the project or user specifies another approach. Preserve
the previous good export.

## Build one timeline

1. Pair each spoken thought with an action. Introduce the example immediately.
   Avoid a spoken inventory of names. Put exact file names and identifiers near
   what they identify. State what changes and why aloud.
   When using source clips, log the edit and time range. Check the frames
   before and after the action. Keep original labels legible. Identify added
   annotations and keep them clear of the evidence. If the original has
   burned-in captions, avoid stacking a second script over the first.
2. Record a short test containing the hardest names and numbers. Save it where
   the renderer can read it. Decode the file and listen. A successful command
   can produce a file with a header and zero audio samples. Keep pronunciation
   adjustments in the speech input. Use standard spelling in captions.
   Measure each take and retime the scene to the actual words. Reserve quiet
   time for reading or prediction where needed.
3. Use the same clock for animation, cuts and captions. Make the opening
   picture visible before speech starts. Hold an important result long enough
   to inspect. Keep critical labels clear of the player controls and captions.
4. Export a playable file in the requested format. A common default is MP4 with
   H.264 video, AAC audio and a separate SubRip (SRT) caption file. Check
   embedded captions separately if supplied. Keep the script, evidence,
   original assets, settings, tool versions and exact rebuild instructions.

## Optional local checker

Use [check_video.py](../scripts/check_video.py) with Python 3.10 or later.
The cue sheet is optional when the project already performs equivalent checks.
This complete example describes an illustrative counter. Each cue is one caption.
Times are seconds from the start of the video. A cue's `frame` is a time to
inspect, not a frame number. Cues may leave gaps for silent action.

```json
{
  "questions": {"count": "What changed after the second tap?"},
  "sources": {"demo": "Illustration. The counter starts at zero and adds one per tap."},
  "cues": [
    {"start": 0.2, "end": 2.5, "frame": 1.8, "sources": ["demo"],
     "show": "Label the example illustrative. Tap once. Zero becomes one.",
     "text": "One tap adds one."},
    {"start": 2.8, "end": 5.5, "frame": 4.5, "sources": ["demo"],
     "show": "Tap again. Keep the first mark visible and reveal the second.",
     "text": "A second tap brings us to two.", "answers": ["count"]}
  ]
}
```

For a real claim, give each source a locator a reviewer can follow, such as a
file at a particular revision and line range, or a table and row in a report.
Assign `answers` only when the specified action makes the answer visible.
Use a labeled example for invented material. A reference key cannot prove
the claim it accompanies.

For a complex scene, use the existing `show` field to guide the edit. For
example, replace “show the update diagram” with “Hold the file at 11 as the
local copy moves to 12. Pause. Reveal 11 in the new shell. Only the copy
changed. What updates the file?” Put the question in `text` if spoken.
Split this into separate cues as the narration requires. Choose the review
frame where the evidence becomes legible. Keep the pause free of spoilers.

Set `SKILL_DIR` to the directory containing this skill's SKILL.md. Run from
the video project's directory. Save the sheet as `cues.json` and generate
captions after setting the final timings. Existing files are preserved.

```sh
python3 "$SKILL_DIR/scripts/check_video.py" cues.json --write-srt movie.srt
```

For the export check, install or locate FFmpeg and ffprobe. Use a fresh output
directory for stills. A failed run can leave a partial set, so give each
retry a new directory too. The checker targets a local file with stream
start times and durations, such as an MP4. Use trusted self-contained media inputs.

```sh
python3 "$SKILL_DIR/scripts/check_video.py" cues.json \
  --check-srt movie.srt --video movie.mp4 --frames review
```

The checker verifies named sources, question coverage, caption text and timing,
and decodes the first video and audio streams. Numbered stills correspond to
cues in order. The report lists proposed answer times.

- Stream boundaries must agree within 0.25 seconds by default. Set
  `--tolerance` in seconds for intentional offsets or tails.
- In a narrated video each cue represents speech. The checker treats sound
  below −52 dB relative to full scale for at least 50 milliseconds as silence.
  Each cue needs 100 milliseconds of signal or a quarter of its length,
  whichever is shorter. Leave silent actions between cues. A music bed or
  noise can mask missing words. Check the isolated voice track when available
  and always listen to the final mix.
- Use `--silent-preview` only to inspect an export without an audio track.
  This bypasses all speech checks. If narration is expected, label the
  silent export a draft and test the voiced version before delivery.

## Watch and correct

- Play through the actual cut. Inspect the first frame, each change and each
  selected still at viewing size. Check contrast, cropping, overlapping text,
  units and meaning without color. Check silent gaps and transitions too.
- For each decisive moment, compare the frames just before and after it
  without narration. Can you point to what changed and what stayed fixed?
  For a trace, follow the active step to the call or explained absence, then
  to the result. Verify the order against the source. Check that a skipped
  call, a failed call and work still in progress look different when relevant.
- Restore the sound. Does the speaker cue the detail before it matters and
  explain its consequence before changing topics? After a close-up, check
  that the viewer can find the same item again. A filename, an arrow or an
  answer timestamp alone does not pass this review.
- In a replay, compare the two frames at the same decision. Check that
  unrelated inputs stayed fixed and that each panel shows only what its
  participant knows at that instant. A narrator can show a completed write
  while its caller still waits for evidence. Keep those viewpoints distinct.
- Listen to names and numbers. Compare the spoken claim, picture and captions
  on the same beat. Check loudness across episodes. Matching stream lengths
  cannot detect a picture that changes two sentences late. If the final mix
  is available separately, compare its waveform with the decoded export at
  the same timestamps. A deliberate delay in a test copy should fail this check.
- For each question, watch the proposed answer time without relying on the
  script. Move the timestamp or repair the scene. When a claim changes, search
  later episodes for the same assumption. Regenerate affected speech, drawings,
  timings and captions together. Recheck the new file.
- If a tool or source is unavailable, preserve the usable work. Name what
  remains unverified and which output is safe to review.
