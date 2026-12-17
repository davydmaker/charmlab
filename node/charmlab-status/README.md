# charmlab-status

Python service on `rock-01`: draws the round display, runs the local checks, raises alerts through `charmlab-alerts` and serves `/status` and `/health`. Specification in [docs/status-display.md](../../docs/status-display.md), [docs/alerts.md](../../docs/alerts.md) and [docs/status-api.md](../../docs/status-api.md).

![Display: all good, starting and two problems](display.png)

## Install

On the node, from a copy of this repository:

```bash
sudo node/charmlab-status/install.sh
```

[install.sh](install.sh) installs the Debian packages, creates the `charmlab` user and its directories, installs the code in `/opt/charmlab-status`, the udev rule and the systemd unit, and turns on the display bus (reboot when it asks). It writes the files in `/etc/charmlab/` only when they do not exist: the SSD UUID comes from the disk mounted on `/srv`, `HEALTH_TOKEN` is generated, and alerts stay off until [set-alerts.sh](set-alerts.sh) sets the endpoint and `ALERTS_TOKEN` ([charmlab-alerts](../../workers/charmlab-alerts/README.md#deployment)). Run it again to update the code.

Edit the configuration with `sudo nano /etc/charmlab/<file>`, then `sudo systemctl restart charmlab-status`. Check once, without the display and without sending alerts:

```bash
sudo -u charmlab /opt/charmlab-status/venv/bin/charmlab-status status
```

Log: `journalctl -u charmlab-status -f`.

## Commands

| Command | Action |
| --- | --- |
| `charmlab-status run` | Run the service: checks, alerts, display and HTTP on port 8080 |
| `charmlab-status run --no-display` | The same, without the round display |
| `charmlab-status status` | Run every check once and print the `/status` body; sends no alert |
| `charmlab-status render screen.png` | Draw the display with the node's current values into a PNG |
| `charmlab-status render screen.png --sample problems` | Draw sample screens (`ok`, `starting`, `problems`) without reading the node |

Options before the command: `--config <dir>` (default `/etc/charmlab`) and `--state <dir>` (default `/var/lib/charmlab`).

## Rescue actions

`charmlab-rescue`, installed with the service, is a fixed list of repairs for a node that lost its network. It does not need the SSD, Docker or the network, so it works from a monitor and keyboard, from a [keyboard and the round display](../../docs/recovery.md#rescue-keyboard-and-round-display) or through the [rescue dongle](../../docs/recovery.md#rescue-dongle).

```bash
charmlab-rescue menu
charmlab-rescue list
charmlab-rescue run status
sudo charmlab-rescue run network-restart
```

| Action | What it does |
| --- | --- |
| `status` | Address, Wi-Fi, router, internet, DNS, services, SSD and temperature |
| `network-restart` | Applies the network configuration again and waits for an address |
| `wifi-scan` | Networks nearby, strongest first |
| `wifi-join` | Asks for a network and its password; goes back to the previous network if it does not connect |
| `ssh-restart` | Restarts SSH, only when its configuration is valid |
| `firewall-open`, `firewall-close` | Accepts every connection for 10 minutes; a timer or a reboot closes it |
| `docker-restart` | Restarts Docker; not available while the SSD is off |
| `logs` | Last 30 errors since the boot |
| `reboot`, `poweroff` | After 3 seconds, so the answer still arrives |

`menu` offers the actions in a list, sized for the round display. `--json` before the command prints one JSON line. All actions but `status` need root.

## Files on the node

| Path | Content |
| --- | --- |
| `/etc/charmlab/charmlab-status.toml` | Language, HTTP, alerts endpoint, thresholds, display pins and hours, SSD mount and UUID |
| `/etc/charmlab/services.toml` | Services to check |
| `/etc/charmlab/secrets.env` | `ALERTS_TOKEN` and `HEALTH_TOKEN` |
| `/var/lib/charmlab/alerts-queue.json` | Alerts waiting for the internet to come back |
| `/var/lib/charmlab/alerts-active.json` | Problems still open, remembered across restarts |
| `/var/lib/charmlab/temperature.csv` | Temperature every 5 minutes |
| `/var/lib/charmlab/last-backup` | Written by the backup script; the backup check is off until it exists |

## Behavior

| Item | Rule |
| --- | --- |
| Services | Down after 2 failed checks in a row (2 minutes) |
| Temperature warning | Above the warning threshold for the whole window; the window starts again when it drops below |
| Tunnel | Checked only when `cloudflared` is enabled |
| Alerts | One when a problem starts, one every `repeat_hours` while it lasts, one `resolved` with the duration; a warning that turns critical alerts again |
| Without internet | Alerts wait in the queue and go out as one summary when the connection is back |
| Display | Outer ring with the LED color and blink, temperature arc from 30 to 90 °C, problem texts in turn every 3 seconds |

## Development

```bash
cd node/charmlab-status
python3 -m venv .venv
.venv/bin/pip install --require-hashes --no-deps -r requirements-dev.txt
.venv/bin/pytest
.venv/bin/ruff check src tests
.venv/bin/pip-audit -r requirements-dev.txt --require-hashes --disable-pip
```

`requirements-dev.txt` is generated from `requirements-dev.in` with the `uv pip compile` command at its top. `alerts.endpoint` must use `https://` and every `http` service target must use `http://` or `https://`.

The tests cover the readers (on a fake `/proc` and `/sys`), the problem rules, the alert lifecycle, the HTTP API and the display drawing. The SPI and GPIO driver runs only on the node.
