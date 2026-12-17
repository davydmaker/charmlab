#!/usr/bin/env bash
# Plugging this USB keyboard into the node opens a login and the rescue menu on the round display; removing it brings
# the panel back. Every other USB keyboard or mouse stops working on the node. Run it after node/charmlab-status/install.sh.
# Usage: sudo deploy/install-rescue-keyboard.sh <vendor>:<product>
# The numbers are in the ID column of: lsusb
set -euo pipefail

if [[ $# -ne 1 || ! $1 =~ ^([0-9a-f]{4}):([0-9a-f]{4})$ ]]; then
  echo "usage: $0 <vendor>:<product>, such as 1915:1025" >&2
  exit 64
fi
readonly vendor="${BASH_REMATCH[1]}" product="${BASH_REMATCH[2]}" rules=/etc/udev/rules.d/99-rescue-keyboard.rules
if [[ $EUID -ne 0 ]]; then
  echo "run with sudo" >&2
  exit 77
fi
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly here

sed -e "s/<vendor>/$vendor/g" -e "s/<product>/$product/g" "$here/udev/99-rescue-keyboard.rules.example" | install -m 0644 /dev/stdin "$rules"
install -m 0644 "$here/systemd/charmlab-console.service" /etc/systemd/system/charmlab-console.service
install -m 0644 "$here/profile/00-charmlab-rescue.sh" /etc/profile.d/00-charmlab-rescue.sh
systemctl daemon-reload
udevadm control --reload
udevadm trigger --action=add --subsystem-match=usb --attr-match=bInterfaceClass=03
if compgen -G "/dev/rescuekeyboard" >/dev/null || grep -qs "$vendor" /sys/bus/usb/devices/*/idVendor; then
  udevadm trigger --action=add --subsystem-match=usb --attr-match=idVendor="$vendor" --attr-match=idProduct="$product"
fi
echo "ready: plug the keyboard into the node; other USB keyboards and mice are blocked"
