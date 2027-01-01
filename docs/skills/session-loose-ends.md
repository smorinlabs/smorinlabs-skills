# session-loose-ends

The acting sibling of `session-recap`: instead of the full orientation story,
it sweeps the session for what's dangling and cleans it up with per-item
consent. Four evidence classes: working-state artifacts (uncommitted/unpushed
work, stashes, stale worktrees, scratch files), running or zombie processes
(uncollected background tasks, lingering Codex companion jobs, stale watch
loops), promises made in the conversation but never done, and light
project-tracking drift (stalled `[~]` rows, work never checked off — deep
drift hands off to `project-audit`). Every finding is reported with its
evidence and a recommendation in three directions — 🟢 Clean now (with why it's
safe), 🟡 Not yet — gated on <what> (with what gates it), or 🔒 Keep (with why it should survive) — then confirmed one at a time
via the `question-walkthrough` engine, executed, and verified ("no change" is
a failure to investigate, never success).

A quiet availability check loads Brot guidance only on machines with Brot.
A worker can report completion to the owner, including when a hook or
handoff was missed. On clients with `handoff-v1` the worker can also request
responsibility for specific Git objects. Strict ownership leaves cleanup to
the owner. Balanced ownership accepts a sole owner's assignment or a recorded
user instruction. Permissive ownership also accepts an evidence-backed claim.
Consent, fresh Git evidence, and independent safety checks still apply.
Tracked artifacts stay under Brot. An unavailable registry, a stale plan,
or a refusal leaves the item in place. The user must approve orphan adoption
separately. A cleanup warning identifies ignored files that would be lost.

Findings are *gathered* by evidence source but *reported* by what's owed, in
four ID'd sections split by whether the skill can act: 🧹 cleanup pending and
📌 committed-but-not-done feed the per-item walkthrough, while ❓ decisions
pending and 💡 suggested-but-not-committed are printed report-only — each with
a real recommendation and a copy-pasteable handoff (`question-walkthrough`,
`project-add`), because the skill can't decide for the user or accept its own
suggestions, and dropping them is how they evaporate. 📌 versus 💡 is settled
by the record, not by merit: no quotable assent means it's a suggestion. IDs
(`C1`, `W2`, `D1`, `S3`) double as reply shorthand — `C1 C2 yes, W1 skip` —
and the close-out table accounts for every one of them.

After the close-out table comes a 🚪 session close-out for this session only:
done · needs a decision · not done, and a verdict that leans toward closing —
✅ close this session, 🟡 main work done (each leftover is shown as what it
is, why it matters, and a recommended answer: do here, spin off to a new
session, capture in `PROJECTS.md`, a commit, a GitHub issue, or Linear, or
ignore), or 🔵 continue.

**Triggers on:** "any loose ends?", "anything to clean up?", "what's dangling
here?", "tie this off", returning to a thread wanting only the actionable
state. Not "catch me up" (that's `session-recap`, which stays read-only) and
not auditing all open Rex sessions and windows across the machine
([session-sweep](session-sweep.md)).
Use [Session Park](session-park.md) to preserve an unfinished project, verify backups and leave one recovery record before optional cleanup.

**Arguments:** none.

## Install

| Mode | When | How |
|---|---|---|
| Plugin (recommended) | You just want to use it | `/plugin install session@smorinlabs-skills` |
| Dev symlink | You want to tweak/iterate | `git clone https://github.com/smorinlabs/smorinlabs-skills` then `ln -s "$(pwd)/smorinlabs-skills/plugins/session/skills/session-loose-ends" ~/.claude/skills/session-loose-ends` |
| Direct copy | No marketplace access | copy `plugins/session/skills/session-loose-ends/` into `~/.claude/skills/` |

**Codex:** install from a terminal:

```sh
codex plugin marketplace add smorinlabs/smorinlabs-skills
codex plugin add session@smorinlabs-skills
```

**Antigravity (`agy`):** install the `session` plugin directly:

```sh
agy plugin install https://github.com/smorinlabs/smorinlabs-skills/tree/main/plugins/session
```

For development, link the cloned skill into `~/.agents/skills` (shared by Codex,
Antigravity, and borg1; borg1 also loads `~/.borg1/skills`).

## Example session

> "Back on this thread — any loose ends?"
> → Sweep finds: 2 uncommitted files (evidence: `git status`), 1 zombie Codex
> job (evidence: `status` sweep), 1 promise ("I'll add the test later" —
> never done), PROJECTS row `[~]` for shipped work, 1 unanswered design
> question, 1 idea floated and never taken up. Reports them as C1–C3 / W1 /
> D1 / S1: cancel the zombie (🟢), keep the dirty experiment file (🔒
> mid-experiment), flip the row (🟢) — then D1 and S1 print report-only with
> `▶ Prompt` to settle decisions and capture ideas. Walks the actionable
> IDs, executes approvals, verifies, closes with every ID accounted for.
