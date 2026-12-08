#!/usr/bin/env bash
# Store the ntfy topic URL in the encrypted repository secret
# NOTIFICATION_CUSTOM_WEBHOOK_URL, for Upptime's custom webhook alerts.
#
# Run it as one command from the repository root:
#   bash scripts/set-ntfy-secret.sh
#
# It reads the ntfy server, topic and access token from the terminal (/dev/tty),
# the topic and token without echo, builds
#   <server>/<topic>?title=Upptime&tags=warning[&auth=<token>]
# (the token as ntfy's auth parameter: "Bearer <token>" in unpadded URL-safe
# base64) and pipes it straight into `gh secret set`. Nothing secret is printed,
# passed on a command line or written to shell history.

# Never trace: an inherited xtrace (bash -x, or an exported SHELLOPTS with
# xtrace) would print the topic and token in expanded commands.
{ set +x; } 2>/dev/null
unset BASH_XTRACEFD PS4
trap - DEBUG
case ":${SHELLOPTS:-}:" in
  *:xtrace:*)
    echo "set-ntfy-secret: shell tracing is still on; run it from a shell without set -x" >&2
    exit 1
    ;;
esac
set -euo pipefail

repo="basherpa/factory-status"

if ! { : </dev/tty; } 2>/dev/null; then
  echo "set-ntfy-secret: needs an interactive terminal (/dev/tty)" >&2
  exit 1
fi
command -v gh >/dev/null || { echo "set-ntfy-secret: gh not found" >&2; exit 1; }

ask() { # ask <prompt> <hidden:0|1>; prints the answer on stdout
  local answer
  printf '%s' "$1" >/dev/tty
  if [ "$2" = 1 ]; then
    IFS= read -rs answer </dev/tty || { echo >/dev/tty; echo "set-ntfy-secret: read failed" >&2; exit 1; }
    echo >/dev/tty
  else
    IFS= read -r answer </dev/tty || { echo "set-ntfy-secret: read failed" >&2; exit 1; }
  fi
  printf '%s' "$answer"
}

server=$(ask 'ntfy server (for example https://ntfy.sh): ' 0)
topic=$(ask 'ntfy topic (hidden): ' 1)
token=$(ask 'ntfy access token, or Enter for none (hidden): ' 1)

case "$server" in
  https://*) ;;
  *) echo "set-ntfy-secret: server must start with https://" >&2; exit 1 ;;
esac
[ -n "$topic" ] || { echo "set-ntfy-secret: topic is empty" >&2; exit 1; }

url="${server%/}/${topic}?title=Upptime&tags=warning"
if [ -n "$token" ]; then
  auth=$(printf 'Bearer %s' "$token" | base64 | tr -d '=\n' | tr '+/' '-_')
  url="${url}&auth=${auth}"
fi

printf '%s' "$url" | gh secret set NOTIFICATION_CUSTOM_WEBHOOK_URL --repo "$repo"
echo "NOTIFICATION_CUSTOM_WEBHOOK_URL set for $repo."
