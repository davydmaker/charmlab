import struct

from charmlab_status.console import MENU, TERMINAL, Console, draw, parse, window
from charmlab_status.display import COLORS, SIZE


def screen(lines, cols, rows, cursor=(0, 0), attrs=None):
    text = "".join(line.ljust(cols)[:cols] for line in [*lines, *[""] * (rows - len(lines))])
    a = (attrs or {}).get
    body = b"".join(bytes([ord(c) & 0xFF, a(i // cols, 7)]) for i, c in enumerate(text))
    return bytes([rows, cols, *cursor]) + body, struct.pack(f"={len(text)}I", *map(ord, text))


def test_parse_reads_text_colors_and_cursor():
    g = parse(*screen(["olá login:", "ok"], 26, 11, (11, 0), {1: 0x2E}))
    assert (g.cols, g.rows, g.cursor) == (26, 11, (11, 0))
    assert "".join(c for c, _ in g.cells[:10]) == "olá login:"
    assert g.cells[26] == ("o", 0x2E)


def test_window_follows_the_cursor_on_a_larger_console():
    lines = [f"{n:02d}" + "x" * 78 for n in range(25)]
    top = window(parse(*screen(lines, 80, 25, (5, 0))), *TERMINAL)
    assert (top.cols, top.rows) == TERMINAL and top.cells[0][0] + top.cells[1][0] == "00" and top.cursor == (5, 0)
    end = window(parse(*screen(lines, 80, 25, (79, 24))), *TERMINAL)
    assert end.cursor == (25, 10) and end.cells[0][0] == "x"


def lit(img, box):
    x0, y0, x1, y1 = box
    return sum(img.getpixel((x, y)) != (0, 0, 0) for x in range(x0, x1) for y in range(y0, y1))


def test_draw_fits_the_circle():
    for size, ring in ((MENU, "yellow"), (TERMINAL, "blue")):
        cols, rows = size
        img = draw(parse(*screen(["M" * cols] * rows, cols, rows, (0, 0))), cursor_on=False)
        assert img.size == (SIZE, SIZE) and img.getpixel((SIZE // 2, 1)) == COLORS[ring]
        # every letter is inside the ring: nothing is drawn outside the circle
        outside = [(x, y) for x in range(SIZE) for y in range(SIZE)
                   if (x - 119.5) ** 2 + (y - 119.5) ** 2 > 121**2 and img.getpixel((x, y)) != (0, 0, 0)]
        assert outside == []
        assert lit(img, (40, 60, 200, 180)) > 1000


def test_selected_line_has_a_background():
    img = draw(parse(*screen(["", "", "Restart"], *MENU, (0, 0), {2: 0x30})))
    assert img.getpixel((170, 100)) == (241, 196, 15)  # past the text, where no font draws


def test_console_is_active_only_on_its_terminal(tmp_path):
    (tmp_path / "sys/class/tty/tty0").mkdir(parents=True)
    (tmp_path / "dev").mkdir()
    c = Console(tmp_path)
    assert not c.active() and c.grid() is None
    (tmp_path / "sys/class/tty/tty0/active").write_text("tty1\n")
    assert not c.active()
    (tmp_path / "sys/class/tty/tty0/active").write_text("tty8\n")
    vcsa, vcsu = screen(["hi"], 26, 11)
    (tmp_path / "dev/vcsa8").write_bytes(vcsa)
    (tmp_path / "dev/vcsu8").write_bytes(vcsu)
    assert c.active() and c.grid().cells[0][0] == "h"
    (tmp_path / "dev/vcsu8").write_bytes(vcsu[:40])  # the size changed between the two reads
    assert c.grid() is None
