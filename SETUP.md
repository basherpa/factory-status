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

Secrets used (names only):

| Secret | Value |
|---|---|
| `NOTIFICATION_CUSTOM_WEBHOOK` | `true` (turns the webhook on) |
| `NOTIFICATION_CUSTOM_WEBHOOK_URL` | the ntfy topic URL, built below |

Turn the webhook on:

```sh
gh secret set NOTIFICATION_CUSTOM_WEBHOOK --repo basherpa/factory-status --body true
```

Then store the topic URL by running this one command from the repository root
(type or paste only this line; the script asks its questions afterwards):

```sh
bash scripts/set-ntfy-secret.sh
```

It asks for the ntfy server, then the topic and the access token without echoing
them (press Enter for no token). It reads the answers from the terminal itself,
builds `<server>/<topic>?title=Upptime&tags=warning`, adding `&auth=<token as
ntfy's auth parameter>` when there is a token, and pipes the URL straight into
`gh secret set`. Nothing secret is printed, passed on a command line or written
to shell history. It stops without setting anything if the server does not start
with `https://` or the topic is empty. It also turns off any shell tracing it
inherits, so `set -x` in the calling shell cannot print the topic or token;
`python3 tests/test_set_ntfy_secret.py` checks this with dummy values.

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

2. **End to end through Upptime:** add a site that is sure to fail, let Upptime
   alert, then remove it.

   a. Pick a fresh name and path each time. Upptime keys a site's history and
      incident issue on its name, and alerts only when a site goes from up to
      down with no incident already open for it. The suffix below is the time
      in seconds plus a random number, so two tries do not collide even within
      the same minute. Confirm the path returns an error status: it must print
      404 or another 4xx/5xx code, not 200. Use sriramvenkat.com:
      sriramvenkat.dev answers 200 for missing pages.

      ```sh
      suffix="$(date +%s)-$RANDOM"; echo "$suffix"
      curl -s -o /dev/null -w '%{http_code}\n' "https://sriramvenkat.com/upptime-delivery-test-$suffix"
      ```

   b. In `.upptimerc.yml`, under `sites:`, add (with the printed suffix in both
      places):

      ```yaml
        - name: Delivery test <suffix>
          url: https://sriramvenkat.com/upptime-delivery-test-<suffix>
      ```

   c. Commit and push to `master`, then
      `gh workflow run uptime.yml --repo basherpa/factory-status`.

   Pass: Upptime opens a "Delivery test <suffix> is down" issue and the ntfy app
   shows the down alert.

   d. Clean up: remove the entry from `.upptimerc.yml`, commit and push, then
      close the test issue:

      ```sh
      gh issue list --repo basherpa/factory-status --search "Delivery test <suffix> in:title" --state open
      gh issue close <number> --repo basherpa/factory-status --comment "Delivery test done"
      ```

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
