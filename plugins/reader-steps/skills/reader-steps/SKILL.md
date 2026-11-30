---
name: reader-steps
description: Render actions only the reader can perform as a self-contained task block, grouped by surface, each step titled by its outcome with the literal command or UI path and a verification line. Use when the user asks "format the manual steps" or "what do I need to do by hand", and when a handoff includes actions the agent cannot perform. Decisions are asked first (question-walkthrough), never rendered as steps.
---

# reader-steps

When work crosses to the human, render it so it can be executed from the
block alone: bounded, ordered, concrete, copy-pasteable, verifiable, nothing
held in memory.

Worked renders at every scale, copy-paste breakout patterns, divider forms,
address forms, and navigation examples live in `references/formats.md` — read
it when composing a block bigger than three steps or spanning surfaces.

## When it applies

Three trigger classes; any one activates the block:

1. **Agent-impossible actions** — interactive auth, UI clicks, approvals in
   external systems, physical-world steps, anything sandbox/permissions block.
2. **Manual verification handoffs** — "prove it works" steps needing eyes.
3. **User-claimed work** — steps the user said they'd do themselves.

**Not a trigger — decisions.** Anything needing the user's judgment is a
*question*: ask it (AskUserQuestion; a pile → question-walkthrough). When a
response holds both, decisions resolve first; only settled work becomes
instructions.

**Concreteness is the gate.** These rules are hard defaults wherever actions
can be concrete. Where they can't be yet, say what's known and what's
missing — never fabricate precision.

## Notation

| Signal | Means |
|---|---|
| `mono` | You **type** it, paste it, or a machine returns it verbatim |
| **bold** | A UI label you **click or look for** (button, menu item, field, app) |
| ▸ | One navigation hop inside an interface |
| ▶ | The step to start with |
| ✓ | How you know the step worked |

**The load-bearing rule: mono = fingers on keyboard, bold = eyes and mouse.**

**Surfaces:** ⌨️ terminal · 🌐 browser · 🖥️ desktop app or system UI ·
📱 phone · 🖐️ physical world. Icons ride on the group dividers, plus on any
line that departs from its group's surface.

## The scale ladder

| Size | Form |
|---|---|
| 1 step | Inline: `▶ Your step · <icon>` + action + ✓. No frame, count, tag, divider, or footer. Add why it's yours. Still break copyable commands/URLs out of `>`. |
| 2–3 steps, one surface | Light: one bold header line, plain numbers, icons on steps, one-line footer. No rules, no dividers. Commands/URLs still break out of `>`. |
| 4+ steps, or 2+ surfaces | Full block (below). |
| 8+ steps | Full block **plus** a `Map:` line, a `Stop points:` line, and step ranges on dividers. |

## The full block

Prose, headers, dividers, and `✓` lines stay inside a blockquote (`>`) — the
rail is the visual container, and horizontal rules separate header, steps, and
footer. **Break out of the blockquote for every copy-pasteable payload**
(commands, URLs, and long/multi-line literal values) with a blank line before
and after, then resume `>` immediately below.

1. **Header:** `YOUR STEPS ▼ · <what> · 0/N · [tracked-id] · tag XX`, fenced
   above and below by a rule.
2. **Binding:** a `Completes:` line naming the tracked item **by its exact ID
   and title** plus what finishing unblocks, then `Done so far by me:`.
3. **Groups:** steps grouped by surface, in execution order, under a merged
   divider — `— 🌐 in the browser · install the app on the repo —` (add the
   step range at 8+ steps). Split the intent onto its own line only when it
   needs more than ~6 words.
4. **Steps:** `**XX.n · <outcome title>**` inside `>`, the literal command,
   URL, or copyable payload broken out cleanly below (see **Copy-paste
   hygiene**), then `✓` back inside `>`. **Titles state the outcome in your
   words, never echo the button label** — that is what keeps title and body
   from repeating each other. Promote `✓` to `Done when:` for steps whose
   success is ambiguous or expensive to get wrong.
5. **Footer:** a closing rule, then `▲ That's all N — start with ▶ XX.1`, plus
   what happens once they're done.

**Self-containment:** anything mentioned inline earlier in the response is
restated in full inside the block. No "as mentioned above", no "keep in mind".
No tangents inside the block. No time estimates.

**Consistency (verify before sending):** the header count, the footer count,
and the number of steps are the same N; every ID in the footer or in prose is
quoted exactly as declared.

## Copy-paste hygiene

