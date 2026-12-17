#!/usr/bin/env bash
# Installs cloudflared from its Debian repository and connects the node to a Cloudflare Tunnel.
# Reads the tunnel token from a file and deletes it. Safe to run again; without a file, the current token stays.
# Usage: sudo deploy/install-tunnel.sh [token-file]
set -euo pipefail

if [[ $# -gt 1 ]]; then
  echo "usage: $0 [token-file]" >&2
  exit 64
fi
if [[ $EUID -ne 0 ]]; then
  echo "run with sudo" >&2
  exit 77
fi

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly here token_file=/etc/cloudflared/token
readonly keyring=/usr/share/keyrings/cloudflare-main.gpg
readonly fingerprint=CC94B39C77AE7342A68B89628A682D308D4E5E73

if [[ $# -eq 1 ]]; then
  token="$(tr -d '[:space:]' <"$1")"
  [[ $token =~ ^eyJ[A-Za-z0-9+/_=-]{50,}$ ]] || { echo "the file does not have a tunnel token" >&2; exit 1; }
elif [[ ! -s $token_file ]]; then
  echo "no token on this node yet: pass the token file" >&2
  exit 1
fi

echo "==> package"
key="$(mktemp)"
trap 'rm -f "$key"' EXIT
curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg -o "$key"
# the only primary key in the file, since apt trusts every one of them
[[ "$(gpg --show-keys --with-colons "$key" 2>/dev/null | awk -F: '$1 == "pub" { next_is = 1 } $1 == "fpr" && next_is { print $10; next_is = 0 }')" == "$fingerprint" ]] ||
  { echo "unexpected repository key" >&2; exit 1; }
install -m 0644 "$key" "$keyring"
echo "deb [signed-by=$keyring] https://pkg.cloudflare.com/cloudflared any main" >/etc/apt/sources.list.d/cloudflared.list
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq cloudflared >/dev/null

echo "==> token"
install -d -o root -g root -m 0700 "${token_file%/*}"
if [[ $# -eq 1 ]]; then
  install -m 0600 -o root -g root /dev/stdin "$token_file" <<<"$token"
  rm -f "$1"
fi

echo "==> service"
install -m 0644 "$here/systemd/cloudflared.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable --quiet cloudflared
# the service only counts as started after it reaches Cloudflare
if ! systemctl restart cloudflared; then
  journalctl -u cloudflared -n 15 --no-pager >&2
  echo "the tunnel did not connect" >&2
  exit 1
fi
echo "tunnel connected"
