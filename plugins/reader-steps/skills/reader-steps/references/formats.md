# Worked renders

Every form the block takes, at each point on the scale ladder. Copy the shape,
not the content. Notice how `>` stays on prose, headers, dividers, and `✓`
lines, while every copy-pasteable command, literal `https://` URL, and long
paste payload breaks out of `>` with a blank line above and below.

## One step — inline form

> **▶ Your step · ⌨️** Mint a Claude OAuth token — it needs an interactive
> terminal the agent doesn't have.

```sh
claude setup-token
```

> ✓ prints a token starting `sk-ant-oat…`; paste it back and I'll set the
> repo secret.

No frame, no count (`1 of 1` is noise), no tag, no divider, no footer. What
survives: it's yours (▶), where (icon inline — no divider to carry it), what
(in a clean unquoted code block), how you know, and why it's yours.

## Two to three steps, one surface — light form

> **YOUR STEPS ▼ · 0/2**
> Done by me: the CI workflow is committed and pushed.
>
> **▶ 1 · ⌨️ Get a token**

```sh
claude setup-token
```

> ✓ prints `sk-ant-oat…`
>
> **2 · ⌨️ Paste the token back here** so I can set `CLAUDE_CODE_OAUTH_TOKEN`
> ✓ I confirm the secret landed
>
> Start with ▶ 1.

Rules and dividers drop out; one bold header line and a one-line footer carry
the frame. Plain numbers — a tag disambiguates across turns and concurrent
blocks, and at this size there is nothing to disambiguate from. Surface icons
move onto the step lines, and the runnable command still breaks out of `>`.

## Four or more steps, or two or more surfaces — full block

> ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
> **YOUR STEPS ▼ · release-bot · 0/4 · `[P26-T03]` · tag RB**
> ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
> **Completes:** `[P26-T03]` "Wire release-bot for demo-repo" (PROJECTS.md) —
> closing this unblocks the first automated release PR.
> **Done so far by me:** workflow committed, App drafted.
>
> — 🌐 in the browser · install the app on the repo —
>
> **▶ RB.1 · Give the App access to the repo**
> Open:

https://github.com/settings/apps/example-release-bot

> Click **Install App** ▸ select **example-org/demo-repo**
> ✓ repo settings list the app
>
> — ⌨️ in `~/c/demo-repo` · add the secrets, then trigger —
>
> **RB.2 · Store the key in 1Password**

```sh
cd ~/c/demo-repo &&
  op item create --category "API Credential" \
    --title release-bot-key --file key.pem
```

> ✓ prints the item UUID
>
> **RB.3 · Put the key in the repo's secrets**

```sh
gh secret set RELEASE_BOT_KEY \
  --repo example-org/demo-repo < key.pem
```

> 📱 if prompted: approve the **GitHub** push notification on your phone
> ✓ exits 0
>
> **RB.4 · Make the workflow run once**

```sh
git commit --allow-empty -m "chore: trigger" && git push
```

> ✓ green **release-please** check on the commit
> ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
> **▲ That's all 4 — start with ▶ RB.1.** When RB.4 is green, I cut the
> release PR.

Note RB.1: the literal `https://` URL breaks out onto its own bare line so
Cmd+click and triple-click copy work without `│`, bullets, or punctuation.

Note RB.2: `cd ~/c/demo-repo &&` starts the group's first fenced block so the
reader never hand-types a directory from the divider, and the `op` command
wraps intentionally at ≤76 chars so narrow split panes never slice it
mid-token.

Note RB.3: the phone approval is a reactive line *inside* the step that
triggers it, not a fifth sequential step.

## Eight or more steps — map and stop points