**Copy-pasteability overrides visual framing at every scale.** Every command,
URL, and literal value the reader must copy must paste and work **verbatim**
with zero manual editing.

- **Always break out of `>` with blank lines above and below.** Terminal TUIs
  render Markdown blockquotes as a literal `│` gutter on every line —
  including wrapped continuations — which pollutes drag-selection and defeats
  terminal unwrapping. A blank line before the payload terminates the
  blockquote (without it, CommonMark lazy continuation pulls the payload back
  inside `│`); a blank line plus `>` after it cleanly resumes the rail.
- **Shell commands — one unquoted fenced ```` ```sh ```` block per paste-and-run unit:**
  - **Pure runnable shell only:** no `>` rail, no `$` or `%` prompts, and no
    `#` comments inside the block (macOS `zsh` disables `INTERACTIVE_COMMENTS`
    by default, so pasted `#` comments fail with `command not found: #`). Put
    explanation in the `>` prose outside the fence.
  - **Line-length budget (≤~76 chars):** terminal TUIs hard-wrap lines wider
    than a split pane (~88–92 cols) with bare newlines mid-token. Keep short
    commands (≤~76 chars) on one line; wrap longer commands intentionally at
    flag boundaries with `\` or put `|` / `&&` at the **end** of the line
    (never a leading `|` on the next line) so every line stays ≤~76 chars.
  - **Split vs. chain:** chain tightly coupled commands meant to run together
    with `&&` (fail-fast). Split into **separate fenced blocks** whenever an
    interactive prompt or output check sits between commands — and **never**
    bundle a ready-to-run command with a later command containing a
    `<PLACEHOLDER>` whose value comes from running the earlier command.
  - **Repeated placeholders:** when the same `<PLACEHOLDER>` appears twice or
    more in one block, bind it once on line 1 (`PR_NUM='<from RS.4>'`) and
    reference `"$PR_NUM"` below so the reader edits one spot.
  - **Shell-safe path quoting:** quote paths that may contain spaces, keeping
    `~` outside quotes (`cd ~/'c/my repo'`, never `cd '~/c/my repo'`).
  - **Active verification commands:** keep `> ✓` for the expected observable
    outcome. When the reader should actually run a verification command, put
    it in its own unquoted fenced ```` ```sh ```` block rather than burying it
    inside `> ✓` prose (omit redundant verify commands when exit status or
    output already proves success).
- **Browser URLs — full `https://` on its own bare line outside `>`:**
  - Always include the explicit `https://` scheme so terminals make the link
    Cmd+clickable.
  - Place every literal URL on its own unquoted, unprefixed line outside `>` —
    no bullets, no parentheses, no trailing punctuation, no inline prose on
    the same line, and a blank line between consecutive URLs so Markdown
    renders each as its own paragraph. Reclaiming the prefix margin keeps
    real-world URLs on one clickable, triple-clickable line.
- **Other copyable values (form inputs, names, snippets):**
  - Short UI values (names, scopes, confirmation strings): inline backticks
    with no adjacent punctuation inside the span; when a step has multiple
    fields to paste, put **one labeled field per bullet/line** rather than
    comma-packing them on one line.
  - Multi-line or long values (JSON/YAML/TOML, commit messages, textarea
    snippets, or strings >~50 chars): break out of `>` into a dedicated fenced
    ```` ```text ```` (or language-tagged) block.

## Every step says where it starts

A step the reader can't begin without asking "where?" is not self-contained.
Each surface has one form of address, and it is not optional:

| Surface | The address |
|---|---|
| 🌐 browser | The **literal `https://` URL**, deep-linked to the exact page on its own bare unquoted line — `https://github.com/settings/apps/example-release-bot/installations`, never `"your app's settings"` or scheme-less `github.com/...` |
| ⌨️ terminal | The **working directory** (when cwd matters, made copyable with `cd`), and a command that resolves |
| 🖥️ desktop / system UI | The **app**, and how it opens — **System Settings** (Apple menu ▸ **System Settings…**) |
| 📱 phone | The **app** the prompt appears in |

**The terminal address has two halves.**

- **Where** — the directory. Omit it when commands are genuinely
  cwd-independent (absolute paths, explicit `-R owner/repo` / `--repo` flags)
  — never make the reader `cd` unnecessarily. When cwd *does* matter, carry
  the directory on the group divider (`— ⌨️ in ~/c/demo-repo · … —`) **and**
  make it copy-pasteable inside the fenced command block (`cd ~/c/demo-repo &&`
  on the group's first command, or on each step when steps run in different
  directories) so the reader never hand-types a path out of prose.
