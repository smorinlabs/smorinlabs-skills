# video-explain

Plan or make a narrated video around a question the viewer should be able to
answer afterward. A finished video comes with captions, source notes, timestamps
for the answers, and instructions to reproduce the export. For a script,
storyboard or plan, the skill stops at that stage.

## When to use it

Ask in ordinary language. No flags or particular file layout are required.

- “Make an explainer video showing how a failed save can leave a draft behind.”
- “Storyboard a short video comparing these proposals for the board. Stop there.”
- “Turn this lesson into a narrated demonstration for a twelve-year-old.”

For a conversation use [explain](explain.md). For a page that lets a reader
experiment with inputs use [html-explain](html-explain.md). Reviewing an existing
clip, generic video editing and promotional reels are separate tasks.

## What to provide

Point to the source material and say who is watching. Include any critical
question, length limit, output format, confidentiality rule or review stop.
The skill infers what it can from the conversation. It chooses the scope of
the example independently from the detail needed to answer the hard question.
For a comparison, supply both versions when possible. The skill follows one
case across them, locates matching moments and shows what each lets the viewer
predict. It checks whether each scene follows from the question raised by the
previous one.

When a file or recording answers the question, the skill shows the relevant
excerpt and follows its effect back to the example. For a multi-step task,
it can keep the current step, calls to other services and saved values in
view together. The [guide to choosing views](../../plugins/explain/skills/video-explain/references/views.md)
also shows how to replay a decision with different timing, check a side
effect and distinguish rejected options from ones never examined.

## Example session

> Make a storyboard for a video about a bike rental deposit. Riders see a
> pending charge after they return the bike. Use the supplied example receipt
> and provider event log. Explain what is known and what to check next.

The storyboard follows one rental on two timelines. The top line marks the
bike's return. The other marks the deposit hold. Each event appears only
where the log or receipt supports it. If the log ends with the release request,
the video leaves the bank's completion time unknown. The viewer can now tell
which event the receipt proves and which one needs a bank record.

## Production requirements

New English narrations default to local Kokoro-82M with a choice of
`af_heart` and `am_michael`. Reuse a series' approved voice when available.
The [shared voice setup](../../plugins/explain/skills/video-explain/references/narration.md)
installs the model and runtime once per user. Future projects check that
installation offline. Each project keeps its own script, pronunciations and
audio. Direct eSpeak NG speech is a timing draft only.

Use the project's renderer and voice workflow or choose suitable tools from
what is available. The plugin includes a [production guide](../../plugins/explain/skills/video-explain/references/production.md)
and an optional [cue checker](../../plugins/explain/skills/video-explain/scripts/check_video.py).
Python 3.10 or newer checks sources, timing and coverage declarations and
writes subtitles. FFmpeg and ffprobe add local media checks and frame
extraction. The checker flags missing audio in a spoken caption even when
the track spans the video. Background sounds can pass that check. The agent
must listen for the right words at the right moment, verify the evidence
and review the demonstration.

## Install

The skill belongs to the **explain** plugin, version 0.4.0 or later.
Run these commands in Claude Code.

```text
/plugin marketplace add smorinlabs/smorinlabs-skills
/plugin install explain@smorinlabs-skills
```

For Codex, register the marketplace and install the plugin from a terminal.

```sh
codex plugin marketplace add smorinlabs/smorinlabs-skills
codex plugin add explain@smorinlabs-skills
```

For local development, run these commands from a checkout containing this
skill. The commands link both tools and preserve existing installations.

```sh
source_dir="$PWD/plugins/explain/skills/video-explain"
for directory in ~/.claude/skills ~/.agents/skills; do
  destination="$directory/video-explain"
  if [ ! -e "$destination" ] && [ ! -L "$destination" ]; then
    mkdir -p "$directory" && ln -s "$source_dir" "$destination"
  fi
done
```

For a standalone copy, copy the entire skill directory, including its guides
and script. This example uses the shared Codex skills directory. Claude Code
uses the same directory name under `~/.claude/skills`.

```sh
destination=~/.agents/skills/video-explain
if [ ! -e "$destination" ] && [ ! -L "$destination" ]; then
  mkdir -p ~/.agents/skills && cp -R plugins/explain/skills/video-explain "$destination"
fi
```
