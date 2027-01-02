# session-handoff

The forward-facing sibling of `session-recap` and `session-loose-ends`: instead
of orienting you in the current session or cleaning it up, it **packages the
current session into a self-contained handoff** that a brand-new, zero-context
session — often on a *different machine* — can act on cold. Its governing
assumption is that the reader inherits nothing: no scrollback, no compacted
summary, no shared paths. So every fact is stated in full, every path appears
both repo-relative (canonical) and absolute (a labeled same-machine
convenience), and the **portability preflight sits above all content** — because
the load-bearing failure of a handoff is not a stale path but **uncommitted work
that does not exist on the other machine.**

It **scopes to an outcome first** — infers the likely goal(s), shows them, and
confirms or asks (one question, several, or none by confidence) before
generating — then filters the whole handoff to that goal, stating what's out of
scope. It carries the seven content classes, the highest-value of which is the
tacit context that dies on compaction: decisions and *why*, constraints, and
**rejected approaches and why (so the new session doesn't re-derive a dead
end)**. Since v0.6.0 it also **carries the essence instead of just linking it**:
every load-bearing artifact (plan, design, spec) is vetted — exists · committed
· substantive — and distilled into an inlined plan skeleton, with a
`Self-contained: ✓/⚠` verdict on the Outcome line, so the handoff never
silently inherits a missing, untraveled, or stub referenced doc (its quality
would otherwise be `min(handoff, doc)`). Delivery adapts to size: short
handoffs print an inline prompt block; involved ones write a `docs/handoffs/`
file plus one launch line. Evidence gathering reuses `session-recap`'s `transcript_digest.py` via a
verified symlink-safe recipe — auto-detecting Claude Code
(`$CLAUDE_CODE_SESSION_ID`), Antigravity (`ANTIGRAVITY_AGENT=1`,
`$ANTIGRAVITY_CONVERSATION_ID`, reading
`~/.gemini/antigravity-cli/brain/<id>/.system_generated/logs/transcript.jsonl`),
and borg1 (`$BORG1_SESSION_FILE` / `$BORG1_SESSION_ID`, reading
`~/.borg1/sessions/<id>.jsonl`) — and records a one-line effectiveness note each
run when opted in. Launch lines cover pasting into a fresh session across tools
as well as direct interactive launches (`agy -i "<handoff>"`,
`borg1 -i "<handoff>"`) and in-place resume (`agy --conversation <id>`,
`borg1 --resume <id>`).

**Triggers on:** "hand this off", "write a handoff", "start a fresh/new session
with this context", "continue this in a new window/session", "pick this up on
another machine", "pass the baton". Not backward orientation ("where was I" —
that's `session-recap`), not in-place cleanup (`session-loose-ends`), not moving
this same conversation to another Rex session (`session-move`), and not
orchestrating a multi-link Rex chain (`session-chain`).
**Arguments:** `--file` / `--inline` force the delivery mode; an optional
free-text outcome hint seeds scoping.

With Brot installed, the skill can include local ownership hints and who is
expected to finish cleanup. The repository URL, branch and commit travel with
the brief. Object and session IDs apply only on the originating machine.
The brief tells the worker how to report completion or leave a written
handoff when tracking is unavailable.

## Install

| Mode | When | How |
|---|---|---|
| Plugin (recommended) | You just want to use it | `/plugin install session@smorinlabs-skills` |
| Dev symlink | You want to tweak/iterate | `git clone https://github.com/smorinlabs/smorinlabs-skills` then `ln -s "$(pwd)/smorinlabs-skills/plugins/session/skills/session-handoff" ~/.claude/skills/session-handoff` |
| Direct copy | No marketplace access | copy **both** `plugins/session/skills/session-handoff/` and `plugins/session/skills/session-recap/` into `~/.claude/skills/` — the handoff reuses the recap skill's `transcript_digest.py`, so copying it alone leaves the digest missing |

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

> "Wrap this up — I want to finish it on my laptop tomorrow. Hand it off."
> → Scopes: infers the goal ("finish the session-handoff skill and merge it"),
> shows it, confirms. Gathers: transcript digest, repo identity (origin, branch
> `feat/session-handoff` @ SHA), portability preflight — flags **2 unpushed
> commits** ("push or they won't exist on your laptop"). Composes the handoff
> filtered to that goal, with the plan doc and PR link as sources of truth and
> the "why we reuse the sibling script" decision under tacit context. It's
> involved, so it writes `docs/handoffs/2026-07-22-session-handoff.md` and prints
> the launch line — *Start a new session in the repo and paste: `Read
> <abs-path> and continue.`* — plus a reminder to commit the doc so it travels.
