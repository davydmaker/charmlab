# rescue-bridge

Firmware for an ESP32 USB dongle that gives emergency access to `rock-01` over the dongle's own Wi-Fi network: a page with ready-made repairs, and the serial console. Usage and node setup: [docs/recovery.md](../../docs/recovery.md#rescue-dongle).

```mermaid
flowchart LR
  computer["Phone or computer<br/>page, or nc 192.168.4.1 23"]
  dongle["ESP32 dongle<br/>Wi-Fi access point, page, TCP port 23"]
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
| Page | `http://192.168.4.1`, opens by itself on most phones (captive portal) |
| TCP | Port 23, raw bytes (no telnet negotiation), one connection; a new connection replaces the previous one and starts at the login prompt |
| Serial | USB CDC, 115200 baud, 8N1 |
| No client connected | Serial input is discarded |
| Page and console | One at a time. A console connection closes the session of the page first |

## Page

Log in with a user of the node that can use `sudo`. The dongle types the login on the serial line, opens a shell and runs [`charmlab-rescue`](../../node/charmlab-status/README.md#rescue-actions), so the page only offers that fixed list of repairs. The terminal of the page works line by line; for editors and other full-screen programs use `nc`.

| Item | Rule |
| --- | --- |
| Log out | By hand, after 15 minutes without use, or 30 seconds after the phone leaves the network |
| Skip the password next time | The password stays on the dongle, encrypted with AES-256-GCM. The key is random and stays only in the browser. Log out erases both |
| Terminal only | The page and the captive portal stop until the dongle is plugged in again |

[web/index.html](web/index.html) is the whole page. The build compresses it into `include/page.h`.

## Hardware

Tested target: USB dongle with ESP32-PICO-D4 (4 MB flash) and a WCH USB serial converter (`1a86:55d3`). Any ESP32 board with a USB serial converter works after changing `board` in `platformio.ini`.

## Build and flash

Requires [PlatformIO](https://platformio.org/).

```bash
cp include/secrets.example.h include/secrets.h   # then set kApPassword
pio run                                          # build
pio run -t upload                                # flash, with the dongle plugged into this computer
sh test/host/run.sh                              # tests of the login and repairs, against a simulated node
```

`secrets.h` is ignored by git. The build fails if the password has fewer than 8 or more than 63 characters.

## Security

- WPA2 password and the node user's password are the only barriers: use strong ones.
- Traffic inside the network is protected only by WPA2.
- The page uses HTTP, so the password also depends on WPA2. A random token, sent in a header that other sites cannot set, goes with every request.
- The browser never stores the password: `192.168.4.1` is the address of many ESP32 devices, and a page from any of them could read it.
- Closing `nc` without `exit` also ends the session: the dongle stops what is running and logs out, and the next connection finds the login prompt. The same happens when another connection replaces it or the computer leaves the network for about a minute and a half. An editor with a file open may resist: close it first.
- Keep the dongle unplugged when not in use.
