# Setup

Owner steps for this status repository, in order. Every value that must stay
private goes into an encrypted GitHub Actions repository secret; nothing secret
is committed. Commands use the GitHub CLI (`gh`), signed in as an owner of the
repository. Follows Upptime's getting-started guide:
https://upptime.js.org/docs/get-started

## 1. Write token for Upptime (`GH_PAT`)

Upptime commits history, opens incident issues and publishes the site with a
token that can write to this repository. Without one the workflows fall back to
the built-in `GITHUB_TOKEN`, whose push to `gh-pages` does not trigger a Pages
build. Upptime prefers a GitHub App token, then `GH_PAT`, then `GITHUB_TOKEN`;
this repository uses `GH_PAT`.

Secret used (name only): `GH_PAT`.

1. GitHub → Settings → Developer settings → Personal access tokens →
   Fine-grained tokens → Generate new token.
2. Resource owner: `basherpa`. Repository access: **Only select repositories** →
   `basherpa/factory-status`.
3. Repository permissions: **Read and write** for Actions, Contents, Issues and
   Workflows. No organization permissions.
4. Generate, then store it (the command asks for the value, so it never appears
   on the command line or in shell history):

   ```sh
   gh secret set GH_PAT --repo basherpa/factory-status
   ```

Check: `gh secret list --repo basherpa/factory-status` lists `GH_PAT`.
Renew the token before it expires and set it again the same way.

## 2. Actions and GitHub Pages

1. Settings → Actions → General: allow all actions and reusable workflows;
   Workflow permissions: **Read and write permissions**. Save both.
2. Actions tab: click **I understand my workflows, go ahead and enable them**,
   and enable any workflow still listed as disabled.
3. Run Setup CI once. It builds the site and pushes it to the `gh-pages` branch:

   ```sh
   gh workflow run setup.yml --repo basherpa/factory-status
   gh run watch --repo basherpa/factory-status
   ```

4. Settings → Pages → Build and deployment → Source: **Deploy from a branch**;
   Branch: **`gh-pages`**, folder **`/(root)`**. Save. No custom domain (the
   config uses `baseUrl: /factory-status`). Tick **Enforce HTTPS** when offered.

Check before going on: Setup CI finished green, Settings → Pages shows
"Your site is live at https://basherpa.github.io/factory-status/", and that page
lists sriramvenkat.com and sriramvenkat.dev.

## 3. Alerts to ntfy (Upptime custom webhook)

Upptime sends status-change alerts to a custom webhook: it POSTs a JSON body to
the URL in `NOTIFICATION_CUSTOM_WEBHOOK_URL`. That URL is the ntfy topic URL. The
topic name and any access token are secret, so the whole URL lives only in the
encrypted secret.

Add both secrets in GitHub's web settings; no shell is involved. For each one:
repository **Settings → Secrets and variables → Actions → Secrets tab → New
repository secret**, type the name exactly as below, paste the value, and click **Add
secret**. Do not add spaces or a line break around the value.

| Name | Value |
|---|---|
| `NOTIFICATION_CUSTOM_WEBHOOK` | `true` (turns the webhook on) |
| `NOTIFICATION_CUSTOM_WEBHOOK_URL` | the ntfy topic URL, in the format below |

Value format for `NOTIFICATION_CUSTOM_WEBHOOK_URL`:

```text
https://<ntfy server>/<topic>?title=Upptime&tags=warning
```

For example, with the public server: `https://ntfy.sh/<topic>?title=Upptime&tags=warning`.
`<topic>` is the topic name the ntfy app on the phone is subscribed to.

**Only if the topic is token-protected** (skip this if it is not): the URL also
needs ntfy's `auth` parameter, which is the text `Bearer <token>` encoded as
URL-safe base64 with any trailing `=` removed. Make it on your own computer by
pasting this one line into a terminal (bash or zsh), pressing Enter, then
pasting the token at the prompt and pressing Enter again:

