#!/usr/bin/env bash
# Installs or updates charmlab-status on the node. Safe to run again: existing files in /etc/charmlab are kept.
# Usage: sudo node/charmlab-status/install.sh
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "run with sudo" >&2
  exit 77
fi

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly here repo="$here/../.." app=/opt/charmlab-status config=/etc/charmlab state=/var/lib/charmlab env=/boot/armbianEnv.txt
readonly io=/proc/device-tree/syscon@ff770000/io-domains
export DEBIAN_FRONTEND=noninteractive

echo "==> packages"
apt-get update -qq
apt-get install -y -qq python3-venv python3-pil python3-numpy python3-spidev python3-libgpiod fonts-dejavu-core device-tree-compiler >/dev/null

echo "==> user and directories"
id charmlab &>/dev/null || useradd --system --user-group --home "$app" --shell /usr/sbin/nologin charmlab
install -d -o charmlab -g charmlab "$state"
install -d -o root -g charmlab -m 0750 "$config"

echo "==> service code"
[[ -x $app/venv/bin/python ]] || python3 -m venv --system-site-packages "$app/venv"
build="$(mktemp -d)"
trap 'rm -rf "$build"' EXIT
cp -r "$here/pyproject.toml" "$here/README.md" "$here/src" "$build/"
"$app/venv/bin/pip" install --quiet --disable-pip-version-check --upgrade --force-reinstall --no-deps "$build"

ln -sf "$app/venv/bin/charmlab-rescue" /usr/local/sbin/charmlab-rescue

echo "==> configuration"
keep() { [[ -e $config/$1 ]] && echo "    $config/$1 kept"; }
keep charmlab-status.toml || {
  # alerts stay off until the endpoint is set; the disk mounted on /srv is found here
  uuid="$(findmnt -no UUID /srv || true)"
  sed -e 's|^endpoint = .*|endpoint = ""|' -e "s|<ssd-filesystem-uuid>|$uuid|" "$here/charmlab-status.example.toml" |
    install -m 0640 -o root -g charmlab /dev/stdin "$config/charmlab-status.toml"
}
keep services.toml || echo "# One [[service]] block per service, as in services.example.toml." |
  install -m 0640 -o root -g charmlab /dev/stdin "$config/services.toml"
keep secrets.env || printf 'ALERTS_TOKEN=\nHEALTH_TOKEN=%s\n' "$(openssl rand -hex 32)" |
  install -m 0640 -o root -g charmlab /dev/stdin "$config/secrets.env"

echo "==> display bus"
install -m 0644 "$repo/deploy/udev/90-charmlab.rules" /etc/udev/rules.d/
udevadm control --reload
udevadm trigger --subsystem-match=gpio --subsystem-match=spidev
reboot_needed=
if [[ -f $env && ! -e /dev/spidev2.0 ]]; then
  if grep -q '^overlays=' "$env"; then
    grep -Eq '^overlays=(.* )?spi-spidev( |$)' "$env" || sed -i 's/^overlays=.*/& spi-spidev/' "$env"
  else
    echo "overlays=spi-spidev" >>"$env"
  fi
  grep -q '^param_spidev_spi_bus=' "$env" || echo "param_spidev_spi_bus=2" >>"$env"
  reboot_needed=1
fi

# the kernel sets the voltage of one group of pins wrong, and the display gets no signal (see the overlay)
if [[ -f $env ]] && grep -qz '^radxa,rockpi4$' /proc/device-tree/compatible && ! cmp -s "$io/audio-supply" "$io/bt656-supply"; then
  echo "==> pin voltage"
  install -d /boot/overlay-user
  dtc -@ -q -I dts -O dtb -o /boot/overlay-user/charmlab-io-voltage.dtbo "$repo/deploy/overlays/charmlab-io-voltage.dts"
  if grep -q '^user_overlays=' "$env"; then
    grep -Eq '^user_overlays=(.* )?charmlab-io-voltage( |$)' "$env" || sed -i 's/^user_overlays=.*/& charmlab-io-voltage/' "$env"
  else
    echo "user_overlays=charmlab-io-voltage" >>"$env"
  fi
  reboot_needed=1
fi

echo "==> systemd unit"
install -m 0644 "$repo/deploy/systemd/charmlab-status.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable --quiet charmlab-status
systemctl restart charmlab-status
sleep 3
systemctl is-active charmlab-status

[[ -z $reboot_needed ]] || echo "==> done; reboot to finish the display setup: sudo reboot"
