#!/usr/bin/env bash
# Inbound firewall for rock-01: SSH and charmlab-status from the LAN only.
# Usage: sudo ./ufw.sh <lan-subnet>    (example: sudo ./ufw.sh 192.168.1.0/24)
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "usage: $0 <lan-subnet>" >&2
  exit 64
fi

readonly lan_subnet="$1"
readonly ssh_port=22
readonly status_port=8080

ufw default deny incoming
ufw default allow outgoing
ufw allow from "$lan_subnet" to any port "$ssh_port" proto tcp comment "ssh from lan"
# link-local addresses are not routed: reachable only from the LAN, also when the node has no IPv4 address
ufw allow from fe80::/10 to any port "$ssh_port" proto tcp comment "ssh from link-local"
ufw allow from "$lan_subnet" to any port "$status_port" proto tcp comment "charmlab-status from lan"
ufw --force enable
ufw status verbose
