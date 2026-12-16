# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `deploy/image/prepare-image.py`: writes a Wi-Fi network and an SSH key into the Armbian image, to set up the node without a cable, a monitor or a keyboard.
- Setup guide: image signature check, guarded eMMC wipe and finding the node over IPv6.
- Setup guide: USB setting for the ORICO SSD enclosure, partition alignment on enclosures with odd block sizes, and a reboot before Docker and the firewall.
- Firewall: SSH also over IPv6 link-local addresses.
- `node/charmlab-status/install.sh`: installs and updates the status service with one command.
- `charmlab-status` shows the Wi-Fi address when the node has no wired one.
- Alerts say what to do about the problem. In Telegram, each problem is a numbered card that is updated in place and turns green when it is solved, with its history below and a button that copies the command.
- `charmlab-status` does not alert about services that are still starting after the node turns on, waits for the clock to be right, and remembers the open problems across restarts.
- `charmlab-status` sends alerts under its own client name, because Cloudflare refuses the default one of Python, and waits 30 seconds after a failed delivery.
- `charmlab-alerts`: `npm run setup` deploys the Worker, finds the Telegram chat, sets the secrets and sends a test alert; `set-alerts.sh` turns the alerts on in the node.
- One address for the whole project, `charmlab.<domain>`: `/alerts` goes to the Worker and `/health` to the node. `npm run setup` asks for the host, and `set-alerts.sh` changes the address without a new token.
- `charmlab-alerts` checks the node and the public addresses from outside once a minute, and alerts when one stops answering and when it is back. `npm run monitors` sends the list of addresses.
- `deploy/install-tunnel.sh`: installs `cloudflared` and connects the node to a Cloudflare Tunnel with one command, without privileges and with the token readable only by root.
- `deploy/install-tailscale.sh`: installs Tailscale and connects the node with one command.
- Rescue dongle: a page that opens by itself on the phone, with ready-made repairs and a simple terminal, for people who do not use one.
- `charmlab-rescue`: a fixed list of repairs for a node without network (status, network, Wi-Fi, SSH, firewall for 10 minutes, logs, power).
- `deploy/install-rescue-dongle.sh`: sets up the node side of the rescue dongle with one command.
- Rescue dongle: the node turns the USB 3.0 SSD off while the dongle is plugged in, because its noise at 2.4 GHz drowns the dongle's Wi-Fi, and turns it and Docker back on when the dongle leaves.
- Status panel: reads the node as soon as the Wi-Fi connects, and reports the connection and the screen on the serial port.
- The display, the status panel and the alerts are in English by default; Brazilian Portuguese stays as an option.
- `charmlab-status` runs every check right after it starts, not only after the first minute of uptime.
- 3D-printed 5" rack: structure, modules and accessories, with an interactive 3D viewer on the docs site.
- Docs site on GitHub Pages: setup, alerts, status API, display, maintenance and recovery guides.
- Docs site: the project name in Press Start 2P, the font of the printed top, and a short note on the name on the home page.
- Docs site: interactive architecture diagram on the home page, with two failure simulations (SSD disconnects, node goes offline). The README shows the same diagram in Mermaid.
- Rescue dongle diagram in Mermaid on GitHub and as a visual flow on the docs site.
- Keyboard holder sized for the measured MK01 keyboard (139 x 77 x 15 mm).
- ESP32-C3 tray: 0.6 mm wider for the measured board, and the floor stops at the board end so the USB-C plug clears it.
- Status panel: the LED hole is 5.3 mm, for a 5 mm LED.
- Status panel: the rail on the pin end of the 2.25" display overlaps the board by 0.3 mm, so the soldered wires clear it.
- Node: the round display posts follow the measured board (36.5 x 44.5 mm) and glass (1.8 mm over the board).
- LED strip holder under the middle of the top, for 6 LEDs of a 10 mm WS2812B strip.
- Node shelf: the heatsink screw holes moved 9.1 mm back, to the measured AE002, and only the two front holes take a screw.
- The SSD cradle in the base is 1 mm wider, for the measured enclosure (35 mm).
- Node: the board sits 17 mm deeper, so the up-angled SSD ribbon bends inside the rack; behind a honeycomb front with finger-sized openings for Ethernet and the two USB 2.0 ports.
- Round display wiring: SDA goes to header pin 29 (SPI2_TXD), not pin 31 (SPI2_RXD), checked on a ROCK Pi 4B+.
- Status panel: the left display rail is 0.4 mm thinner, to clear the column.
- The SSD cradle in the base moved 2.5 mm to the left, to clear the USB-C plug of the ribbon.
- Ribbon clips sized for the measured 9 x 2 mm SSD ribbon.
- Fan panel screw holes are 5.3 mm, for the 5 mm screws that come with the fans.
- Low top rails replace the handles on the top, with the same holes and screws; the handles stay as an option.
- Honeycomb pins on the clips, ribbon fold support and keyboard holder are 0.1 mm larger (6.05 mm across flats at the base), for a press fit tested on a printed side.
- `charmlab-status`: local checks, alerts, round display and the `/status` and `/health` API on the node.
- `charmlab-alerts` Cloudflare Worker delivering alerts to Telegram, email and WhatsApp.
- `status-panel` and `rescue-bridge` ESP32 firmware.
- Deploy files for the node: systemd, udev, Docker, SSH, firewall and backup.
