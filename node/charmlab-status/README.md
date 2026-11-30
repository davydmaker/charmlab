# charmlab-status

Python service on `rock-01`: draws the round display, runs the local checks, raises alerts through `charmlab-alerts` and serves `/status` and `/health`. Specification in [docs/status-display.md](../../docs/status-display.md), [docs/alerts.md](../../docs/alerts.md) and [docs/status-api.md](../../docs/status-api.md).

![Display: all good, starting and two problems](display.png)

## Install

On the node, from a copy of this repository:

```bash
sudo apt install python3-venv python3-pil python3-numpy python3-spidev python3-libgpiod fonts-dejavu-core
sudo python3 -m venv --system-site-packages /opt/charmlab-status/venv
sudo /opt/charmlab-status/venv/bin/pip install ./node/charmlab-status
sudo install -m 0640 -o root -g charmlab node/charmlab-status/charmlab-status.example.toml /etc/charmlab/charmlab-status.toml
sudo install -m 0640 -o root -g charmlab node/charmlab-status/services.example.toml /etc/charmlab/services.toml
sudo install -m 0640 -o root -g charmlab node/charmlab-status/secrets.env.example /etc/charmlab/secrets.env
```

Edit the three files in `/etc/charmlab/`: the alerts endpoint, the SSD filesystem UUID (`lsblk -f`), the services and the two tokens. The user, the state directory and the udev rule come from [docs/status-display.md](../../docs/status-display.md#user-and-permissions).

Check once, without the display and without sending alerts:

```bash
sudo -u charmlab /opt/charmlab-status/venv/bin/charmlab-status status
```

Start the service:

```bash
sudo install -m 0644 deploy/systemd/charmlab-status.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now charmlab-status
journalctl -u charmlab-status -f
```

Update: `sudo /opt/charmlab-status/venv/bin/pip install --upgrade ./node/charmlab-status && sudo systemctl restart charmlab-status`.

## Commands

| Command | Action |
| --- | --- |
| `charmlab-status run` | Run the service: checks, alerts, display and HTTP on port 8080 |
| `charmlab-status run --no-display` | The same, without the round display |
| `charmlab-status status` | Run every check once and print the `/status` body; sends no alert |
| `charmlab-status render screen.png` | Draw the display with the node's current values into a PNG |
| `charmlab-status render screen.png --sample problems` | Draw sample screens (`ok`, `starting`, `problems`) without reading the node |

Options before the command: `--config <dir>` (default `/etc/charmlab`) and `--state <dir>` (default `/var/lib/charmlab`).

## Files on the node

| Path | Content |
| --- | --- |
| `/etc/charmlab/charmlab-status.toml` | Language, HTTP, alerts endpoint, thresholds, display pins and hours, SSD mount and UUID |
| `/etc/charmlab/services.toml` | Services to check |
| `/etc/charmlab/secrets.env` | `ALERTS_TOKEN` and `HEALTH_TOKEN` |
| `/var/lib/charmlab/alerts-queue.json` | Alerts waiting for the internet to come back |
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