Adds three things to the full block: a `Map:` line (a one-glance table of
contents, so the job reads as finite), a `Stop points:` line (where the reader
can walk away safely — an unbroken long block silently implies "all of this,
now"), and step ranges on the dividers so the map's references land.

> ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
> **YOUR STEPS ▼ · new-mac bootstrap · 0/12 · `[P08-T02]` · tag NM**
> ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
> **Completes:** `[P08-T02]` "Bootstrap the new laptop" — after this,
> `just update` runs clean on the new machine.
> **Done so far by me:** dotfiles pushed, Brewfile exported.
> **Map:** 🖐️ NM.1–2 hardware · 🖥️ NM.3–4 system · ⌨️ NM.5–8 install ·
> 🌐 NM.9–10 auth · 📱 NM.11 approve · ⌨️ NM.12 verify
> **Stop points:** you can stop after NM.8 or NM.11 and resume cold.
>
> — 🖐️ at the machine · NM.1–2 · get it powered and online —
>
> **▶ NM.1 · Wire it for setup**
> Power adapter and Ethernet — Wi-Fi setup over a captive portal is the
> usual failure.
> ✓ charging indicator on, link light active
>
> *(… groups continue: 🖥️ system settings, ⌨️ toolchain, 🌐 auth, 📱 approve …)*
>
> — ⌨️ in `~/c/dotfiles` · NM.12 · verify —
>
> **NM.12 · Prove the machine is converged**

```sh
cd ~/c/dotfiles && /opt/homebrew/bin/just update
```

> ✓ ends with "All tools and configurations updated"
> ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
> **▲ That's all 12 — start with ▶ NM.1.** Tell me when NM.12 is green.

## Divider forms

| Form | Use |
|---|---|
| `— 🌐 in the browser · install the app on the repo —` | **Default.** Merged: one line, intent inside the rule. |
| `— 🌐 in the browser · NM.9–10 · authorize the CLIs —` | 8+ steps: adds the range the map references. |
| `— 🌐 in the browser —` then `Install the app and confirm access:` | Only when the intent needs more than ~6 words. |

## Step interior

**Default** — outcome title in `>`, copyable payload broken out below, `✓` in `>`:

> **RB.1 · Give the App access to the repo**
> Open:

https://github.com/settings/apps/example-release-bot

> Click **Install App** ▸ select **example-org/demo-repo**
> ✓ repo settings list the app

**Escalation** — `Done when:` first, for steps whose success is ambiguous or
expensive to get wrong:

> **RB.1 · Give the App access to the repo**
> **Done when:** the repo's settings list the app under **Installed GitHub Apps**
> Open:

https://github.com/settings/apps/example-release-bot

> Click **Install App** ▸ select **example-org/demo-repo**

Titles echoing the button label (`Install the App` above a line reading
`▸ **Install App**`) are the redundancy this rule exists to prevent.

## Copy-paste patterns

**Long commands (>~76 chars) — wrap cleanly with `\` and trailing `|` / `&&`, split on interactive prompts or distinct units:**

> **▶ RS.1 · Push the repo Actions secrets from 1Password**

```sh
~/.local/bin/repo-secrets set \
  --repo example-org/demo-repo \
  --app release-please \
  --app contributors-please
```

```sh
VALUE=$(/opt/homebrew/bin/op read --no-newline \
  "op://Vault/EXAMPLE_CI_API_KEY/credential") &&
  printf '%s' "$VALUE" |
  gh secret set EXAMPLE_CI_API_KEY -R example-org/demo-repo
```

> 🖥️ Approve the macOS 1Password Touch ID prompt when it appears.
> ✓ Both commands exit 0; optional check (lists all expected secrets):

```sh
gh secret list -R example-org/demo-repo
```

Note how `VALUE=$(…) &&` guards `gh secret set` if `op read` fails, `&&` and
`|` sit at the **end** of their lines (never a leading `|` on the next line),
every line stays ≤76 chars, there are no `#` comments or `$` prompts, and the
active verify command gets its own clean block instead of sitting inside
`> ✓` prose.

**Placeholder dependencies — split ready-to-run commands from placeholder follow-ups, and bind repeated placeholders once:**

> **RS.5 · Merge the Release PR and list triggered publish workflows**
> `<PR_NUM>` is the pull request number printed by RS.4.

```sh
PR_NUM='<PR_NUM>'
gh pr checks "$PR_NUM" -R example-org/demo-repo --watch &&
  gh pr merge "$PR_NUM" -R example-org/demo-repo --merge &&
  gh run list -R example-org/demo-repo --limit 6
```

> ✓ PR merges and `gh run list` shows the new `publish.yml` and `release.yml`
> runs (watch both finish green before proceeding).

> **RS.9 · Switch to OIDC and rerun container publish**
> First update the variable, remove the bootstrap secret, and list recent runs:

```sh
gh variable set CRATES_IO_TRUSTED_PUBLISHING \
  --body true -R example-org/demo-repo &&
  gh secret delete CRATES_IO_TOKEN -R example-org/demo-repo &&
  gh run list --workflow=publish-container.yml \
    -R example-org/demo-repo --limit 3
```

> Then rerun the failed run using its numeric `<RUN_ID>` from the list above:

```sh
gh run rerun <RUN_ID> -R example-org/demo-repo
```

> ✓ The rerun finishes green on `publish-version` and `promote-latest`.

**Browser form-fill with multiple URLs and copyable UI values:**

> **RS.6 · Authorize Trusted Publishing on each crate**
> Open each settings URL:

https://crates.io/crates/demo-core/settings

https://crates.io/crates/demo-cli/settings

> On each page:
> 1. Scroll to **Trusted Publishing** ▸ click **Add** ▸ choose **GitHub Actions**
> 2. Fill in the fields:
>    - **Repository owner:** `example-org`
>    - **Repository name:** `demo-repo`
>    - **Workflow filename:** `publish.yml`
>    - **Environment:** `crates-io`
> 3. Click **Save**
> ✓ Both pages list `example-org/demo-repo` under **Trusted Publishing**.

**Multi-line or long paste value (textarea, JSON, config snippet) — break out into a fenced block:**

> **WH.2 · Paste the webhook filter payload**
> In the **Payload template** textarea, paste:

```json
{
  "event": "release.published",
  "repository": "example-org/demo-repo"
}
```

> Click **Save webhook**
> ✓ Test delivery returns HTTP 200.

## Addresses

**Cwd-independent commands → omit the directory.** When every command passes
explicit flags (`-R example-org/demo-repo`) or absolute paths, do not invent
a working directory on the divider or force `cd`:

> — ⌨️ in the terminal · configure repo secrets —

**Shared directory (cwd matters) → divider names it, first block makes `cd` copyable.**
Include `cd` once at the top of the group's first command block (quoting paths
with spaces, keeping `~` outside quotes: `cd ~/'c/my repo'`):

