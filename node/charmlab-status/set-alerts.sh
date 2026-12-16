#!/usr/bin/env bash
# Turns the alerts of charmlab-status on. Reads the token from a file and deletes it.
# Without a file, only the address changes and the current token stays.
# Usage: sudo node/charmlab-status/set-alerts.sh <https-endpoint> [token-file]
set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 || ! $1 =~ ^https://[A-Za-z0-9./_-]+$ ]]; then
  echo "usage: $0 <https-endpoint> [token-file]" >&2
  exit 64
fi
if [[ $EUID -ne 0 ]]; then
  echo "run with sudo" >&2
  exit 77
fi

readonly config=/etc/charmlab/charmlab-status.toml secrets=/etc/charmlab/secrets.env
if [[ $# -eq 2 ]]; then
  token="$(tr -d '[:space:]' <"$2")"
  [[ $token =~ ^[0-9a-f]{64}$ ]] || { echo "the file does not have a token made by npm run setup" >&2; exit 1; }
elif ! grep -q '^ALERTS_TOKEN=.' "$secrets"; then
  echo "no token on this node yet: pass the token file too" >&2
  exit 1
fi

sed -i "s|^endpoint = .*|endpoint = \"$1\"|" "$config"
if [[ $# -eq 2 ]]; then
  # through a file, so the token never shows up in the list of processes
  new="$(mktemp /etc/charmlab/.secrets.XXXXXX)"
  trap 'rm -f "$new"' EXIT
  {
    grep -v '^ALERTS_TOKEN=' "$secrets" || true
    echo "ALERTS_TOKEN=$token"
  } >"$new"
  chown root:charmlab "$new"
  chmod 0640 "$new"
  mv "$new" "$secrets"
  rm -f "$2"
fi

systemctl restart charmlab-status
sleep 3
systemctl is-active --quiet charmlab-status && echo "alerts on: $1"
