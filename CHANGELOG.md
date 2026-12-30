# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html). While it is being built it stays in 0.x: something new raises the minor version, and fixes and small adjustments raise the patch version.

## [Unreleased]

## [0.13.4] - 2026-12-30

### Changed

- Dependencies: astro 7.5.3, starlight 0.43.4, `@types/three` 0.188.0 and wrangler 4.177.0.

### Fixed

- Status panel firmware: U8g2 2.36.18. The PlatformIO registry no longer has 2.36.2, so a clean build failed.

## [0.13.3] - 2026-12-30

### Changed

- Dependencies: astro 7.5.2, starlight 0.43.3, three 0.188.0, typescript 7.1.2, wrangler 4.176.1, workers-types 5.20261217.1, ruff 0.17.8, `step-security/harden-runner` 2.24.1, `github/codeql-action` 4.39.7 and `actions/upload-pages-artifact` 5.0.1.

### Security

- Docs site: domutils 4.1.2 through css-select 7.0.0, for six advisories about deeply nested documents. It only runs at build time, on the files of this repository.
- Pillow advisory GHSA-rr9w-vmjp-9cg9 (ImageMath division) is ignored in the audits until a fixed release exists: `charmlab-status` does not use ImageMath.

## [0.13.2] - 2026-12-22

### Fixed

- LED strip holder: thicker pins. Printed upright, they came out thinner than the pins of the clips and sat loose in the honeycomb.

## [0.13.1] - 2026-12-17

### Changed

- Rescue dongle: leaving port 23 without typing `exit`, or losing the connection, logs out of the node. The next connection always starts at the login prompt.
- `charmlab-status` answers 503 when its checks stop for 3 minutes, such as with a disk that hangs, so the panel and the outside watch report it instead of showing the last good state.
- Docker and the tunnel only count as stopped in the second failed check in a row, so restarting them does not send an alert.
- Backup: keeps the restic cache between runs and removes stale locks.
- The Tailscale and cloudflared installers refuse a repository key file with any key besides the expected one.
- CI checks every shell script with shellcheck, and fails when there is no firmware to build.

### Fixed

- Rescue dongle: a login that failed half way could leave a shell open on the serial port, reachable without a password through port 23.
- Rescue dongle: a connection to port 23 that broke at the wrong moment could crash it.
- Rescue dongle: closing the terminal of the page sometimes ended the session.
- Rescue dongle page: it no longer gets stuck on "Working" when the session ends, forgets the saved login because the node was still starting, or stays silent when the actions do not load.
- Status panel: a short press always shows another problem; it could stay on the same one.
- `charmlab-status` keeps running and sending alerts when the disk is full or read-only.

## [0.13.0] - 2026-12-17

### Added

