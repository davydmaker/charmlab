from datetime import datetime, time

from charmlab_status.display import SIZE, Screen, backlight_wanted, render, rgb565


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
