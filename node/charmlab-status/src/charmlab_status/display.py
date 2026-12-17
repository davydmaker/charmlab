"""Round display: 240 x 240 GC9A01 on SPI2, drawn with Pillow.

`render()` only needs Pillow, so the screen can be previewed anywhere (`charmlab-status render`). `Gc9a01` talks to the
hardware through spidev and libgpiod 2.
"""

from __future__ import annotations

import logging
import textwrap
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, time as dtime
from pathlib import Path

log = logging.getLogger(__name__)

SIZE = 240
COLORS = {"green": (46, 204, 113), "yellow": (241, 196, 15), "red": (231, 76, 60), "blue": (52, 152, 219)}
BLINK_S = {"fast": 0.125, "slow": 0.5}  # half period: 4 Hz and 1 Hz
FONT_DIRS = (Path("/usr/share/fonts/truetype/dejavu"),)
CYCLE_S = 3  # one problem text every 3 seconds
MAX_TEXT_W = 150  # widest line that stays inside the temperature arc


@dataclass
class Screen:
    """What the display shows."""

    host: str = "rock-01"
    color: str = "blue"
    mode: str = "slow"
    temp_c: float | None = None
    cpu: float | None = None
    ram: float | None = None
    ip: str | None = None
    texts: list[tuple[str, str]] = field(default_factory=list)  # (text, color) of each problem, most severe first
    headline: str = ""  # shown when there is no problem ("Starting")
    red: bool = False  # a red problem: the backlight stays on at night


def _font(size: int, bold: bool = False):
    from PIL import ImageFont

    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    for d in FONT_DIRS:
        if (d / name).exists():
            return ImageFont.truetype(str(d / name), size)
    return ImageFont.load_default(size)


def _dim(rgb: tuple[int, int, int], f: float) -> tuple[int, int, int]:
    return tuple(int(c * f) for c in rgb)  # type: ignore[return-value]


def _temp_color(t: float) -> tuple[int, int, int]:
    return COLORS["red"] if t > 80 else COLORS["yellow"] if t > 70 else COLORS["green"]


def render(s: Screen, ring_on: bool = True, text_index: int = 0):
    """One frame. ring_on is the blink phase of the outer ring."""
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (SIZE, SIZE), (0, 0, 0))
    d = ImageDraw.Draw(img)
    c = SIZE / 2
    ring = COLORS.get(s.color, COLORS["blue"])
    d.ellipse((0, 0, SIZE - 1, SIZE - 1), outline=ring if ring_on else _dim(ring, 0.18), width=9)

    # temperature arc: 30 °C to 90 °C over 270°, open at the bottom
    box = (22, 22, SIZE - 23, SIZE - 23)
    d.arc(box, 135, 405, fill=(38, 40, 46), width=9)
    if s.temp_c is not None:
        frac = min(1.0, max(0.0, (s.temp_c - 30) / 60))
        if frac > 0:
            d.arc(box, 135, 135 + 270 * frac, fill=_temp_color(s.temp_c), width=9)

    def centered(y: float, text: str, font, fill) -> None:
        w = d.textlength(text, font=font)
        d.text((c - w / 2, y), text, font=font, fill=fill)

    centered(44, s.host, _font(15), (150, 156, 168))
    if s.texts:
        text, color = s.texts[text_index % len(s.texts)]
        # largest size at which every line fits inside the arc
        for size in range(26, 13, -2):
            font = _font(size, bold=True)
            lines = textwrap.wrap(text, max(6, int(MAX_TEXT_W / (size * 0.62))), break_long_words=False)[:3]
            if all(d.textlength(line, font=font) <= MAX_TEXT_W for line in lines):
                break
        step = size + 6
        y = c - step * len(lines) / 2
        for line in lines:
            centered(y, line, font, COLORS.get(color, (255, 255, 255)))
            y += step
        if len(s.texts) > 1:
            centered(SIZE - 62, f"{text_index % len(s.texts) + 1}/{len(s.texts)}", _font(14), (150, 156, 168))
    else:
        temp = "--" if s.temp_c is None else f"{round(s.temp_c)}°"
        centered(66, temp, _font(58, bold=True), (240, 242, 246))
        if s.headline:
            centered(136, s.headline, _font(18, bold=True), ring)
        else:
            cpu = "--" if s.cpu is None else f"{round(s.cpu)}%"
            ram = "--" if s.ram is None else f"{round(s.ram)}%"
            centered(138, f"CPU {cpu}  RAM {ram}", _font(15), (200, 204, 212))
    centered(SIZE - 44, s.ip or "--", _font(14), (150, 156, 168))
    return img