- Rescue on the round display: plugging a USB keyboard into the node opens a login, a menu with the rescue actions and a terminal; removing it brings the panel back ([recovery.md](docs/recovery.md#rescue-keyboard-and-round-display)).
- USB keyboards and mice other than the rescue keyboard are blocked on the node, where Ctrl+Alt+Del restarted it without a login.
- `charmlab-rescue menu`: the rescue actions in a list, also over SSH.
- `charmlab-status test-display`: shows colors and speeds on the round display, to find a loose wire and choose the speed.

### Changed

- Round display: the default SPI speed is 20 MHz, with room for jumper wires.

### Fixed

- Round display lit but black on the ROCK Pi 4: the installer corrects the voltage of a group of pins that the kernel sets wrong, which left the SPI signals too weak. First test on real hardware: the display works.

## [0.12.0] - 2026-12-16

### Added

- 4 mm flat cable clip, for the thin power cable of the switch, which slips out of the 5 mm one.

### Changed

- Parts list: the fan panel also holds the rubber mounts that come with Noctua fans, and the fan panel, the keyboard holder and the upright clips are marked as printed and tested.

### Fixed

- Flat clips: the underside of the pins is a point instead of a flat face printed in the air, which sagged and jammed in the honeycomb.

## [0.11.0] - 2026-12-16

### Changed

- Charger holder: two openings with chamfered edges replace the comb, which did not leave room for straight plugs to bend. The power cables make a wide loop outside, and a strap holds them on the bar between the openings.
- Charger holder sized for the measured UGREEN X765 (88.2 x 81 x 33.5 mm), which now stands with the USB-C ports at the bottom and the feet toward the rack.
- Rack pictures and animation on the README and the docs site: the current node front and charger holder.

## [0.10.2] - 2026-12-16

### Fixed

- `charmlab-alerts`: `npm run deploy` publishes to the address chosen in `npm run setup`, so an update does not turn the `workers.dev` address on again. Preview addresses are off.

## [0.10.1] - 2026-12-16

### Changed

- Every change so far has its own version in this file.
- Link preview image: the current rack, with the honeycomb node front and the displays on.
- Dependencies: astro 7.4.14, wrangler 4.172.1, `actions/setup-node` 7.2.0 and `step-security/harden-runner` 2.24.0.

### Fixed

- `charmlab-alerts`: a failed Telegram delivery is reported without the internal text of the error.
- `npm run setup` and `npm run monitors` read their files in one step, instead of checking first whether they exist.

## [0.10.0] - 2026-12-16

### Added

- `charmlab-alerts` checks the node and the public addresses from outside once a minute, and alerts when one stops answering and when it is back. `npm run monitors` sends the list of addresses.
- `deploy/install-tunnel.sh`: installs `cloudflared` and connects the node to a Cloudflare Tunnel with one command, without privileges and with the token readable only by root.

### Changed

- Alerts say what to do about the problem. In Telegram, each problem is a numbered card that is updated in place and turns green when it is solved, with its history below and a button that copies the command.

### Fixed

- `charmlab-status` does not alert about services that are still starting after the node turns on, waits for the clock to be right, and remembers the open problems across restarts.

## [0.9.0] - 2026-12-16

### Changed

- One address for the whole project, `charmlab.<domain>`: `/alerts` goes to the Worker and `/health` to the node. `npm run setup` asks for the host, and `set-alerts.sh` changes the address without a new token.

## [0.8.0] - 2026-12-16

### Added

- `charmlab-alerts`: `npm run setup` deploys the Worker, finds the Telegram chat, sets the secrets and sends a test alert; `set-alerts.sh` turns the alerts on in the node.

### Changed

- Alerts say what to do about the problem, and Telegram messages look like a status card, with a circle per level.

### Fixed

- `charmlab-status` sends alerts under its own client name, because Cloudflare refuses the default one of Python, and waits 30 seconds after a failed delivery.

## [0.7.0] - 2026-12-16

### Added

- `deploy/install-tailscale.sh`: installs Tailscale and connects the node with one command.
- Rescue dongle: a page that opens by itself on the phone, with ready-made repairs and a simple terminal, for people who do not use one.
- `charmlab-rescue`: a fixed list of repairs for a node without network (status, network, Wi-Fi, SSH, firewall for 10 minutes, logs, power).

## [0.6.1] - 2026-12-16

### Changed

- Node: the openings for Ethernet and the two USB 2.0 ports in the honeycomb front are larger, so a finger fits.

## [0.6.0] - 2026-12-16

### Added

- `deploy/install-rescue-dongle.sh`: sets up the node side of the rescue dongle with one command.
- Rescue dongle: the node turns the USB 3.0 SSD off while the dongle is plugged in, because its noise at 2.4 GHz drowns the dongle's Wi-Fi, and turns it and Docker back on when the dongle leaves.

### Changed

- Status panel: reads the node as soon as the Wi-Fi connects, and reports the connection and the screen on the serial port.

## [0.5.0] - 2026-12-15

### Added

- `deploy/image/prepare-image.py`: writes a Wi-Fi network and an SSH key into the Armbian image, to set up the node without a cable, a monitor or a keyboard.
- Setup guide: image signature check, guarded eMMC wipe and finding the node over IPv6.
- Setup guide: USB setting for the ORICO SSD enclosure, partition alignment on enclosures with odd block sizes, and a reboot before Docker and the firewall.
- Firewall: SSH also over IPv6 link-local addresses.
- `node/charmlab-status/install.sh`: installs and updates the status service with one command.
- `charmlab-status` shows the Wi-Fi address when the node has no wired one.

### Changed

- The display, the status panel and the alerts are in English by default; Brazilian Portuguese stays as an option.

### Fixed

- `charmlab-status` runs every check right after it starts, not only after the first minute of uptime.

## [0.4.0] - 2026-12-15

### Changed

- Node: the board sits 17 mm deeper, so the up-angled SSD ribbon bends inside the rack; behind a honeycomb front with openings for Ethernet and the two USB 2.0 ports.
- Ribbon clips sized for the measured 9 x 2 mm SSD ribbon.

### Fixed

- Round display wiring: SDA goes to header pin 29 (SPI2_TXD), not pin 31 (SPI2_RXD), checked on a ROCK Pi 4B+.
- Status panel: the left display rail is 0.4 mm thinner, to clear the column.
- The SSD cradle in the base moved 2.5 mm to the left, to clear the USB-C plug of the ribbon.

## [0.3.0] - 2026-12-14

### Added

- LED strip holder under the middle of the top, for 6 LEDs of a 10 mm WS2812B strip.

### Changed

- Keyboard holder sized for the measured MK01 keyboard (139 x 77 x 15 mm).

### Fixed

- ESP32-C3 tray: 0.6 mm wider for the measured board, and the floor stops at the board end so the USB-C plug clears it.
- Status panel: the LED hole is 5.3 mm, for a 5 mm LED.
- Status panel: the rail on the pin end of the 2.25" display overlaps the board by 0.3 mm, so the soldered wires clear it.
- Node: the round display posts follow the measured board (36.5 x 44.5 mm) and glass (1.8 mm over the board).
- Node shelf: the heatsink screw holes moved 9.1 mm back, to the measured AE002, and only the two front holes take a screw.
- The SSD cradle in the base is 1 mm wider, for the measured enclosure (35 mm).

## [0.2.1] - 2026-12-13

### Fixed

- Fan panel screw holes are 5.3 mm, for the 5 mm screws that come with the fans.

## [0.2.0] - 2026-12-12

### Changed

- Low top rails replace the handles on the top, with the same holes and screws; the handles stay as an option.

## [0.1.2] - 2026-12-11

### Fixed

- Honeycomb pins on the clips, ribbon fold support and keyboard holder are 0.1 mm larger (6.05 mm across flats at the base), for a press fit tested on a printed side.

## [0.1.1] - 2026-11-30

### Added

- Rescue dongle diagram in Mermaid on GitHub and as a visual flow on the docs site.

## [0.1.0] - 2026-11-30

### Added

- Docs site: interactive architecture diagram on the home page, with two failure simulations (SSD disconnects, node goes offline). The README shows the same diagram in Mermaid.

## [0.0.2] - 2026-11-30

### Changed

- Docs site: the project name in Press Start 2P, the font of the printed top, and a short note on the name on the home page.

## [0.0.1] - 2026-11-30

### Added

- 3D-printed 5" rack: structure, modules and accessories, with an interactive 3D viewer on the docs site.
- Docs site on GitHub Pages: setup, alerts, status API, display, maintenance and recovery guides.
- `charmlab-status`: local checks, alerts, round display and the `/status` and `/health` API on the node.
- `charmlab-alerts` Cloudflare Worker delivering alerts to Telegram, email and WhatsApp.
- `status-panel` and `rescue-bridge` ESP32 firmware.
- Deploy files for the node: systemd, udev, Docker, SSH, firewall and backup.

[Unreleased]: https://github.com/davydmaker/charmlab/compare/v0.13.4...HEAD
[0.13.4]: https://github.com/davydmaker/charmlab/compare/v0.13.3...v0.13.4
[0.13.3]: https://github.com/davydmaker/charmlab/compare/v0.13.2...v0.13.3
[0.13.2]: https://github.com/davydmaker/charmlab/compare/v0.13.1...v0.13.2
[0.13.1]: https://github.com/davydmaker/charmlab/compare/v0.13.0...v0.13.1
[0.13.0]: https://github.com/davydmaker/charmlab/compare/v0.12.0...v0.13.0
[0.12.0]: https://github.com/davydmaker/charmlab/compare/v0.11.0...v0.12.0
[0.11.0]: https://github.com/davydmaker/charmlab/compare/v0.10.2...v0.11.0
[0.10.2]: https://github.com/davydmaker/charmlab/compare/v0.10.1...v0.10.2
[0.10.1]: https://github.com/davydmaker/charmlab/compare/v0.10.0...v0.10.1
[0.10.0]: https://github.com/davydmaker/charmlab/compare/v0.9.0...v0.10.0
[0.9.0]: https://github.com/davydmaker/charmlab/compare/v0.8.0...v0.9.0
[0.8.0]: https://github.com/davydmaker/charmlab/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/davydmaker/charmlab/compare/v0.6.1...v0.7.0
[0.6.1]: https://github.com/davydmaker/charmlab/compare/v0.6.0...v0.6.1
[0.6.0]: https://github.com/davydmaker/charmlab/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/davydmaker/charmlab/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/davydmaker/charmlab/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/davydmaker/charmlab/compare/v0.2.1...v0.3.0
[0.2.1]: https://github.com/davydmaker/charmlab/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/davydmaker/charmlab/compare/v0.1.2...v0.2.0
[0.1.2]: https://github.com/davydmaker/charmlab/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/davydmaker/charmlab/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/davydmaker/charmlab/compare/v0.0.2...v0.1.0
[0.0.2]: https://github.com/davydmaker/charmlab/compare/v0.0.1...v0.0.2
[0.0.1]: https://github.com/davydmaker/charmlab/releases/tag/v0.0.1
