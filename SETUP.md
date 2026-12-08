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

Then paste the block below into a terminal (bash or zsh). It asks for the ntfy
server, the topic and the access token without echoing the topic or the token,
builds the URL (`<server>/<topic>?title=Upptime&tags=warning`, plus
`&auth=<token as ntfy's auth parameter>` when there is a token) and pipes it
straight into `gh secret set`. Nothing secret is printed or written to shell
history; only these commands, which hold no secret, go into history.

```sh
printf 'ntfy server (for example https://ntfy.sh): '; read -r NTFY_SERVER
printf 'ntfy topic (hidden): '; read -rs NTFY_TOPIC; echo
printf 'ntfy access token, or Enter for none (hidden): '; read -rs NTFY_TOKEN; echo
(
  url="${NTFY_SERVER%/}/${NTFY_TOPIC}?title=Upptime&tags=warning"
  if [ -n "$NTFY_TOKEN" ]; then
    auth=$(printf 'Bearer %s' "$NTFY_TOKEN" | base64 | tr -d '=\n' | tr '+/' '-_')
    url="${url}&auth=${auth}"
  fi
  printf '%s' "$url"
) | gh secret set NOTIFICATION_CUSTOM_WEBHOOK_URL --repo basherpa/factory-status
unset NTFY_SERVER NTFY_TOPIC NTFY_TOKEN
```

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

   a. Pick a fresh test path each time (Upptime alerts only when a site goes
      from up to down with no incident already open for it), and confirm it
      returns an error status. It must print 404 or another 4xx/5xx code, not
      200. Use sriramvenkat.com: sriramvenkat.dev answers 200 for missing pages.

      ```sh
      slug="upptime-delivery-test-$(date +%Y%m%d%H%M)"; echo "$slug"
      curl -s -o /dev/null -w '%{http_code}\n' "https://sriramvenkat.com/$slug"
      ```

   b. In `.upptimerc.yml`, under `sites:`, add (with the printed slug):

      ```yaml
        - name: Delivery test
          url: https://sriramvenkat.com/<slug>
      ```

   c. Commit and push to `master`, then
      `gh workflow run uptime.yml --repo basherpa/factory-status`.

   Pass: Upptime opens a "Delivery test is down" issue and the ntfy app shows
   the down alert. Then remove the entry, push, and close the issue.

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
