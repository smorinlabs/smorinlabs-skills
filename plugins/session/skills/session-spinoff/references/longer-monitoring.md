# Longer monitoring

For `monitor: "duration"` (`--monitor-for`) and `monitor: "until_done"`
(`--monitor-until-done`). Finish the kickoff watch in step 9, report it (step
10), then keep watching in the background so session A stays usable:

```bash
uv run --script "$PLAN" watch --session <session_id> \
  --block <block_ids[0]> --expect-dir <launch_dir> --agent <agent> \
  --timeout <seconds left, or 3600> --interval 15 --idle-threshold 120 \
  [--since-hash <screen_hash of the last result you handled>]
```

- Run it with the host's background command support; its exit wakes you. On a
  host without that, run bounded foreground cycles and say that session A is
  occupied until they end.
- Handle each result by the rules in step 9, with the same approval boundary, then
  start the next cycle. Pass `--since-hash` so a screen you already handled or
  reported stays quiet until it changes. Report each question for the user once.
- **`duration`:** `monitor_seconds` counts from launch, kickoff included. When it
  ends, report the agent's state and stop. Cap every cycle at the time left.
- **`until_done`:** no time limit; start another cycle after each `active`.
  Check completion on `idle`, and also on `active` when `idle_seconds` is 120 or
  more, because `--since-hash` hides the idleness of a screen already handled.
- **Checking completion:** an idle prompt alone is not completion. Run the sibling
  `session-observe` helper: `resolve --state-file <private file> --session
  <session_id> --window <window_id>`, then `check-done` on that file. Stop when it
  reports the work done, and give its evidence. Its gate also demands cleanup,
  which the brief does not, so stop too when both of these hold:
  - its only blocking reasons are the worktree, branch, PR, or brot objects this
    spinoff was meant to leave, never uncommitted files or a degraded check;
  - you confirmed the brief's own definition of done against live state, such as
    a pushed branch and an open PR with the requested change.

  Then report the work as done and list separately what still needs cleanup.
- Both stop when the agent exits or its pane closes. Recheck once before
  reporting `gone`, because one failed Rex read looks the same.
- Both also stop after two `unreadable` results in a row. Never check completion
  on one: report that the agent's state is unknown, with the jump command.
- If the user asks to stop watching, end the background command.