```sh
printf 'ntfy token (hidden): '; read -rs t; echo; printf 'Bearer %s' "$t" | base64 | tr -d '=\n' | tr '+/' '-_'; echo; unset t
```

The token is not shown while you paste it, and it is never saved to a file or
to shell history (only the line above, which holds no token, goes into
history). The command prints one line of letters, digits, `-` and `_`; for an
ntfy token (`tk_...`) it starts with `QmVhcmVyIHRrX`. That printed line is the
`<encoded value>`. The finished secret value is then:

```text
https://<ntfy server>/<topic>?title=Upptime&tags=warning&auth=<encoded value>
```

Paste that whole URL as the value of `NOTIFICATION_CUSTOM_WEBHOOK_URL`; GitHub
stores exactly what is pasted. Clear the terminal afterwards so the printed
value is not left on screen.

Check: the Actions secrets page lists both names. GitHub never shows a secret's
value again; to change one, use **Update** on that secret.

**What an alert looks like.** Upptime posts the JSON envelope
`{"data":{"message":"\"<Upptime's message>\""}}` and ntfy shows that body as the
notification text, as is, with the title "Upptime". For example, a down alert
reads like
`{"data":{"message":"\"🟥 sriramvenkat.com (https://sriramvenkat.com) is **down** ...\""}}`.
The delivery test below sends the same envelope and header.

## 4. Delivery test

Needs steps 1 to 3 done.

1. **Secret and ntfy:** run the `ntfy delivery test` workflow:

   ```sh
   gh workflow run ntfy-delivery-test.yml --repo basherpa/factory-status
   gh run watch --repo basherpa/factory-status
   ```

   Pass: the run is green and the ntfy app shows, titled "Upptime",
   `{"data":{"message":"\"factory-status: ntfy delivery test from GitHub Actions run <id>\""}}`.

2. **End to end through Upptime:** add a test site that always fails, let
   Upptime alert, then remove it.

   a. In `.upptimerc.yml`, under `sites:`, add this entry exactly. The page
      does not exist, so sriramvenkat.com answers 404 and Upptime marks it down:

      ```yaml
        - name: Delivery test
          url: https://sriramvenkat.com/upptime-delivery-test
      ```

   b. Commit and push to `master`, then in the Actions tab run **Uptime CI**
      (Run workflow on `master`).

   Pass: Upptime opens a "🛑 Delivery test is down" issue and the ntfy app
   shows the down alert. These can arrive before the manual run: Setup CI runs
   after the push and also checks status, and so does the scheduled Uptime CI.

   c. Clean up, every time: remove the `Delivery test` entry from
      `.upptimerc.yml`, commit and push, then close the "🛑 Delivery test is down"
      issue in the Issues tab. Upptime alerts only when a site's status changes
      and no incident is already open for it, so before repeating this test
      check that the issue is closed and that Setup CI (which runs on the
      cleanup push) has removed `history/delivery-test.yml`.

## 5. Keep-alive

`.github/workflows/keepalive.yml` is scheduled every Monday to commit a
timestamp to `keepalive.txt`, so the repository does not go 60 days without
activity (GitHub would then disable the scheduled workflows). Each run is an
attempt, not a guarantee: GitHub can delay or drop scheduled runs, and a run
waiting behind the Upptime workflows can be replaced by another queued run. The
success signal is a `Keep-alive <timestamp>` commit on `master`. Check it once
after Actions is on:

```sh
gh workflow run keepalive.yml --repo basherpa/factory-status
```

Pass: the run is green and a `Keep-alive <timestamp>` commit appears on `master`.

## 6. Healthchecks readiness URL (after Healthchecks is installed)

In `.upptimerc.yml`, uncomment the `Healthchecks readiness` placeholder entry and
replace `https://REPLACE-WITH-HEALTHCHECKS-READINESS-URL` with the public,
read-only readiness URL. Never use a ping URL: any request to a ping URL counts
as a heartbeat.
