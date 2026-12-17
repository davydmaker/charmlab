# Round display and charmlab-status

Wiring in [hardware.md](hardware.md#round-display-wiring-gc9a01-spi2).

## SPI

[node/charmlab-status/install.sh](../node/charmlab-status/install.sh) does this step and the next one.

1. The overlay is `spi-spidev` on Armbian 26.11. On another release, look it up with `ls /boot/dtb/rockchip/overlay/ | grep rk3399-.*spidev`.
2. In `/boot/armbianEnv.txt`, with the overlay name without prefix and without `.dtbo`:

```
overlays=spi-spidev
param_spidev_spi_bus=2
```

3. Reboot and check:

```bash
ls /dev/spidev2.0
gpioinfo gpiochip4
```

4. Lines 3, 28 and 29 of `gpiochip4` show as unused.

Pin voltage: the kernel (checked on Linux 6.18) sets one group of pins of the ROCK Pi 4 to 1.8 V, while the board feeds it 3.0 V. The SPI signals get too weak and the display stays lit but black, even with the right wiring. `install.sh` turns on the overlay [deploy/overlays/charmlab-io-voltage.dts](../deploy/overlays/charmlab-io-voltage.dts), the [fix that Radxa sent to the kernel](https://patchwork.kernel.org/project/linux-rockchip/patch/20251027005220.22298-1-naoki@radxa.com/). It is not needed on a kernel that already has the fix, and the script checks that.

## Testing the display

```bash
sudo systemctl stop charmlab-status
sudo /opt/charmlab-status/venv/bin/charmlab-status test-display
sudo systemctl start charmlab-status
```

| What you see | Cause |
| --- | --- |
| Red, green and blue, then every speed | The display works |
| Nothing, no light | VCC, GND or BLK |
| Light, but black | `ls /boot/overlay-user` without `charmlab-io-voltage.dtbo`, or the wires of SCL, SDA, CS, DC or RES |
| Noise or stripes at the higher speeds | Lower `spi_hz` in `charmlab-status.toml`; long jumper wires need less |

Between 23:00 and 07:00 the light is off, unless there is a red problem. Set `backlight_off` to the same time as `backlight_on` to keep it on.

## User and permissions

```bash
sudo useradd --system --user-group --home /opt/charmlab-status --shell /usr/sbin/nologin charmlab
sudo install -d -o charmlab -g charmlab /var/lib/charmlab
sudo install -d -o root -g charmlab -m 0750 /etc/charmlab
sudo install -m 0644 deploy/udev/90-charmlab.rules /etc/udev/rules.d/
sudo udevadm control --reload && sudo udevadm trigger
```

## charmlab-status

| Item | Value |
| --- | --- |
| Code | [node/charmlab-status/](../node/charmlab-status/) |
| Installed in | `/opt/charmlab-status` (eMMC), with its own virtualenv |
| Unit | `charmlab-status.service`, user `charmlab`, `Restart=always`, no dependency on `/srv` or Docker |
| Configuration | `/etc/charmlab/charmlab-status.toml` and `/etc/charmlab/services.toml` |
| Secrets | `/etc/charmlab/secrets.env`, owner `root:charmlab`, mode `0640` |
| State | `/var/lib/charmlab` |
| HTTP | Port 8080: `/status` and `/health` ([status-api.md](status-api.md)) |

Checks:

| Every | What |
| --- | --- |
| 5 s | SSD (`/srv` mounted and the disk present by UUID), temperature, CPU, RAM, disk usage, uptime, IP |
| 30 s | `docker` and `cloudflared` active, ping to 1.1.1.1 and 8.8.8.8, Tailscale status |
| 60 s | Each service in `services.toml`, age of `/var/lib/charmlab/last-backup` |
| 5 min | New line in `/var/lib/charmlab/temperature.csv` |

`services.toml`, one block per service:

```toml
[[service]]
name = "web-app"
type = "http"            # http: any answer below 500; tcp: port open
target = "http://127.0.0.1:8081/"
exposed = true           # shown on the panel; alerts come from the outside watch
```

Display:

- SPI mode 0 at 40 MHz, RGB565, 240 x 240, initialization sequence from the Waveshare `LCD_1inch28` example.
- Temperature arc, CPU and RAM, IP and an outer ring with the LED color and blink mode; with a problem, its text in the center.
- Backlight (BLK) off from 23:00 to 07:00, turned on by any red problem. Hours set in `charmlab-status.toml`.

Alerts: problem table in [alerts.md](alerts.md), sent with `POST /alerts` to the `charmlab-alerts` Worker.
