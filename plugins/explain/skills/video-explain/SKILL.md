---
name: video-explain
description: 'Plan or produce a narrated explainer video. Use for "make an explainer video", "animate how this works with narration", "storyboard a video explaining the options", or "turn this analysis into a video walkthrough". Choose what to show from the viewer’s question, check the evidence, then build and verify the requested deliverable. For ordinary chat explanations use explain. For a self-contained interactive page use html-explain. Excludes reviewing an existing clip, promotional reels, and generic editing.'
allowed-tools: Read, Write, Bash, AskUserQuestion
---

# Video explain

Make the viewer able to predict an outcome, explain a cause or judge a choice by showing how it happens.

## 1. Set the outcome and stopping point

Read the request and available sources. Distinguish the deliverable (plan, script,
storyboard, sample, finished video or series) from the subject. Honor review
stops. A request for a plan ends before production. For a finished video,
continue through playback checks without adding approval stages.

Write the following in a few lines, privately for a short piece. Infer answers
where possible. If a missing choice would change the story, ask one question
at a time. Use AskUserQuestion when available, recommend a concrete option
first, explain its effect and apply any notes.

- **Viewer and question.** What do they know? What will they be able to explain
  or do afterward? Phrase a test they could answer without reciting the script.
- **Altitude.** Which part of the world is in view? A business, a single trip
  through the system or one operation? Name where the example starts and ends.
- **Depth.** Which uncertainty deserves time? What detail would stop changing
  the answer? A broad decision may need a deep cost comparison and no code.
- **Constraints.** Check time, audience, privacy, sources, existing look and
  voice, requested tools and format. Keep project-specific limits local.

## 2. Choose a way to show each hard point

Start with what a reasonable viewer could get wrong. Prioritize by consequence.
For each central claim, decide **what the viewer can point to**. Show the
starting condition, the action and the result. Keep anything that surprisingly
stays the same in view. If a label could replace the whole scene, find the
missing action, comparison or evidence.

Choose a concrete case that can carry the main question to its answer. Start
with the event the viewer needs to understand. Prefer an example in the source
material. Show what happened before naming the lesson. Keep the same people,
objects and terms across changes of view. Introduce a different case only
when it answers a question the first case leaves open. Say what that is.

When a real file, request, table or recording settles the question, **show
the smallest readable excerpt that does so**. Point from the example to the
exact field, line or result. Explain its consequence aloud. Return to the
same example so the viewer can check the effect. If the source cannot be
shown safely, label the substitute and limit the claim accordingly.

For a difficult mechanism, comparison or decision, read
[choosing views](references/views.md). It shows how to connect a step to
calls and saved values, change the order of two events, trace a decision
or check a hidden effect. Choose the simplest demonstration that answers
the question. Before replaying it, say what stays fixed and what to watch.

For a comparison, show how each alternative handles the **same task** before
judging it. When comparing videos, find matching moments in the actual edits.
Show the relevant action or quote with its source time. Explain how it helps
the viewer decide or predict something.

When teaching several techniques, tell viewers what they will see again and
what to look for each time. Give each technique a name, a purpose and a
complete example. Point to the detail that demonstrates it. Say what it
established and what question remains. Introduce the next technique as a
way to answer that question. Save production details for later if they would
interrupt the example. End by matching each technique to a viewer's task.

## 3. Verify the story before recording

Write a compact cue sheet. A cue pairs a spoken line with what the viewer sees
at that moment. Keep sources beside the cues or in the project's existing notes.
Include visual claims such as arrows, scales and implied event order. Tie each
important answer to a particular scene. For that cue, name the detail to
watch, what it establishes and which question it leaves open, if any.
Record what you omitted and why.

- Trace claims to a specific version and location, observation or supplied
  example. Separate measured results, interpretations, proposals and unknowns.
  Label simulated footage, reconstructions and hypothetical outcomes on screen.
- Challenge the easiest sentence to overstate. Look for the missing condition,
  a different denominator, an exception, or a test mistaken for a deployment.
  Verify negative claims within an explicit scope. Narrow or remove unsupported
  assertions. For a recommendation, challenge the specific action you advise,
  including the price of delay if you propose another study.
- Read the narration without pictures. At every cut, name the question the
  last scene raised and how the next one answers it. If the only connection
  is the broad topic, reorder, replace or cut the detour. A transition phrase
  alone cannot supply a missing cause. Then inspect the pictures without sound.
  Pause before each new technique. Can the viewer describe the previous one,
  point to its example and say why they are about to revisit the case? If any
  answer depends on the next scene, finish the demonstration first.
  Resolve contradictions before rendering. Keep the decisive action visible
  when the words refer to it. If over time, cut secondary material first.

For planning requests, deliver at the requested level now. Identify unresolved
evidence and proposed timings. A plan has no observed playback results.

## 4. Produce the requested video

Read [production and checks](references/production.md) when rendering. Use the
project's existing tools when suitable. Choose capture, animated diagrams,
physical demonstration or a mix according to the question. Check a representative
hard scene before an expensive batch. Include narration in a video pilot or
finished export unless the user chose a silent format. First save, decode and
listen to a short speech sample in the rendering workspace. Time the picture
and captions to the actual recording.

For an existing series, check its rebuild notes and approved voice. For a new
English explainer, use local **Kokoro-82M** by default. Audition `af_heart` and
`am_michael` using the [shared voice setup](references/narration.md). Reuse
verified assets across projects. Keep pronunciation overrides separate from
caption spelling. Honor a requested voice, language or supplied recording.
If a required voice is unavailable, keep the final export pending. Direct
eSpeak NG output is suitable only for an explicitly labeled timing draft.

Keep private inputs and outputs within their authorized boundary. Do not send
private scripts to a hosted voice service without permission. Keep examples
isolated from live data. Creating a video grants no authority to publish it.

## 5. Inspect the result and deliver

Use the [cue checker](scripts/check_video.py) with the format in the production
guide or apply equivalent checks to the native timeline. Check the exported file.
Look at every scene, especially the first spoken word, transitions and dense
frames. Listen to the exported audio through the last word. Check pronunciation,
pauses and drift against the picture and captions. A tone or a working voice
sample alone cannot verify narration in the delivered file.
Revisit the opening test. At what time can a viewer see the answer? If the
viewer still has to take it on faith, fix that moment and check the new export.
For a prediction, inspect the last frame before the pause ends and the first
frame with the result. Leave enough information to reason, and check that no
caption, heading or other detail gives away the answer early.

Give the playable file first, followed by captions, key answer timestamps,
sources and enough editable material to repeat the render. Note any limits
on inspection or reuse. Distinguish a preview, a checked export and an
unrendered plan. File checks alone cannot certify learning or accuracy.

## See also

- `explain` for a conversational answer with a worked example.
- `html-explain` when the viewer should manipulate inputs or browse at their own pace.
