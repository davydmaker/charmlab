#!/usr/bin/env bash
# Installs Tailscale from its Debian repository and connects the node. Prints a link to authorize it in the browser.
# Safe to run again. Usage: sudo deploy/install-tailscale.sh
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "run with sudo" >&2
  exit 77
fi

readonly keyring=/usr/share/keyrings/tailscale-archive-keyring.gpg
readonly fingerprint=2596A99EAAB33821893C0A79458CA832957F5868
# shellcheck source=/dev/null
codename="$(. /etc/os-release && echo "$VERSION_CODENAME")"
url=https://pkgs.tailscale.com/stable/debian

key="$(mktemp)"
trap 'rm -f "$key"' EXIT
curl -fsSL "$url/$codename.noarmor.gpg" -o "$key"
# the only primary key in the file, since apt trusts every one of them
[[ "$(gpg --show-keys --with-colons "$key" 2>/dev/null | awk -F: '$1 == "pub" { next_is = 1 } $1 == "fpr" && next_is { print $10; next_is = 0 }')" == "$fingerprint" ]] ||
  { echo "unexpected repository key" >&2; exit 1; }
install -m 0644 "$key" "$keyring"
echo "deb [signed-by=$keyring] $url $codename main" >/etc/apt/sources.list.d/tailscale.list
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq tailscale >/dev/null

ufw allow in on tailscale0 comment "tailscale"
# the node keeps its own DNS, so its names never depend on Tailscale
tailscale up --hostname="$(hostname)" --accept-dns=false
tailscale set --auto-update
tailscale status
