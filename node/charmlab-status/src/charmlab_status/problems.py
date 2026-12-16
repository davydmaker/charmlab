"""Problems from the readings, and the LED state of the whole rack (table in docs/alerts.md)."""

from __future__ import annotations

from dataclasses import dataclass

from .config import Config
from .i18n import t
from .readings import Readings

COLOR_RANK = {"red": 3, "yellow": 2, "blue": 1, "green": 0}
MODE_RANK = {"fast": 2, "slow": 1, "solid": 0}
LEVEL_RANK = {"critical": 2, "warning": 1, None: 0}


@dataclass(frozen=True)
class Problem:
    id: str
    level: str | None  # "critical", "warning", or None for problems that never alert from here
    text: str
    color: str
    mode: str
    alert: bool  # False: shown on the display and the panel, alerted by another layer or not at all

    @property
    def rank(self) -> tuple[int, int, int]:
        return (COLOR_RANK[self.color], MODE_RANK[self.mode], LEVEL_RANK[self.level])


class Evaluator:
    """Turns readings into problems. Keeps the little state some rules need (temperature window, service debounce)."""

    SERVICE_FAILURES = 2  # consecutive failed checks before a service counts as down

    def __init__(self, config: Config):
        self.config = config
        self.hot_since: float | None = None
        self.service_failures: dict[str, int] = {}

    def update_services(self, results: dict[str, bool]) -> None:
        for name, ok in results.items():
            self.service_failures[name] = 0 if ok else self.service_failures.get(name, 0) + 1

    def evaluate(self, r: Readings, now: float) -> list[Problem]:
        c, th, lang = self.config, self.config.thresholds, self.config.language
        out: list[Problem] = []

        if r.ssd_present is False:
            out.append(Problem("ssd", "critical", t("ssd", lang), "red", "fast", True))
        if r.docker_active is False:
            out.append(Problem("docker", "critical", t("docker", lang), "red", "solid", True))

        if r.temp_c is not None and r.temp_c > th.temperature_warning_c:
            if self.hot_since is None:
                self.hot_since = now
        else:
            self.hot_since = None
        if r.temp_c is not None and r.temp_c > th.temperature_critical_c:
            out.append(Problem("temp", "critical", t("temp", lang, value=round(r.temp_c)), "red", "fast", True))
        elif self.hot_since is not None and now - self.hot_since >= th.temperature_warning_minutes * 60:
            out.append(Problem("temp", "warning", t("temp", lang, value=round(r.temp_c)), "yellow", "slow", True))

        for disk, value in (("emmc", r.emmc), ("ssd", r.ssd)):
            if value is not None and value > th.disk_warning_percent:
                label = "eMMC" if disk == "emmc" else "SSD"
                out.append(Problem(f"disk-{disk}", "warning", t("disk", lang, disk=label, value=round(value)), "yellow", "solid", True))

        for s in c.services:
            if self.service_failures.get(s.name, 0) >= self.SERVICE_FAILURES:
                out.append(Problem(f"service:{s.name}", "critical", t("service", lang, name=s.name), "yellow", "solid", not s.exposed))

        if r.tunnel_enabled and r.tunnel_active is False:
            out.append(Problem("tunnel", "warning", t("tunnel", lang), "yellow", "solid", True))
        if r.backup_age_h is not None and r.backup_age_h > th.backup_warning_hours:
            out.append(Problem("backup", "warning", t("backup", lang), "yellow", "solid", True))
        if r.internet_ok is False:
            # the outside watch reports the node as unreachable; here it only shows and holds the alert queue
            out.append(Problem("internet", None, t("internet", lang), "red", "solid", False))

        return sorted(out, key=lambda p: p.rank, reverse=True)


def led(problems: list[Problem], starting: bool) -> dict[str, str]:
    """Color and blink mode of the most severe state."""
    if problems:
        top = max(problems, key=lambda p: p.rank)
        return {"color": top.color, "mode": top.mode}
    if starting:
        return {"color": "blue", "mode": "slow"}
    return {"color": "green", "mode": "solid"}