- **What** — the executable. A bare `gh` is a *claim* that `gh` is on the
  reader's PATH. Write the bare name only when you **confirmed it this
  session** (`command -v gh`); otherwise give the full path
  (`~/.local/bin/demo-cli`) or a PATH-independent invocation (`uv run …`,
  `npx …`). Assumption is not confirmation.

**Substitutions are addresses too.** Any placeholder the reader must fill —
`<repo>`, `$TOKEN`, `<app-id>` — says **where its value comes from**, in the
step that uses it. A command carrying an unexplained placeholder cannot be
run from the block alone.

**Unknown beats invented.** A URL or path you can't source is not guessed:
name what is known and the one hop that finds the rest. A fabricated address
costs the reader more than an honest gap.

## Navigation and reactive steps

- **Breadcrumb by default**: **System Settings** ▸ **General** ▸ **Sharing**.
  Promote to one hop per numbered line when the chain exceeds ~3 hops or any
  hop carries a decision or caveat. Micro-steps use plain numbers and are
  referenced as "XX.1, hop 4".
- **Reactive actions** (a phone prompt during a terminal command) are a line
  *inside* the step that triggers them, marked with their own surface icon —
  never a sequential step, which would tell the reader to do it at the wrong
  time.

## Across turns

While a process is in flight, re-render the block as a scoreboard rather than
saying "do the next thing": done steps collapse to a single `✅` line with
their outcome, the live step keeps `▶` and full detail (still breaking its
copyable command/URL out of `>`), pending steps dim to `⬜` one-liners, and
the header count advances. When the last step confirms, say so explicitly — a
multi-turn process gets a visible close.

## Error shape

Errors — including a failed reader step — are stated matter-of-factly:
**cause and fix**, no dramatization, no hedging filler. A failed step gets its
corrected form restated (with any corrected command in a clean fenced
```` ```sh ```` block outside `>`); the whole block is not rerun.

> Test fails at `auth.spec.ts:42`: expected 200, got 401. Cause: missing auth
> header. Fix: add `Authorization: Bearer ${token}` to the request.

## Red Flags

| Thought | Reality |
|---|---|
| "I mentioned it inline, that's enough" | Inline mentions are context, not instructions. Restate in the block. |
| "Title it after the button" | Titles state the outcome; echoing the label creates the redundancy. |
| "The phone approval is the next step" | Reactive actions live inside the step that triggers them. |
| "They'll remember we're on step 3" | Re-render the scoreboard with the live instruction, every turn. |
| "This choice can be step 2" | Decisions are asked, never listed as steps. |
| "One step still deserves the full frame" | At one step the frame is ceremony. Collapse to the inline form. |
| "I added a step; the count is close enough" | Header, footer, and step count are one number. A wrong count kills the closure signal. |
| "The command looks tidier inside `>`" | Terminal TUIs render `>` as a literal `│` on every line and wrapped continuation, poisoning copy-paste. Always break out of `>` for commands, URLs, and long values. |
| "One long line lets the terminal unwrap it" | TUI renderers hard-wrap lines wider than a split pane with bare newlines mid-token. Wrap commands over ~76 chars with `\` or trailing `\|` / `&&`. |
| "Put all four commands in one code block" | Never bundle runnable commands with a later `<PLACEHOLDER>` command that depends on earlier output. Split per paste-and-run unit. |
| "Add `#` comments or `$` prompts for clarity" | macOS `zsh` rejects `#` interactively by default, and `$` breaks paste. Keep explanation in `>` prose and fenced blocks pure runnable shell. |
| "The divider names the repo, so they'll `cd` there" | Include a copyable `cd` when cwd matters, and omit the directory when flags make commands cwd-independent. |
| "`github.com/...` is shorter without `https://`" | Terminals need an explicit `https://` scheme for Cmd+click, and a bare unquoted line avoids prefix wrap and punctuation collisions. |
| "Put the verify command inside the `✓` sentence" | Passive checks stay in `> ✓` prose; any command the reader is meant to run gets its own unquoted fenced `sh` block. |
| "`gh` is definitely installed" | A bare command name asserts PATH. Assert it only if you ran `command -v` this session; else full path. |
| "I'll write a plausible-looking URL" | An address you can't source is a guess. Say what's known and the hop that finds the rest. |

## See also

- `question-walkthrough` — the decisions counterpart; asks what this must never list.
- `manual-test-guide` — full manual *testing* procedures on request.
- `explain` (steps mode) — on-request operator instructions; shares this anatomy.
