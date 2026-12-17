"""Readings of the node: /proc and /sys, systemd units, network and the configured services.

Every reader takes the file system root as an argument, so tests can point it at a fake tree.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from .config import Config, Service


@dataclass
class Readings:
    """Last value of every check; None means not measured yet or not available."""

    temp_c: float | None = None
    cpu: float | None = None
    ram: float | None = None
    emmc: float | None = None
    ssd: float | None = None  # disk usage of the SSD mount, None when not mounted
    ssd_present: bool | None = None
    uptime_s: int | None = None
    clock_synced: bool = False
    ip: str | None = None
    eth_mbps: int | None = None
    docker_active: bool | None = None
    tunnel_enabled: bool = False
    tunnel_active: bool | None = None
    tailscale: bool | None = None
    internet_ok: bool | None = None
    latency_ms: float | None = None
    services: dict[str, bool] = field(default_factory=dict)
    backup_age_h: float | None = None


def temperature(root: Path = Path("/")) -> float | None:
    """Highest thermal zone in °C."""
    values = []
    for zone in sorted((root / "sys/class/thermal").glob("thermal_zone*/temp")):
        try:
            values.append(int(zone.read_text().strip()) / 1000)
        except (OSError, ValueError):
            continue
    return round(max(values), 1) if values else None


class CpuMeter:
    """CPU usage between two reads of /proc/stat."""

    def __init__(self, root: Path = Path("/")):
        self.path = root / "proc/stat"
        self.last: tuple[int, int] | None = None

    def read(self) -> float | None:
        fields = [int(x) for x in self.path.read_text().splitlines()[0].split()[1:]]
        idle = fields[3] + (fields[4] if len(fields) > 4 else 0)
        total = sum(fields[:8])
        last, self.last = self.last, (idle, total)
        if last is None or total == last[1]:
            return None
        return round(100 * (1 - (idle - last[0]) / (total - last[1])), 1)


def memory(root: Path = Path("/")) -> float | None:
    info = {}
    for line in (root / "proc/meminfo").read_text().splitlines():
        key, _, rest = line.partition(":")
        info[key] = int(rest.split()[0])
    if "MemTotal" not in info or "MemAvailable" not in info:
        return None
    return round(100 * (1 - info["MemAvailable"] / info["MemTotal"]), 1)


def uptime(root: Path = Path("/")) -> int:
    return int(float((root / "proc/uptime").read_text().split()[0]))


def disk_usage(path: str) -> float | None:
    try:
        u = shutil.disk_usage(path)
    except OSError:
        return None
    return round(100 * u.used / u.total, 1) if u.total else None


def is_mounted(mount: str, root: Path = Path("/")) -> bool:
    for line in (root / "proc/mounts").read_text().splitlines():
        parts = line.split()
        if len(parts) > 1 and parts[1] == mount:
            return True
    return False


def ssd_present(uuid: str, root: Path = Path("/")) -> bool:
    return bool(uuid) and (root / "dev/disk/by-uuid" / uuid).exists()


def network(root: Path = Path("/")) -> tuple[str | None, int | None]:
    """IPv4 address of the node and speed of its wired link; the address of the Wi-Fi when the wired side has none."""
    wired: list[tuple[str, int | None]] = []
    wifi: list[str] = []
    for dev in sorted((root / "sys/class/net").glob("*")):
        if dev.name == "lo" or not (dev / "device").exists():
            continue
        try:
            if (dev / "operstate").read_text().strip() != "up":
                continue
        except OSError:
            continue
        if (dev / "phy80211").exists() or (dev / "wireless").exists():
            wifi.append(dev.name)
            continue
        try:
            speed = int((dev / "speed").read_text().strip())
        except (OSError, ValueError):
            speed = 0
        wired.append((dev.name, speed if speed > 0 else None))
    ip = next((a for a in map(ipv4, [*(name for name, _ in wired), *wifi]) if a), None)
    return ip, wired[0][1] if wired else None


def ipv4(interface: str) -> str | None:
    try:
        out = subprocess.run(["ip", "-j", "-4", "addr", "show", "dev", interface], capture_output=True, text=True, timeout=5).stdout
        for entry in json.loads(out or "[]"):
            for addr in entry.get("addr_info", []):
                return addr.get("local")
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return None


def unit_state(unit: str, query: str = "is-active") -> str:
    try:
        return subprocess.run(["systemctl", query, "--", unit], capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def system_state() -> str:
    try:
        return subprocess.run(["systemctl", "is-system-running"], capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def clock_synced(root: Path = Path("/")) -> bool:
    """The board has no clock battery: it starts in the past until systemd-timesyncd reaches a time server."""
    return (root / "run/systemd/timesync/synchronized").exists()


PING_TIME = re.compile(r"time[=<]([\d.]+)")


def ping(host: str, timeout_s: int = 2) -> float | None:
    """Round trip in ms, or None."""
    try:
        r = subprocess.run(["ping", "-n", "-c", "1", "-W", str(timeout_s), "--", host], capture_output=True, text=True, timeout=timeout_s + 3)
    except (OSError, subprocess.SubprocessError):
        return None
    m = PING_TIME.search(r.stdout)
    return float(m.group(1)) if r.returncode == 0 and m else None


def tailscale_up() -> bool | None:
    if not shutil.which("tailscale"):
        return None
    try:
        out = subprocess.run(["tailscale", "status", "--json"], capture_output=True, text=True, timeout=10).stdout
        return json.loads(out).get("BackendState") == "Running"
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def check_service(s: Service, timeout_s: float = 5) -> bool:
    """http: any answer below 500; tcp: the port accepts a connection."""
    if s.type == "tcp":
        host, _, port = s.target.rpartition(":")
        try:
            with socket.create_connection((host.strip("[]"), int(port)), timeout=timeout_s):
                return True
        except (OSError, ValueError):
            return False
    try:
        with urllib.request.urlopen(urllib.request.Request(s.target, method="GET"), timeout=timeout_s) as r:  # noqa: S310 (scheme checked in config.load)
            return r.status < 500
    except urllib.error.HTTPError as e:
        return e.code < 500
    except (OSError, ValueError):
        return False


def backup_age_hours(state_dir: Path, now: float | None = None) -> float | None:
    """Hours since the last successful backup, from /var/lib/charmlab/last-backup; None if no backup ever ran."""
    path = state_dir / "last-backup"
    if not path.exists():
        return None
    text = path.read_text().strip()
    try:
        stamp = float(text)
    except ValueError:
        stamp = path.stat().st_mtime
    return round(((now or time.time()) - stamp) / 3600, 2)


class Reader:
    """Fills a Readings object; each method is one check group of docs/status-display.md."""

    def __init__(self, config: Config, root: Path = Path("/")):
        self.config = config
        self.root = root
        self.cpu = CpuMeter(root)
        self.readings = Readings()
        self.missed: set[str] = set()  # units that were running and failed one check

    def running(self, unit: str, before: bool | None) -> bool:
        """A unit that was running only counts as stopped in the second failed check, so a restart is not a problem."""
        if unit_state(unit) == "active":
            self.missed.discard(unit)
            return True
        if before and unit not in self.missed:
            self.missed.add(unit)
            return True
        self.missed.discard(unit)
        return False

    def every_5s(self) -> None:
        r, c = self.readings, self.config
        r.temp_c = temperature(self.root)
        r.cpu = self.cpu.read()
        r.ram = memory(self.root)
        r.emmc = disk_usage(str(self.root))
        mounted = is_mounted(c.ssd_mount, self.root)
        r.ssd_present = mounted and (ssd_present(c.ssd_uuid, self.root) if c.ssd_uuid else True)
        r.ssd = disk_usage(c.ssd_mount) if r.ssd_present else None
        r.uptime_s = uptime(self.root)
        r.ip, r.eth_mbps = network(self.root)
        r.clock_synced = clock_synced(self.root)

    def every_30s(self) -> None:
        r = self.readings
        if system_state() == "stopping":
            return  # services going down with the node are not problems
        r.docker_active = self.running("docker", r.docker_active)
        r.tunnel_enabled = unit_state("cloudflared", "is-enabled") == "enabled"
        r.tunnel_active = self.running("cloudflared", r.tunnel_active) if r.tunnel_enabled else None
        times = [t for t in (ping("1.1.1.1"), ping("8.8.8.8")) if t is not None]
        r.internet_ok = bool(times)
        r.latency_ms = min(times) if times else None
        r.tailscale = tailscale_up()

    def every_60s(self) -> None:
        r = self.readings
        r.services = {s.name: check_service(s) for s in self.config.services}
        r.backup_age_h = backup_age_hours(self.config.state_dir)


def hostname() -> str:
    return os.uname().nodename
