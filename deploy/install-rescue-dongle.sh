#!/usr/bin/env bash
# When the rescue dongle is plugged into the node: starts a login prompt on it and turns the USB SSD off, which is noisy at
# 2.4 GHz. When it is removed: turns the SSD and Docker back on.
# Usage: sudo deploy/install-rescue-dongle.sh <dongle-serial>
# The serial is ID_SERIAL_SHORT from: udevadm info -q property -n /dev/ttyACM0
set -euo pipefail

if [[ $# -ne 1 || ! $1 =~ ^[A-Za-z0-9]+$ ]]; then
  echo "usage: $0 <dongle-serial>" >&2
  exit 64
fi
if [[ $EUID -ne 0 ]]; then
  echo "run with sudo" >&2
  exit 77
fi

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly here rules=/etc/udev/rules.d/99-rescue-serial.rules unit=serial-getty@ttyrescue.service.d/10-baud.conf

sed "s/<dongle-serial>/$1/" "$here/udev/99-rescue-serial.rules.example" | install -m 0644 /dev/stdin "$rules"
install -D -m 0644 "$here/systemd/$unit" "/etc/systemd/system/$unit"
install -m 0755 "$here/rescue/charmlab-rescue-ssd" /usr/local/sbin/charmlab-rescue-ssd
install -m 0644 "$here/systemd/charmlab-rescue.service" /etc/systemd/system/charmlab-rescue.service
systemctl daemon-reload
udevadm control --reload
echo "ready: unplug the dongle and plug it into the node"
