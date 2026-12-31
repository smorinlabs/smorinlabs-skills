# Choose a view from the question

Spend the most time where a viewer would otherwise make the wrong prediction.
The table offers alternatives. Pick a different technique if it answers the
question more directly. One continuous demonstration can do the whole job.

| What the viewer needs to know | What to show | What the viewer can check |
|---|---|---|
| Who owns this? | One object on a map of responsibilities. Keep its name and position stable when moving closer. | Who can change it? |
| What starts the next step? | Trace a single request across the map. Distinguish a call, a queued job and a return. | Who waits? Which expected call never happens on this path? |
| Why do copies disagree? | Freeze the action after each write. Track each copy separately, including any failed step. | Which value survives an interruption? |
| Which mechanism decides it? | Zoom to the exact condition, input, units or small source fragment. Return to the changed result. | Which input would reverse the result? |
| What does this buy us? | Trace the same task with each alternative. Hold the evaluation criteria fixed. | Which cost or assumption changes the choice? |
| What did we actually observe? | Reveal counts and denominators before rates. Mark estimates, missing cases and competing explanations. | What would it take to infer a cause? |
| What stays the same? | Track one object through a transformation. Leave a stable scale or landmark in view. | Does the viewer distinguish the changing quantity from the fixed one? |
| Why did events unfold this way? | Align a timeline with what each actor knew at each turning point. | What was known then, and what came to light later? |

## Connect a task to its calls and results

Use this when the viewer needs to connect a familiar action to work elsewhere.
If one captured action and its result settle the question, show those directly.

- **Where are we?** Keep a short, stable list of steps. Mark the active step
  and name the operation behind it. For a staged comparison, put the stages
  along the bottom. Mark the current stage, keep earlier answers in their
  slots and leave later questions open. The last frame doubles as a recap.
- **Who does the work?** For a sequence diagram, give each participant a
  fixed lane. Show calls in order from the step that causes them. Distinguish
  waiting from work that can continue after the user gets control. Make a
  skipped call explicit if viewers would expect it. An empty lane alone is
  ambiguous. Check the absence against evidence for that run.
- **What is true now?** Keep the relevant values visible, one per copy or
  file. Change a value when the write takes effect. A step finishing, a reply
  arriving and a value changing can be three different events. A progress
  indicator cannot establish that a write succeeded.

One useful layout puts steps on the right, calls on the left and saved values
along the bottom. Introduce the three places once. Highlight the current
step, draw any requests from its row to the relevant lanes in order, then
update only the values that changed. Use a label or line style to distinguish
background work. Leave the other values still. If text gets too small, open
one detail and return to the same positions. Keep captions clear of the strip.

### Why does the same command make different requests?

This storyboard adapts a recorded example. The command `flox activate` opens
a software environment. A generation is a saved version of that environment.
The counts are requests to a recording server in two runs of Flox 1.2.1 with
usage statistics disabled. Use the trace for the actual setup in your video.

| Direct attention | What to show | Why revisit the case? |
|---|---|---|
| “Follow step 3 to the file it writes.” | The first run makes three requests while the user waits. Step 3 saves generation 11 in `env.lock`, the file that selects the version. Show two more requests in the background. | Will repeating all seven steps repeat the requests? |
| “Same command, later that day. Watch the left side.” | Keep the seven steps. Mark the local copy as available and the daily check as already done. Leave the lanes empty. Show the recording server’s request list for both runs, five entries and zero. | Why does the selection step skip the fetch? |
| “Do we already have the revision saved in this file?” | Open step 3. Pair the saved revision with the condition in `ensure_generation_locked`, the selection function. The local copy contains that revision, so mark the fetch as skipped. Return to step 3. | What if a background check learns about a newer version? |
| “Watch the first two boxes on the next day.” | The local Git copy learns about 12. Hold the file and build at 11. Pause before revealing which version the next shell uses. Show 11, then show `flox pull`, the update command, moving the file and build to 12. | Which action changed the saved selection? |

Keep the revision and location in the evidence notes. Label shortened code
and captured data separately. A condition explains what can happen. A
recording or readback establishes what happened on a particular run.

## Other ways to make a decision visible

Pick the question the viewer could get wrong. These are illustrative staging
choices. Use the source's actual values, ordering and limits.

### Could an action still finish after Stop?

Keep a single proposed spreadsheet write and the same sheet in view. Mark
when the worker records permission to write. Replay with Stop just before
that instant, then just after. In this design, the first run sends no row.
In the second, the authorized write can still land. Now lose the reply.
Keep the row visible to the audience while the worker says “unknown.”
Ask which record the worker needs to read to settle it. Label a proposed
design throughout. Show one possible outcome without implying it is inevitable.

### Which candidate wins, and where does the search stop?

Use a table in evaluation order. A release needs three builds. Scan newest
first. Row 93 lacks a build, row 92 has a rejected build, and row 91 passes
all three checks. Stop there. Mark row 90 **unvisited**. A failed candidate
and an untested candidate mean different things. For a prediction, show the
inputs and conceal the verdicts, including the title and later highlights.

### Which part of this rule actually decides?

Line up a source condition with the corresponding row in a list of rules.
Suppose a record closes only when someone verifies a file's absence. Hold
“reported missing” fixed. Change just the verification flag. Highlight the
clause that stops matching. Follow the next rule and show the record still
open. Keep earlier rules and other inputs fixed. Label a reconstruction.

