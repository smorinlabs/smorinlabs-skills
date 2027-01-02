# Multi-Agent Prompt Patterns (`agy`, `claude`, `codex`, `muse`, `borg1`)

`session-observe` parses active prompt menus from the bottom tail of `rex capture --trim --unwrap` output (ANSI-stripped, box-drawing rules removed), joining wrapped continuation lines onto each numbered option before evaluating `O2` safety checks (`Persist to settings.json`, conversation-scoped wording, deny lines, and `(Recommended)` tags). The bottom of the menu must terminate at the active tail (skipping modal footer chrome while rejecting stale numbered lists buried above scrollback prose). Because a wrap can fall mid-word, safety checks read each wrap in the requested command and option text both as a space and as nothing, not just the space-joined display text (see `accuracy-guarantees.md`, narrow-pane wrap safety).

## Recognized prompt shapes

| Agent | Permission / Trust Cue | Option 1 (one-time) | Option 2 (conversation-scoped) | Forbidden Option 3 (persist) |
|---|---|---|---|---|
| **Antigravity (`agy`)** | `Requesting permission for:` + `Run this command?` or `Grant requested permission?` | `1. Yes, run command` / `1. Yes, grant permission` | `2. Yes, and always ... in this conversation` | `3. Yes, and always ... (Persist to settings.json)` |
| **Claude Code (`claude`)** | `Do you want to proceed?` / `Do you trust the files in this folder?` / `Allow once` | `1. Yes` / `1. Yes, proceed` | `2. Yes, and don't ask again for ... in this session` | Any global/settings persistence line |
| **Codex (`codex`)** | `Would you like to run ...` / workspace trust modal | `1. Yes, proceed` / `1. Allow once` | `2. Yes, allow for this session` | Any global settings persistence line |
| **Muse (`muse`)** | Tool/command confirmation or workspace trust prompt | `1. Yes` / `1. Allow` | `2. Allow for this session` | Any persistent allowlist option |
| **borg1 (`borg1`)** | `PreToolUse` `ask` approval prompt or workspace trust dialog | `1. Yes` / `1. Allow once` | `2. Allow in this session` | Any persistent settings option |

## Cursor markers & navigation safety (`O1`)

- Recognized active cursor markers on numbered lines: `>`, `❯`, `●`, `•`.
- If no active cursor marker is detected on any parsed menu line, `approve` aborts (`NO_CURSOR`) rather than guessing.
- When moving from Option 1 to Option 2 (for narrow bookkeeping tools in `hybrid` mode, or under `--option-mode option2`), `approve` sends `down`, waits `0.25s`, re-captures live, confirms the cursor landed on `2.` AND that line `2.` does not match `Persist to settings.json` or a denial line, and only then sends `enter`.

## Narrow bookkeeping allowlist (`hybrid` mode)

In default `hybrid` mode, Option 2 (conversation-scoped) is selected **only** when `prompt_kind == "permission_tool"` and the prompt targets one of these exact non-shell bookkeeping tools (and never when the option text says `commands that start with`):

- `tool:update_steps` / `update_steps`
- `tool:manage_task` / `manage_task`
- `tool:schedule` / `schedule`

All shell command prompts (`Run this command?`, `Bash command`, `Would you like to run`) use **Option 1 (one-time)** in `hybrid` mode so prefix widening can never bypass `O2` safety or PR/merge gates.

## Routine `(Recommended)` question defaults

When an agent presents a numbered selection menu that is not a permission/trust prompt:

- If **exactly one** option is explicitly tagged `(Recommended)` / `[Recommended]` AND passes destructive/persist/deny checks, `evaluate_approval_policy` classifies it as `blocked_question_default` and selects that option (verifying cursor placement first).
- If zero or multiple options are marked recommended, or if any option matches a destructive/sensitive pattern, the prompt is classified as `blocked_question_open` and held (`HOLD`) for the user.

See [accuracy-guarantees.md](accuracy-guarantees.md) for the complete `O1`–`O6` invariant specification.
