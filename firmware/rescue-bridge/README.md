# rescue-bridge

Firmware for an ESP32 USB dongle that gives an emergency serial console on `rock-01` over the dongle's own Wi-Fi network. Usage and node setup: [docs/recovery.md](../../docs/recovery.md#rescue-dongle).

```mermaid
flowchart LR
  computer["Your computer<br/>nc 192.168.4.1 23"]
  dongle["ESP32 dongle<br/>Wi-Fi access point, TCP port 23"]
  node["rock-01<br/>agetty, login, shell"]
  computer <-- "Wi-Fi rock-rescue" --> dongle
  dongle <-- "USB serial, 115200 baud" --> node
```

## Behavior

| Item | Value |
| --- | --- |
| Wi-Fi | Access point `rock-rescue`, WPA2, channel 1 |
| Stations | 1 at a time; idle stations dropped after 60 s |
| Dongle address | `192.168.4.1` |
| TCP | Port 23, raw bytes (no telnet negotiation), one connection; a new connection replaces the previous one |
| Serial | USB CDC, 115200 baud, 8N1 |
| No client connected | Serial input is discarded |

## Hardware

Tested target: USB dongle with ESP32-PICO-D4 (4 MB flash) and a WCH USB serial converter (`1a86:55d3`). Any ESP32 board with a USB serial converter works after changing `board` in `platformio.ini`.

## Build and flash

Requires [PlatformIO](https://platformio.org/).

```bash
cp include/secrets.example.h include/secrets.h   # then set kApPassword
pio run                                          # build
pio run -t upload                                # flash, with the dongle plugged into this computer
```

`secrets.h` is ignored by git. The build fails if the password has fewer than 8 or more than 63 characters.

## Security

- WPA2 password and the node user's password are the only barriers: use strong ones.
- Traffic inside the network is protected only by WPA2.
- Keep the dongle unplugged when not in use.
