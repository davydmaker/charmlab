"""Command line: run the service, print one status, or preview the display as a PNG."""

from __future__ import annotations

import argparse
import json
import logging
import time
from pathlib import Path

from . import __version__
from .config import DEFAULT_DIR, load


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="charmlab-status", description="Round display, checks, alerts and status API of rock-01.")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--config", type=Path, default=DEFAULT_DIR, help="directory with charmlab-status.toml, services.toml and secrets.env")
    p.add_argument("--state", type=Path, default=Path("/var/lib/charmlab"), help="state directory")
    sub = p.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run the service")
    run.add_argument("--no-display", action="store_true", help="do not drive the round display")
    run.add_argument("-v", "--verbose", action="store_true")
    sub.add_parser("status", help="run every check once and print the /status body")
    render = sub.add_parser("render", help="draw the display into a PNG file")
    render.add_argument("output", type=Path)
    render.add_argument("--sample", choices=["ok", "starting", "problems"], help="use sample values instead of reading the node")
    sub.add_parser("test-display", help="show colors and speeds on the round display, with the service stopped")
    args = p.parse_args(argv)

    if args.command == "render" and args.sample:
        from .display import Screen, render as draw

        samples = {
            "ok": Screen(color="green", mode="solid", temp_c=48.5, cpu=7, ram=38, ip="192.168.1.20"),
            "starting": Screen(color="blue", mode="slow", temp_c=41, ip="192.168.1.20", headline="Starting"),
            "problems": Screen(color="red", mode="fast", temp_c=63, ip="192.168.1.20", texts=[("SSD disconnected", "red"), ("Backup late", "yellow")], red=True),
        }
        draw(samples[args.sample]).save(args.output)
        return 0

    config = load(args.config, args.state)
    from .service import SCHEDULE, Service

    if args.command == "test-display":
        from .display import Gc9a01, test_panel

        d = config.display
        test_panel(Gc9a01(d.spi_device, d.spi_hz, d.gpio_chip, d.dc_line, d.reset_line, d.backlight_line))
        return 0

    if args.command == "run":
        logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(levelname)s %(name)s: %(message)s")
        display = None
        if not args.no_display:
            from .console import Console
            from .display import DisplayLoop, Gc9a01

            d = config.display
            try:
                panel = Gc9a01(d.spi_device, d.spi_hz, d.gpio_chip, d.dc_line, d.reset_line, d.backlight_line)
                display = DisplayLoop(panel, d.backlight_off, d.backlight_on, Console())
            except Exception:
                logging.exception("display not available, running without it")
        service = Service(config, display)
        from .server import serve

        serve(config.listen, config.port, service.snapshot, config.health_token, service.alive)
        service.run()
        return 0

    service = Service(config, alerting=False)
    service.reader.cpu.read()
    time.sleep(1)
    service.step([g for g, _ in SCHEDULE], time.time())
    if args.command == "status":
        print(json.dumps(service.snapshot(), indent=2, ensure_ascii=False))
    else:
        from .display import render as draw
        from .service import build_screen

        draw(build_screen(service.reader.readings, service.problems, config, False, service.host)).save(args.output)
    return 0
