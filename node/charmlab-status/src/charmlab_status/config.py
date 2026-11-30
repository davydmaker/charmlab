"""Configuration: /etc/charmlab/charmlab-status.toml, services.toml and secrets.env."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from datetime import time
from pathlib import Path

DEFAULT_DIR = Path("/etc/charmlab")


@dataclass(frozen=True)
class Service:
    name: str
    type: str  # "http" or "tcp"
    target: str
    exposed: bool = False


@dataclass(frozen=True)
class Thresholds:
    temperature_warning_c: float = 70
    temperature_warning_minutes: float = 10
    temperature_critical_c: float = 80
    disk_warning_percent: float = 80
    backup_warning_hours: float = 26


@dataclass(frozen=True)
class Display:
    spi_device: str = "/dev/spidev2.0"
    spi_hz: int = 40_000_000
    gpio_chip: str = "gpiochip4"
    dc_line: int = 28
    reset_line: int = 29
    backlight_line: int = 3
    backlight_off: time = time(23, 0)
    backlight_on: time = time(7, 0)


@dataclass(frozen=True)
class Config:
    language: str = "en"
    listen: str = "0.0.0.0"  # noqa: S104 (the status panel reads the API over the LAN)
    port: int = 8080
    alerts_endpoint: str = ""
    repeat_hours: float = 6
    thresholds: Thresholds = field(default_factory=Thresholds)
    display: Display = field(default_factory=Display)
    ssd_mount: str = "/srv"
    ssd_uuid: str = ""
    services: tuple[Service, ...] = ()
    alerts_token: str = ""
    health_token: str = ""
    state_dir: Path = Path("/var/lib/charmlab")


def _time(text: str) -> time:
    hours, minutes = text.split(":")
    return time(int(hours), int(minutes))


def read_env(path: Path) -> dict[str, str]:
    """KEY=VALUE lines; blank lines and # comments are ignored."""
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def load(directory: Path = DEFAULT_DIR, state_dir: Path | None = None) -> Config:
    main = tomllib.loads((directory / "charmlab-status.toml").read_text(encoding="utf-8"))
    services_file = directory / "services.toml"
    raw_services = tomllib.loads(services_file.read_text(encoding="utf-8")).get("service", []) if services_file.exists() else []
    secrets = read_env(directory / "secrets.env")

    services = []
    for s in raw_services:
        if s.get("type") not in ("http", "tcp"):
            raise ValueError(f"service {s.get('name')!r}: type must be http or tcp")
        if s["type"] == "http" and not str(s.get("target", "")).startswith(("http://", "https://")):
            raise ValueError(f"service {s.get('name')!r}: http target must start with http:// or https://")
        services.append(Service(name=s["name"], type=s["type"], target=s["target"], exposed=bool(s.get("exposed", False))))

    d = main.get("display", {})
    display = Display(
        spi_device=d.get("spi_device", Display.spi_device),
        spi_hz=int(d.get("spi_hz", Display.spi_hz)),
        gpio_chip=d.get("gpio_chip", Display.gpio_chip),
        dc_line=int(d.get("dc_line", Display.dc_line)),
        reset_line=int(d.get("reset_line", Display.reset_line)),
        backlight_line=int(d.get("backlight_line", Display.backlight_line)),
        backlight_off=_time(d.get("backlight_off", "23:00")),
        backlight_on=_time(d.get("backlight_on", "07:00")),
    )
    t = main.get("thresholds", {})
    thresholds = Thresholds(**{k: float(v) for k, v in t.items() if k in Thresholds.__dataclass_fields__})
    alerts_endpoint = main.get("alerts", {}).get("endpoint", "")
    if alerts_endpoint and not alerts_endpoint.startswith("https://"):
        raise ValueError("alerts.endpoint must start with https://")
    language = main.get("language", "en")
    if language not in ("en", "pt-BR"):
        raise ValueError("language must be en or pt-BR")
    return Config(
        language=language,
        listen=main.get("http", {}).get("listen", "0.0.0.0"),  # noqa: S104
        port=int(main.get("http", {}).get("port", 8080)),
        alerts_endpoint=alerts_endpoint,
        repeat_hours=float(main.get("alerts", {}).get("repeat_hours", 6)),
        thresholds=thresholds,
        display=display,
        ssd_mount=main.get("storage", {}).get("ssd_mount", "/srv"),
        ssd_uuid=main.get("storage", {}).get("ssd_uuid", ""),
        services=tuple(services),
        alerts_token=secrets.get("ALERTS_TOKEN", ""),
        health_token=secrets.get("HEALTH_TOKEN", ""),
        state_dir=state_dir or Path("/var/lib/charmlab"),
    )
