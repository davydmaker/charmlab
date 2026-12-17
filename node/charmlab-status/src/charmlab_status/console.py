"""Text console on the round display: draws the rescue terminal (tty8), which the kernel keeps as a grid of characters.

The rescue service switches to that terminal when its keyboard is plugged in and back when it leaves, so the active
terminal is all the display needs to know.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .display import COLORS, SIZE

TTY = 8
TERMINAL = (26, 11)  # columns and rows that fit inside the circle with letters still readable
MENU = (20, 7)
RING_W = 4
# the 16 colors of the Linux console
PALETTE = [(0, 0, 0), (205, 60, 50), (46, 204, 113), (241, 196, 15), (70, 130, 230), (190, 90, 200), (60, 190, 200), (205, 208, 214),
           (110, 114, 124), (255, 105, 95), (110, 235, 150), (255, 220, 90), (120, 170, 255), (225, 140, 235), (130, 225, 235), (255, 255, 255)]


@dataclass
class Grid:
    cols: int
    rows: int
    cursor: tuple[int, int]
    cells: list[tuple[str, int]]  # character and attribute byte, row by row


def parse(vcsa: bytes, vcsu: bytes) -> Grid:
    """/dev/vcsa has the size, the cursor and the colors; /dev/vcsu, the same screen in UTF-32."""
    rows, cols, x, y = vcsa[:4]
    n = rows * cols
    attrs = vcsa[5 : 4 + 2 * n : 2]
    codes = struct.unpack(f"={n}I", vcsu[: 4 * n])
    chars = [chr(c) if 32 <= c < 0x110000 and not 0xD800 <= c < 0xE000 else " " for c in codes]
    return Grid(cols, rows, (x, y), list(zip(chars, attrs, strict=True)))


def window(g: Grid, cols: int, rows: int) -> Grid:
    """The part around the cursor, for a console larger than the display (an HDMI monitor resizes it)."""
    cols, rows = min(cols, g.cols), min(rows, g.rows)
    x0 = min(max(0, g.cursor[0] - cols + 1), g.cols - cols)
    y0 = min(max(0, g.cursor[1] - rows + 1), g.rows - rows)
    cells = [g.cells[(y0 + r) * g.cols + x0 + c] for r in range(rows) for c in range(cols)]
    return Grid(cols, rows, (g.cursor[0] - x0, g.cursor[1] - y0), cells)


@lru_cache(maxsize=8)
def _mono(size: int, bold: bool):
    from PIL import ImageFont

    from .display import FONT_DIRS

    name = "DejaVuSansMono-Bold.ttf" if bold else "DejaVuSansMono.ttf"
    for d in FONT_DIRS:
        if (d / name).exists():
            return ImageFont.truetype(str(d / name), size)
    return ImageFont.load_default(size)


def draw(g: Grid, cursor_on: bool = True):
    from PIL import Image, ImageDraw

    menu = (g.cols, g.rows) == MENU
    if not menu:
        g = window(g, *TERMINAL)
    size, step = (15, 19) if menu else (11, 13)
    width = 0.602 * size  # advance of DejaVu Sans Mono
    img = Image.new("RGB", (SIZE, SIZE), (0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((0, 0, SIZE - 1, SIZE - 1), outline=COLORS["yellow" if menu else "blue"], width=RING_W)
    left, top = (SIZE - g.cols * width) / 2, (SIZE - g.rows * step) / 2
    for i, (char, attr) in enumerate(g.cells):
        c, r = i % g.cols, i // g.cols
        x, y = round(left + c * width), round(top + r * step)
        back = PALETTE[attr >> 4 & 7]
        if back != (0, 0, 0):
            d.rectangle((x, y, round(left + (c + 1) * width) - 1, y + step - 1), fill=back)
        if char != " ":
            d.text((x, y), char, font=_mono(size, menu), fill=PALETTE[attr & 15])
    if cursor_on and not menu:
        x, y = round(left + g.cursor[0] * width), round(top + g.cursor[1] * step)
        d.rectangle((x, y + step - 2, x + round(width) - 1, y + step - 1), fill=PALETTE[15])
    return img


class Console:
    def __init__(self, root: Path = Path("/"), tty: int = TTY):
        self.active_file = root / "sys/class/tty/tty0/active"
        self.name = f"tty{tty}"
        self.vcsa, self.vcsu = root / f"dev/vcsa{tty}", root / f"dev/vcsu{tty}"

    def active(self) -> bool:
        try:
            return self.active_file.read_text().strip() == self.name
        except OSError:
            return False

    def grid(self) -> Grid | None:
        """None while the terminal is being created or changes size between the two reads."""
        try:
            return parse(self.vcsa.read_bytes(), self.vcsu.read_bytes())
        except (OSError, ValueError, struct.error):
            return None
