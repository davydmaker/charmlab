from datetime import datetime, time

from charmlab_status.display import SIZE, Screen, backlight_wanted, render, rgb565
from charmlab_status.display import test_panel as run_panel_test


def test_render_variants():
    for s in (
        Screen(color="green", mode="solid", temp_c=48, cpu=7, ram=38, ip="10.0.0.2"),
        Screen(color="blue", mode="slow", headline="Starting"),
        Screen(color="red", mode="fast", texts=[("Temperatura 82 °C", "red"), ("Backup atrasado", "yellow")], red=True),
    ):
        for ring in (True, False):
            img = render(s, ring, 1)
            assert img.size == (SIZE, SIZE)


def test_ring_blinks():
    s = Screen(color="red", mode="fast")
    on, off = render(s, True), render(s, False)
    assert on.getpixel((120, 3)) == (231, 76, 60)
    assert off.getpixel((120, 3)) != on.getpixel((120, 3))


def test_rgb565():
    from PIL import Image

    img = Image.new("RGB", (2, 1), (255, 0, 0))
    img.putpixel((1, 0), (0, 0, 255))
    assert rgb565(img) == bytes([0xF8, 0x00, 0x00, 0x1F])
    assert len(rgb565(render(Screen()))) == SIZE * SIZE * 2


def test_backlight_hours():
    off, on = time(23, 0), time(7, 0)
    assert backlight_wanted(datetime(2026, 1, 1, 12, 0), off, on, False)
    assert not backlight_wanted(datetime(2026, 1, 1, 23, 30), off, on, False)
    assert not backlight_wanted(datetime(2026, 1, 1, 3, 0), off, on, False)
    assert backlight_wanted(datetime(2026, 1, 1, 3, 0), off, on, True)
    assert not backlight_wanted(datetime(2026, 1, 1, 13, 0), time(13, 0), time(14, 0), False)


def test_panel_test_goes_through_colors_and_speeds(monkeypatch):
    class Panel:
        class spi:
            max_speed_hz = 0

        inits: list[int] = []
        shown: list[tuple[int, bytes]] = []

        def _init(self):
            self.inits.append(self.spi.max_speed_hz)

        def show(self, frame):
            self.shown.append((self.spi.max_speed_hz, frame[:2]))

        def backlight(self, on):
            self.lit = on

    clock = [0.0]
    monkeypatch.setattr("charmlab_status.display.time.monotonic", lambda: clock[0])
    monkeypatch.setattr("charmlab_status.display.time.sleep", lambda s: clock.__setitem__(0, clock[0] + s))
    panel, said = Panel(), []
    run_panel_test(panel, said.append, seconds=5)
    assert panel.lit and len(said) == 7
    assert max(panel.inits) == 2_000_000  # the start-up commands never go fast
    assert [c for _, c in panel.shown[:3]] == [b"\xc8\x00", b"\x04\xa0", b"\x00\x19"]  # red, green, blue
    assert [hz for hz, _ in panel.shown[-5:]] == [5_000_000, 10_000_000, 20_000_000, 30_000_000, 40_000_000]
