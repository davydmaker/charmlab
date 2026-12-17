"""The running service: checks on their schedules, problems, alerts, the display and the HTTP API."""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime
from pathlib import Path

from .alerts import AlertManager, http_sender
from .config import Config
from .display import Screen
from .i18n import t
from .problems import Evaluator, Problem, led
from .readings import Reader, Readings, hostname

log = logging.getLogger(__name__)

SCHEDULE = (("every_5s", 5), ("every_30s", 30), ("every_60s", 60))
TEMPERATURE_LOG_S = 300
STALLED_S = 180  # no round of checks for this long: something hung, such as a disk that stopped answering
BOOT_GRACE_S = 180  # after the node turns on, the longest wait for the services to start and the clock to be right


def build_status(r: Readings, problems: list[Problem], alerts: AlertManager, config: Config, starting: bool) -> dict:
    """Body of GET /status (docs/status-api.md)."""
    lang = config.language
    return {
        "led": led(problems, starting),
        "summary": t("starting", lang) if starting and not problems else t("all_good", lang) if not problems else problems[0].text,
        "alerts": alerts.status_entries(problems),
        "node": {"temp_c": r.temp_c, "cpu": r.cpu, "ram": r.ram, "emmc": r.emmc, "ssd": r.ssd, "uptime_s": r.uptime_s},
        "network": {"ip": r.ip, "eth_mbps": r.eth_mbps},
        "internet": {"ok": bool(r.internet_ok), "latency_ms": r.latency_ms},
        "access": {"tailscale": bool(r.tailscale), "tunnel": bool(r.tunnel_active)},
        "services": [{"name": s.name, "ok": r.services.get(s.name, True)} for s in config.services],
    }


def build_screen(r: Readings, problems: list[Problem], config: Config, starting: bool, host: str) -> Screen:
    state = led(problems, starting)
    return Screen(
        host=host,
        color=state["color"],
        mode=state["mode"],
        temp_c=r.temp_c,
        cpu=r.cpu,
        ram=r.ram,
        ip=r.ip,
        texts=[(p.text, p.color) for p in problems],
        headline=t("starting", config.language) if starting and not problems else "",
        red=any(p.color == "red" for p in problems),
    )


def append_temperature(path: Path, temp_c: float | None, now: float) -> None:
    if temp_c is None:
        return
    new = not path.exists()
    with path.open("a", encoding="utf-8") as f:
        if new:
            f.write("time,temp_c\n")
        f.write(f"{datetime.fromtimestamp(now).isoformat(timespec='seconds')},{temp_c}\n")


class Service:
    def __init__(self, config: Config, display=None, root: Path = Path("/"), alerting: bool = True):
        self.config = config
        self.alerting = alerting
        self.host = hostname()
        self.reader = Reader(config, root)
        self.evaluator = Evaluator(config)
        send = http_sender(config.alerts_endpoint, config.alerts_token) if config.alerts_endpoint and config.alerts_token else None
        if send is None and alerting:
            log.warning("alerts disabled: endpoint or ALERTS_TOKEN missing")
        self.alerts = AlertManager(send or (lambda alert: None), config.language, self.host, config.repeat_hours,
                                   config.state_dir if alerting else None)
        self.display = display
        self.lock = threading.Lock()
        self.problems: list[Problem] = []
        self.ran: set[str] = set()
        self.ready = False
        self.last_step = time.monotonic()
        self.status = build_status(self.reader.readings, [], self.alerts, config, True)

    @property
    def starting(self) -> bool:
        """Until everything is up or the grace time is over, what is not running yet is not a problem."""
        if not self.ready and len(self.ran) == len(SCHEDULE):
            r = self.reader.readings
            up = r.ssd_present is not False and r.docker_active is not False and r.tunnel_active is not False
            self.ready = (up and r.clock_synced) or r.uptime_s is None or r.uptime_s >= BOOT_GRACE_S
        return not self.ready

    def snapshot(self) -> dict:
        with self.lock:
            return self.status

    def alive(self) -> bool:
        """False when the checks stopped: an old answer would say that all is good."""
        return time.monotonic() - self.last_step < STALLED_S

    def step(self, due: list[str], now: float) -> None:
        """Runs the due check groups, then refreshes problems, alerts, status and display."""
        for group in due:
            try:
                getattr(self.reader, group)()
            except Exception:
                log.exception("check group %s failed", group)
            self.ran.add(group)
            if group == "every_60s":
                self.evaluator.update_services(self.reader.readings.services)
        r = self.reader.readings
        problems = [] if self.starting else self.evaluator.evaluate(r, now)
        if not self.starting and self.alerting:
            self.alerts.update(problems, now, online=bool(r.internet_ok))
        status = build_status(r, problems, self.alerts, self.config, self.starting)
        with self.lock:
            self.problems, self.status = problems, status
        self.last_step = time.monotonic()
        if self.display:
            self.display.update(build_screen(r, problems, self.config, self.starting, self.host))

    def run(self) -> None:
        # the monotonic clock starts at boot: from 0, the slower checks would wait for the first minute of uptime
        last = {group: float("-inf") for group, _ in SCHEDULE}
        last_log = 0.0
        self.config.state_dir.mkdir(parents=True, exist_ok=True)
        if self.display:
            self.display.update(build_screen(self.reader.readings, [], self.config, True, self.host))
        while True:
            mono = time.monotonic()
            due = [g for g, every in SCHEDULE if mono - last[g] >= every]
            for g in due:
                last[g] = mono
            if due:
                self.step(due, time.time())
            if mono - last_log >= TEMPERATURE_LOG_S and not self.starting:
                last_log = mono
                try:
                    append_temperature(self.config.state_dir / "temperature.csv", self.reader.readings.temp_c, time.time())
                except OSError:
                    log.exception("temperature log")
            time.sleep(0.5)
