# Hardware

## Node: rock-01

| Item | Value |
| --- | --- |
| Board | Radxa ROCK Pi 4B+ V1.73 |
| SoC | Rockchip OP1 (RK3399 family): 2x Cortex-A72 at 2.0 GHz and 4x Cortex-A53 at 1.5 GHz |
| RAM | 4 GB LPDDR4, soldered |
| System storage | 32 GB eMMC, soldered |
| Extra storage | SATA SSD in a USB 3.0 enclosure, on the lower USB 3.0 port |
| Network | Gigabit Ethernet only; Wi-Fi and Bluetooth turned off |
| Power | USB-C PD (9 V or 12 V), cable with data lines |
| Buttons on the board | Maskrom, Reset, Recovery |
| GPIO voltage | 3.0 V signals; not 5 V tolerant |

## Ports

| Port | Use |
| --- | --- |
| USB 3.0, lower | SSD |
| USB 3.0, upper (OTG) | Free; maskrom flashing |
| USB 2.0, upper | Keyboard receiver (local console) |
| USB 2.0, lower | Free; rescue dongle when needed |
| Ethernet | Switch |
| USB-C | Power |
| 40-pin header | Round display |

## Storage layout

| Medium | Mount | Content |
| --- | --- | --- |
| eMMC | `/` | System, packages, `charmlab-status` and its state in `/var/lib/charmlab` |
| SSD | `/srv` | `/srv/docker` (Docker data root) and `/srv/stacks` (one directory per service) |
| RAM | zram | Compressed swap and `/var/log` (`armbian-ramlog`), Armbian defaults |
| microSD | Kept outside the board | Armbian image for recovery |

- Nothing the node needs to boot, be reached or send alerts lives on the SSD.
- No swap on the SSD.

## Services

| Service | Runs as | Port | Stops if the SSD is gone? |
| --- | --- | --- | --- |
| SSH | System | 22 | No |
| Tailscale | System (official package) | Tailscale network | No |
| Cloudflare Tunnel | System (`cloudflared`), only when something is exposed | No inbound port | No (the services behind it do) |
| `charmlab-status` | System (systemd) | 8080 | No |
| Backup (restic to Cloudflare R2) | System (systemd timer) | None | No (what it copies does) |
| Application services | Docker | Bound to 127.0.0.1 | Yes |

Outside the node, on Cloudflare Workers (free plan):

| Service | Role |
| --- | --- |
| UptimeFlare | Checks the node and every public address from outside, every minute; status page |
| `charmlab-alerts` | Receives alerts from UptimeFlare and `charmlab-status` and delivers them to Telegram, email and WhatsApp |

## Round display wiring (GC9A01, SPI2)

| Display pin | Header pin | ROCK Pi function |
| --- | --- | --- |
| VCC | 1 | 3.3 V |
| GND | 6 | GND |
| SCL | 7 | SPI2_CLK (GPIO2_B3) |
| SDA | 31 | SPI2_TXD (GPIO2_B2) |
| CS | 33 | SPI2_CSn (GPIO2_B4) |
| DC | 18 | GPIO4_D4 (`gpiochip4`, line 28) |
| RES | 22 | GPIO4_D5 (`gpiochip4`, line 29) |
| BLK | 12 | GPIO4_A3 (`gpiochip4`, line 3) |

- Do not use SPI1 (pins 19, 21, 23 and 24): on boards with SPI flash they are shared with it.
- Do not use I2C6 (pins 29 and 31): it shares pins with SPI2.
- GPIO line formula: `gpiochip<bank>`, line `group * 8 + index`, with A = 0, B = 1, C = 2, D = 3.