def rgb565(img) -> bytes:
    """Big-endian RGB565, as the GC9A01 expects with COLMOD 0x05."""
    try:
        import numpy as np

        a = np.asarray(img.convert("RGB"), dtype=np.uint16)
        v = ((a[..., 0] & 0xF8) << 8) | ((a[..., 1] & 0xFC) << 3) | (a[..., 2] >> 3)
        return v.astype(">u2").tobytes()
    except ImportError:
        raw = img.convert("RGB").tobytes()
        out = bytearray(len(raw) // 3 * 2)
        for i in range(len(raw) // 3):
            r, g, b = raw[3 * i], raw[3 * i + 1], raw[3 * i + 2]
            v = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
            out[2 * i] = v >> 8
            out[2 * i + 1] = v & 0xFF
        return bytes(out)


# GC9A01 initialization, as in the Waveshare LCD_1inch28 example: (command, data)
INIT: list[tuple[int, bytes]] = [
    (0xEF, b""), (0xEB, b"\x14"), (0xFE, b""), (0xEF, b""), (0xEB, b"\x14"),
    (0x84, b"\x40"), (0x85, b"\xff"), (0x86, b"\xff"), (0x87, b"\xff"), (0x88, b"\x0a"), (0x89, b"\x21"),
    (0x8A, b"\x00"), (0x8B, b"\x80"), (0x8C, b"\x01"), (0x8D, b"\x01"), (0x8E, b"\xff"), (0x8F, b"\xff"),
    (0xB6, b"\x00\x20"), (0x36, b"\x08"), (0x3A, b"\x05"), (0x90, b"\x08\x08\x08\x08"), (0xBD, b"\x06"),
    (0xBC, b"\x00"), (0xFF, b"\x60\x01\x04"), (0xC3, b"\x13"), (0xC4, b"\x13"), (0xC9, b"\x22"), (0xBE, b"\x11"),
    (0xE1, b"\x10\x0e"), (0xDF, b"\x21\x0c\x02"),
    (0xF0, b"\x45\x09\x08\x08\x26\x2a"), (0xF1, b"\x43\x70\x72\x36\x37\x6f"),
    (0xF2, b"\x45\x09\x08\x08\x26\x2a"), (0xF3, b"\x43\x70\x72\x36\x37\x6f"),
    (0xED, b"\x1b\x0b"), (0xAE, b"\x77"), (0xCD, b"\x63"),
    (0x70, b"\x07\x07\x04\x0e\x0f\x09\x07\x08\x03"), (0xE8, b"\x34"),
    (0x62, b"\x18\x0d\x71\xed\x70\x70\x18\x0f\x71\xef\x70\x70"),
    (0x63, b"\x18\x11\x71\xf1\x70\x70\x18\x13\x71\xf3\x70\x70"),
    (0x64, b"\x28\x29\xf1\x01\xf1\x00\x07"),
    (0x66, b"\x3c\x00\xcd\x67\x45\x45\x10\x00\x00\x00"),
    (0x67, b"\x00\x3c\x00\x00\x00\x01\x54\x10\x32\x98"),
    (0x74, b"\x10\x85\x80\x00\x00\x4e\x00"), (0x98, b"\x3e\x07"),
    (0x35, b""), (0x21, b""),
]


class Gc9a01:
    def __init__(self, spi_device: str, spi_hz: int, gpio_chip: str, dc: int, reset: int, backlight: int):
        import gpiod
        import spidev
        from gpiod.line import Direction, Value

        self.Value = Value
        bus, dev = (int(x) for x in spi_device.rsplit("spidev", 1)[1].split("."))
        self.spi = spidev.SpiDev()
        self.spi.open(bus, dev)
        self.spi.max_speed_hz = spi_hz
        self.spi.mode = 0
        self.dc, self.reset, self.bl = dc, reset, backlight
        settings = gpiod.LineSettings(direction=Direction.OUTPUT, output_value=Value.INACTIVE)
        self.lines = gpiod.request_lines(f"/dev/{gpio_chip}", consumer="charmlab-status", config={(dc, reset, backlight): settings})
        self.backlight_state: bool | None = None
        self._init()

    def _set(self, line: int, on: bool) -> None:
        self.lines.set_value(line, self.Value.ACTIVE if on else self.Value.INACTIVE)

    def _command(self, cmd: int, data: bytes = b"") -> None:
        self._set(self.dc, False)
        self.spi.writebytes2([cmd])
        if data:
            self._set(self.dc, True)
            self.spi.writebytes2(data)

    def _init(self) -> None:
        for on, wait in ((True, 0.01), (False, 0.01), (True, 0.12)):
            self._set(self.reset, on)
            time.sleep(wait)
        for cmd, data in INIT:
            self._command(cmd, data)
        self._command(0x11)
        time.sleep(0.12)
        self._command(0x29)
        time.sleep(0.02)

    def show(self, frame: bytes) -> None:
        self._command(0x2A, bytes([0, 0, 0, SIZE - 1]))
        self._command(0x2B, bytes([0, 0, 0, SIZE - 1]))
        self._command(0x2C)
        self._set(self.dc, True)
        self.spi.writebytes2(frame)

    def backlight(self, on: bool) -> None:
        if on != self.backlight_state:
            self._set(self.bl, on)
            self.backlight_state = on


def test_panel(panel: Gc9a01, say=print, seconds: int = 30) -> None:
    """Solid colors at a low speed, to find a loose wire, and then one speed at a time, to choose `spi_hz`."""
    from PIL import Image, ImageDraw

    def show(hz: int, color: tuple[int, int, int], text: str) -> None:
        panel.spi.max_speed_hz = min(hz, 2_000_000)
        panel._init()  # every time, so a wire that makes contact later also works
        panel.spi.max_speed_hz = hz
        img = Image.new("RGB", (SIZE, SIZE), color)
        d = ImageDraw.Draw(img)
        for n, line in enumerate(text.split("\n")):
            d.text((SIZE / 2 - d.textlength(line, font=_font(40, True)) / 2, 75 + 48 * n), line, font=_font(40, True), fill=(255, 255, 255))
        panel.show(rgb565(img))

    panel.backlight(True)
    colors = (("red", (200, 0, 0)), ("green", (0, 150, 0)), ("blue", (0, 0, 200)))
    say(f"The display changes between red, green and blue for {seconds} s. If it stays black, press each wire: SCL, SDA, CS, DC, RES.")
    end = time.monotonic() + seconds
    n = 0
    while time.monotonic() < end:
        name, color = colors[n % 3]
        show(2_000_000, color, name)
        time.sleep(1.5)
        n += 1
    say("Now the speeds. Use at most half of the highest one that looks clean as spi_hz.")
    for mhz in (5, 10, 20, 30, 40):
        say(f"  {mhz} MHz")
        show(mhz * 1_000_000, (40, 40, 40), f"{mhz}\nMHz")
        time.sleep(3)


def backlight_wanted(now: datetime, off: dtime, on: dtime, red: bool) -> bool:
    """Off in the quiet hours, unless a red problem is showing."""
    if red:
        return True
    t = now.time()
    quiet = (t >= off or t < on) if off > on else (off <= t < on)
    return not quiet


class DisplayLoop:
    """Redraws when the screen changes and blinks the outer ring between two prepared frames."""

    def __init__(self, panel: Gc9a01, off: dtime, on: dtime, console=None):
        self.panel = panel
        self.console = console  # rescue terminal, shown instead of the panel while it is the active one
        self.off, self.on = off, on
        self.screen = Screen()
        self.lock = threading.Lock()
        self.changed = threading.Event()
        threading.Thread(target=self._run, name="display", daemon=True).start()

    def update(self, screen: Screen) -> None:
        with self.lock:
            self.screen = screen
        self.changed.set()

    def _show_console(self) -> None:
        """Until the rescue terminal is left. The light stays on, whatever the hour."""
        from .console import draw

        last = None
        while self.console.active():
            grid = self.console.grid()
            blink = time.monotonic() % 1 < 0.6
            if grid and (grid, blink) != last:
                self.panel.show(rgb565(draw(grid, blink)))
                last = (grid, blink)
            self.panel.backlight(True)
            time.sleep(0.06)

    def _run(self) -> None:
        frames: tuple[bytes, bytes] | None = None
        key = None
        phase = True
        last_toggle = 0.0
        while True:
            try:
                if self.console and self.console.active():
                    self._show_console()
                    key = None
                with self.lock:
                    s = self.screen
                index = int(time.time() // CYCLE_S)
                new_key = (id(s), index if len(s.texts) > 1 else 0)
                if new_key != key:
                    frames = (rgb565(render(s, True, index)), rgb565(render(s, False, index)))
                    key = new_key
                    phase = True
                    self.panel.show(frames[0])
                half = BLINK_S.get(s.mode)
                now = time.monotonic()
                if half and frames and now - last_toggle >= half:
                    phase = not phase
                    last_toggle = now
                    self.panel.show(frames[0 if phase else 1])
                self.panel.backlight(backlight_wanted(datetime.now(), self.off, self.on, s.red))
                self.changed.wait(half or 0.5)
                self.changed.clear()
            except Exception:  # keep the service alive if the panel misbehaves
                log.exception("display error")
                time.sleep(5)
