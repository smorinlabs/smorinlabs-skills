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
  ends, report the agent's state and stop.
- **`until_done`:** no time limit; start another cycle after each `active`. On
  `idle`, check completion with the sibling `session-observe` helper: `resolve
  --state-file <private file> --session <session_id> --window <window_id>`, then
  `check-done` on that file. Stop when it reports the work done, and give its
  evidence. An idle prompt alone is not completion.
- Both stop when the agent exits or its pane closes. Recheck once before
  reporting `gone`, because one failed Rex read looks the same.
- If the user asks to stop watching, end the background command.
