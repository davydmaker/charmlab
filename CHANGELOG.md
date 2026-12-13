# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- 3D-printed 5" rack: structure, modules and accessories, with an interactive 3D viewer on the docs site.
- Docs site on GitHub Pages: setup, alerts, status API, display, maintenance and recovery guides.
- Docs site: the project name in Press Start 2P, the font of the printed top, and a short note on the name on the home page.
- Docs site: interactive architecture diagram on the home page, with two failure simulations (SSD disconnects, node goes offline). The README shows the same diagram in Mermaid.
- Rescue dongle diagram in Mermaid on GitHub and as a visual flow on the docs site.
- Fan panel screw holes are 5.3 mm, for the 5 mm screws that come with the fans.
- Low top rails replace the handles on the top, with the same holes and screws; the handles stay as an option.
- Honeycomb pins on the clips, ribbon fold support and keyboard holder are 0.1 mm larger (6.05 mm across flats at the base), for a press fit tested on a printed side.
- `charmlab-status`: local checks, alerts, round display and the `/status` and `/health` API on the node.
- `charmlab-alerts` Cloudflare Worker delivering alerts to Telegram, email and WhatsApp.
- `status-panel` and `rescue-bridge` ESP32 firmware.
- Deploy files for the node: systemd, udev, Docker, SSH, firewall and backup.
