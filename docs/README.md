# Documentation

| Guide | Content |
| --- | --- |
| [hardware.md](hardware.md) | Node hardware, storage layout, services and display wiring |
| [setup.md](setup.md) | Installing Armbian on the eMMC and configuring the node: base system, SSH, firewall, SSD, Docker and remote access |
| [alerts.md](alerts.md) | Alert layers, channels, problem table, panel LED patterns, the outside watch and the alerts Worker |
| [status-api.md](status-api.md) | HTTP contracts: `/status`, `/health` and `POST /alerts` |
| [status-display.md](status-display.md) | Round display, SPI setup and the `charmlab-status` service |
| [maintenance.md](maintenance.md) | Monthly updates and daily backups to Cloudflare R2 |
| [recovery.md](recovery.md) | Power cycling, microSD recovery, maskrom and the rescue dongle |

Placeholders used in all guides:

| Placeholder | Meaning |
| --- | --- |
| `<user>` | Login user on the node |
| `<lan-subnet>` | Home network in CIDR notation, such as `192.168.1.0/24` |
| `<rock-01-ip>` | Fixed IP reserved for the node in the router |
| `<domain>` | Domain managed by Cloudflare |
| `<ethernet-interface>` | Name of the Ethernet interface, from `ip -br link` |