> — ⌨️ in `~/c/demo-repo` · add the secrets, then trigger —

```sh
cd ~/c/demo-repo &&
  gh secret set RELEASE_BOT_KEY < key.pem
```

**Mixed directories → each step carries its own copyable `cd`**, and the
divider stays generic:

> — ⌨️ in the terminal · publish from two repos —
>
> **▶ PB.1 · Cut the library release**

```sh
cd ~/c/mylib && uv build && uv publish
```

> ✓ the new version appears on PyPI
>
> **PB.2 · Point the app at it**

```sh
cd ~/c/myapp && uv add mylib@latest
```

> ✓ `uv.lock` shows the version from PB.1

**Executable not confirmed on PATH → give the full path.** Both forms are
correct; the difference is whether you checked:

| Write | When |
|---|---|
| `gh secret set …` | You ran `command -v gh` this session and it resolved |
| `~/.local/bin/demo-cli list` | You didn't check, or the tool ships outside the usual PATH |
| `uv run ruff check .` | A runner makes PATH irrelevant — prefer this when one exists |

**Placeholders say where their value comes from**, in the step that uses them:

> **▶ TK.1 · Give the workflow a token to push with**
> `<owner>/<repo>` is the repo from TK.0; `<token>` is the value printed by
> `claude setup-token` — it is shown once and not recoverable.

```sh
gh secret set RELEASE_TOKEN \
  --repo <owner>/<repo> --body '<token>'
```

> ✓ `RELEASE_TOKEN` appears in `gh secret list` (check below):

```sh
gh secret list --repo <owner>/<repo>
```

**When you can't source the address, say so** rather than inventing one:

> **▶ AP.1 · Install the App on the repo**
> Open your Apps list (I don't have the App's numeric ID, so I can't deep-link
> directly to its install page):

https://github.com/settings/apps

> Open the App ▸ click **Install App**
> ✓ the repo's settings list it under **Installed GitHub Apps**

## Navigation depth

**Breadcrumb** (default, up to ~3 hops):

> **▶ SE.1 · Let this machine accept SSH**
> **System Settings** ▸ **General** ▸ **Sharing** ▸ toggle **Remote Login** on
> ✓ the toggle shows blue; test with:

```sh
ssh localhost
```

**Hop per line** (chain longer than ~3 hops, or a hop carries a caveat):

> **▶ SE.1 · Let this machine accept SSH**
> 1. Open **System Settings** (Apple menu ▸ **System Settings…**)
> 2. Sidebar: **General** ▸ **Sharing**
> 3. Toggle **Remote Login** on
> 4. Click its **ⓘ** ▸ set **Allow access for** to your user, not **All users**
> ✓ the toggle shows blue; test with:

```sh
ssh localhost
```

Hop 4 is why the promotion rule exists: its caveat would vanish inside a
breadcrumb.

## Turn two and later — the scoreboard

> ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
> **YOUR STEPS ▼ · release-bot · 1/4 · tag RB**
> ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
> ✅ **RB.1 · Give the App access** — done (app listed in repo settings)
>
> — ⌨️ in `~/c/demo-repo` · add the secrets, then trigger —
>
> **▶ RB.2 · Store the key in 1Password**

```sh
cd ~/c/demo-repo &&
  op item create --category "API Credential" \
    --title release-bot-key --file key.pem
```

> ✓ prints the item UUID
> ⬜ **RB.3 · Put the key in the repo's secrets**
> ⬜ **RB.4 · Make the workflow run once**
> ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
> **▲ You're on ▶ RB.2 — 3 remain.**

Done steps collapse to one line with their outcome, the live step keeps full
detail (still breaking out of `>` for its copyable command), pending steps dim
to one-liners. When the last confirms, say so: "all 4 reader steps confirmed."