### Did a read quietly create something?

In a disposable example, show an unused path and the empty list returned by
a read. Could the read have created an empty database? Check the file
directly. Then explicitly initialize it and repeat the check at the same
path so the viewer can see what success looks like. Distinguish an absent
file from an empty file or a failed check. Limit the conclusion to the
path and time inspected.

### Does “accepted” mean the work is complete?

Use one time scale for the same failing task under two policies. Mark when
the caller hears back and when the work finishes. Freeze at the first
reply. Keep the reported result, saved version and running version visible.
If acceptance comes first, the saved version can advance while the running
one stays put. If validation comes first, the caller may wait and receive a
refusal. Label measured timing and a proposed alternative separately.

### What survived a timeout?

Open on the symptom. Rewind to the last confirmed event. Show a small table
with one row per possible interruption and three columns for the last
confirmed event, what could still exist and what to inspect next. A lost
reply can leave a completed write. Return to the symptom and inspect the
destination before deciding whether a retry is appropriate. Where the record
ends, leave the outcome unknown.

## How to set the stopping point

A viewer may need a deep answer at a broad altitude. For a manager deciding
whether to fund a backup site, follow one outage through both operating models.
Show lost orders, recovery time, ongoing cost and the uncertainty that could
reverse the choice. Stop before the details of replication.

For the engineer diagnosing that outage, keep the same order number. Animate
the acknowledgment, the interruption and the last stored copy. Show the
condition under which an order can be acknowledged before the backup has it.
Stop when the viewer can locate the check and predict the outcome. Use actual
source and logs for a real incident. These are illustrative story choices.

For a learner wondering why a shadow changes length, fix a stick in the ground.
Move a light, trace a ray past the tip, and let the learner predict where the
shadow will end before drawing it. A list of lighting terms adds little here.

## Make a hard scene earn its time

Try this short rehearsal. Pause **before** the surprising event. What is the
viewer likely to guess? Resume. Which exact mark, motion or comparison changes
that guess? If narration has to supply the entire answer, redesign the picture.
End with a nearby case the viewer can reason through independently when useful.

For a recommendation, name the action you advise. Give the strongest case
against **that action** real screen time. If you recommend another trial,
explain the cost of waiting or why collecting more data might not help.
When quoting rates, name the population the decision concerns. A share of
orders and a share of successful deliveries answer different questions.
State the observation that would change your mind. For an open decision, end
with the unresolved choice and its stakes. Do not silently decide it.

## Compare two explanations using one event

Start with one question both sources can answer. Record the source version,
time and visible evidence for each. Show the strongest useful moment in each
edit. A viewer should be able to see why a technique helps without relying on
the narrator's opinion. Distinguish original material from any annotation or
reconstruction you add. If the sources contain no comparable moment, state
that limit and narrow the comparison. An invented demonstration cannot show
what another production did.

For example, consider two lessons about a missing command. Use the actual
command and version numbers from the source when adapting this illustration.

| Question carried into the scene | What the viewer sees | What prompts the next scene |
|---|---|---|
| Why did the command fail after a download? | The first lesson labels two values. The laptop has seen the new version but will run the old one. | Would starting a new session change the result? |
| What does the new session use? | The second lesson keeps both values beside the terminal. An update warning appears. Pause on the typed command, then show it fail again. | Which action changes the saved version? |
| How do I know the fix worked? | Replay the update with the first lesson’s labels on the second lesson’s moving markers. Identify this as an annotation. Pause before showing the successful output. | What could I predict before the result appeared? |

Return to the original choice. For a quick diagnosis, the two labels may be
enough. For someone rehearsing the fix, showing the saved value throughout
lets them predict when the command will succeed. That is an editorial judgment.
Measuring how much people learned would require evidence from viewers.

## Introduce repeated examples

Give viewers a reason to watch the same action again. A shared case reduces
the work of remembering details only if the audience knows what stays fixed
and what changes. Keep labels consistent. If source films use different
identifiers, explain how the roles correspond before using the new names.

For example, a video about three teaching techniques could open with
“We’ll watch the same order three times. Look first for what changed, then
for the rule that caused it, and finally for evidence that it worked.”

| Technique | Show a complete example | Connect the finding to what follows |
|---|---|---|
| Replay the task | Submit the same order before and after a shipping change. Keep the basket and address visible. | “The delivery fee disappeared. Which rule removed it?” |
| Trace the decision | Return to checkout. Follow the basket total through the free delivery threshold. | “The rule predicts a zero fee. What did the customer actually pay?” |
| Inspect the result | Find that same order on the receipt and point to the delivery charge. | “The receipt confirms the prediction for this order. Use this check when the outcome matters.” |

Return to the opening questions with the answers visible. Use a transition
that fits the reasoning. A wipe, a numbered title or “next up” can signal a
change of scene but cannot tell the viewer why the next scene belongs.

## Across episodes

Keep a brief series record of shared examples, definitions, voice, layout,
source versions and corrections. Give each episode its own question and
enough orientation to stand alone. Carry a corrected assumption into every
affected script, drawing, caption, recording and index entry. Preserve prior
versions in a comparison. Reuse visual conventions without forcing the same
chapter order, duration or recommendation.

When comparing producers, hold the question, audience, sources and constraints
constant. Separate observations from preferences. Runtime measures length.
A useful measure of understanding is whether a viewer can answer the same new
question after each version. Report the sample, missing observations and limits.
