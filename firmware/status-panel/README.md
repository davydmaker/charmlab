# status-panel

ESP32-C3 SuperMini firmware for the status panel: a 2.25" IPS strip (76 x 284, ST7789), a 5 mm RGB LED, one button and a short WS2812B strip that lights the inside of the rack. It reads `GET /status` from `rock-01` every 10 seconds over Wi-Fi. Behavior in [docs/alerts.md](../../docs/alerts.md#problems) and contract in [docs/status-api.md](../../docs/status-api.md#get-status).

| Input | Behavior |
| --- | --- |
| `led.color`, `led.mode` | LED color; solid, slow blink (1 Hz) or fast blink (4 Hz) |
| `alerts[]` | Texts shown in turn, every 3 seconds, with the page counter |
| No alert | `summary` with temperature, CPU, RAM and IP below |
| No answer for 30 seconds | `rock-01 not responding`, red with slow blink, and the time since the last answer |
| Button, short press | Next problem |
| Button, held 2 to 5 seconds | Acknowledge: LED stops blinking until a new problem appears |
| Button, held 5 seconds or more | Screen and strip off or on; the LED keeps showing the state |
| Updates | Over USB. Over Wi-Fi (OTA) only with the `status-panel-ota` build |

## Wiring

All wires soldered straight to the ESP32-C3 SuperMini.

| Part | Pin | ESP32-C3 |
| --- | --- | --- |
| Display | VCC | 3V3 |
| Display | GND | GND |
| Display | SCL | GPIO 4 |
| Display | SDA | GPIO 6 |
| Display | CS | GPIO 7 |
| Display | DC | GPIO 5 |
| Display | RST | GPIO 10 |
| Display | BL | GPIO 3 |
| RGB LED, common cathode | R, through 330 Ω | GPIO 0 |
| RGB LED | G, through 330 Ω | GPIO 1 |
| RGB LED | B, through 330 Ω | GPIO 21 |
| RGB LED | Cathode | GND |
| Button | One leg | GPIO 20 |
| Button | Other leg | GND |
| WS2812B strip | DIN | GPIO 2 |
| WS2812B strip | 5V, GND | 5V, GND |

GPIO 8 (onboard LED) and GPIO 9 (BOOT button) stay free. Pins, display offsets, rotation, language and brightness are in [include/config.h](include/config.h).

## Build and flash

Requires [PlatformIO](https://platformio.org/).

```bash
cp include/secrets.example.h include/secrets.h   # then set the Wi-Fi, the node address and the OTA password
pio run -t upload                                # over USB, without OTA
pio device monitor                               # serial log
```

A new board may restart in a loop and drop the USB port. Hold BOOT while plugging it in, flash, then unplug it and plug it again without BOOT.

The serial log shows `node: ok` and the text of the display, so the firmware can be tested before the display is soldered.

OTA is off in the default build. To update over Wi-Fi:

```bash
pio run -e status-panel-ota -t upload            # once, over USB, with OTA on
pio run -e ota -t upload                         # later, over Wi-Fi
```

OTA only checks the password and does not verify a signature. Use it on the home network only, with a long random `kOtaPassword`, and flash the default build again over USB when you no longer need it.

`secrets.h` is ignored by git.

## Display

If the image is shifted, shows noise along one edge or is upside down, change `kColOffset*`, `kRowOffset*` or `kRotation` in `include/config.h`.

## Tests

The panel logic (`src/panel_logic.h`: parsing, LED, pages, button, timeout) has no hardware code and runs on a computer:

```bash
sh test/host/run.sh
```
