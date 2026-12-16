# Deploy

Files installed on `rock-01`. The guides in [docs/](../docs/) say when to install each one.

| Path | Installed as | Guide |
| --- | --- | --- |
| `image/prepare-image.py` | Not installed: run on your computer, on the image, before flashing | [setup.md](../docs/setup.md#1-flash-the-microsd) |
| `journald/10-size.conf` | `/etc/systemd/journald.conf.d/10-size.conf` | [setup.md](../docs/setup.md#5-base-system) |
| `ssh/10-hardening.conf` | `/etc/ssh/sshd_config.d/10-hardening.conf` | [setup.md](../docs/setup.md#6-ssh) |
| `firewall/ufw.sh` | Run once: `sudo ./ufw.sh <lan-subnet>` | [setup.md](../docs/setup.md#7-firewall) |
| `docker/daemon.json` | `/etc/docker/daemon.json` | [setup.md](../docs/setup.md#9-docker) |
| `docker/docker.service.d/10-srv.conf` | `/etc/systemd/system/docker.service.d/10-srv.conf` | [setup.md](../docs/setup.md#9-docker) |
| `stacks/` | Conventions for `/srv/stacks/<service>` | [stacks/README.md](stacks/README.md) |
| `udev/90-charmlab.rules` | `/etc/udev/rules.d/90-charmlab.rules` | [status-display.md](../docs/status-display.md#user-and-permissions) |
| `install-tailscale.sh` | Run once: `sudo ./install-tailscale.sh` | [setup.md](../docs/setup.md#10-remote-access) |
| `install-tunnel.sh` | Run once: `sudo ./install-tunnel.sh <token-file>` | [setup.md](../docs/setup.md#10-remote-access) |
| `systemd/cloudflared.service` | `/etc/systemd/system/cloudflared.service`, by `install-tunnel.sh` | [setup.md](../docs/setup.md#10-remote-access) |
| `install-rescue-dongle.sh` | Run once: `sudo ./install-rescue-dongle.sh <dongle-serial>`; installs the rescue files below | [recovery.md](../docs/recovery.md#rescue-dongle) |
| `udev/99-rescue-serial.rules.example` | `/etc/udev/rules.d/99-rescue-serial.rules`, with the dongle serial | [recovery.md](../docs/recovery.md#rescue-dongle) |
| `systemd/serial-getty@ttyrescue.service.d/10-baud.conf` | `/etc/systemd/system/serial-getty@ttyrescue.service.d/10-baud.conf` | [recovery.md](../docs/recovery.md#rescue-dongle) |
| `rescue/charmlab-rescue-ssd`, `systemd/charmlab-rescue.service` | `/usr/local/sbin/charmlab-rescue-ssd` and `/etc/systemd/system/charmlab-rescue.service` | [recovery.md](../docs/recovery.md#rescue-dongle) |
| `systemd/charmlab-status.service` | `/etc/systemd/system/charmlab-status.service` | [node/charmlab-status](../node/charmlab-status/README.md#install) |
| `backup/charmlab-backup` | `/usr/local/sbin/charmlab-backup` | [maintenance.md](../docs/maintenance.md#backup) |
| `backup/charmlab-backup.service`, `backup/charmlab-backup.timer` | `/etc/systemd/system/` | [maintenance.md](../docs/maintenance.md#backup) |
| `backup/backup.env.example` | `/etc/charmlab/backup.env`, filled in, mode `0600` | [maintenance.md](../docs/maintenance.md#backup) |
