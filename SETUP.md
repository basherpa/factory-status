# Setup

Owner steps for this status repository. Every value that must stay private goes
into an encrypted GitHub Actions repository secret; nothing secret is committed.
Commands use the GitHub CLI (`gh`), signed in as an owner of the repository.

## 1. Alerts to ntfy (Upptime custom webhook)

Upptime sends status-change alerts to a custom webhook: it POSTs a JSON body
(`{"data":{"message":"..."}}`) to the URL in `NOTIFICATION_CUSTOM_WEBHOOK_URL`.
That URL is the ntfy topic URL. The topic name and any access token are secret,
so the whole URL lives only in the encrypted secret.

Secrets used (names only):

| Secret | Value |
|---|---|
| `NOTIFICATION_CUSTOM_WEBHOOK` | `true` (turns the webhook on) |
| `NOTIFICATION_CUSTOM_WEBHOOK_URL` | the ntfy topic URL, see below |

Build the URL: `https://<ntfy-server>/<topic>?title=Upptime&tags=warning`.
If the topic needs an access token, add `&auth=<value>`, where the value is the
`Authorization` header `Bearer <token>` encoded as unpadded URL-safe base64:

```sh
printf 'Bearer %s' '<token>' | base64 | tr -d '=\n' | tr '+/' '-_'
```

Set the secrets (the second command asks for the value, so it never appears on
the command line or in shell history):

```sh
gh secret set NOTIFICATION_CUSTOM_WEBHOOK --repo basherpa/factory-status --body true
gh secret set NOTIFICATION_CUSTOM_WEBHOOK_URL --repo basherpa/factory-status
```

## 2. Delivery test

Needs Actions turned on.

1. **Secret and ntfy:** run the `ntfy delivery test` workflow:

   ```sh
   gh workflow run ntfy-delivery-test.yml --repo basherpa/factory-status
   gh run watch --repo basherpa/factory-status
   ```

   Pass: the run is green and the ntfy app shows
   `factory-status: ntfy delivery test from GitHub Actions run <id>`.

2. **End to end through Upptime:** add a site that is sure to fail, let Upptime
   alert, then remove it. In `.upptimerc.yml`, under `sites:`, add:

   ```yaml
     - name: Delivery test
       url: https://sriramvenkat.com/upptime-delivery-test-404
   ```

   Commit and push to `master`, then run `gh workflow run uptime.yml --repo basherpa/factory-status`.
   Pass: Upptime opens a "Delivery test is down" issue and the ntfy app shows
   the down alert. Then remove the entry, push, and close the issue.

## 3. Keep-alive

`.github/workflows/keepalive.yml` commits `keepalive.txt` every Monday, so the
repository never goes 60 days without activity (GitHub would otherwise disable
the scheduled workflows). Check it once after Actions is on:

```sh
gh workflow run keepalive.yml --repo basherpa/factory-status
```

Pass: the run is green and a `Keep-alive <timestamp>` commit appears on `master`.

## 4. Healthchecks readiness URL (after Healthchecks is installed)

In `.upptimerc.yml`, uncomment the `Healthchecks readiness` placeholder entry and
replace `https://REPLACE-WITH-HEALTHCHECKS-READINESS-URL` with the public,
read-only readiness URL. Never use a ping URL: any request to a ping URL counts
as a heartbeat.
