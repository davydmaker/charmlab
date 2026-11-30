"""Alert lifecycle: one alert when a problem starts, a repeat every few hours, one `resolved` when it ends.

Without internet the alerts wait in a queue (kept in the state directory) and go out as one summary when the
connection is back.
"""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from .i18n import duration, t
from .problems import Problem

log = logging.getLogger(__name__)

LEVEL_ORDER = {"critical": 2, "warning": 1, "resolved": 0}
MAX_MESSAGE = 2000


@dataclass
class Alert:
    level: str
    title: str
    message: str
    source: str = "charmlab-status"

    def body(self) -> dict[str, str]:
        return {"level": self.level, "title": self.title[:120], "message": self.message[:MAX_MESSAGE], "source": self.source}


class SendError(Exception):
    """The Worker could not be reached; the alert should wait in the queue."""


def http_sender(endpoint: str, token: str, timeout_s: float = 15) -> Callable[[Alert], None]:
    def send(alert: Alert) -> None:
        req = urllib.request.Request(  # noqa: S310
            endpoint,
            data=json.dumps(alert.body()).encode(),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as r:  # noqa: S310 (https checked in config.load)
                if r.status != 202:
                    raise SendError(f"status {r.status}")
        except urllib.error.HTTPError as e:
            if e.code in (400, 401):
                # a request the Worker will never accept: drop it instead of queueing forever
                log.error("alert rejected by the Worker (%s): %s", e.code, alert.title)
                return
            raise SendError(f"status {e.code}") from e
        except OSError as e:
            raise SendError(str(e)) from e

    return send


@dataclass
class Active:
    problem: Problem
    since: float
    last_sent: float


class AlertManager:
    def __init__(self, send: Callable[[Alert], None], language: str, host: str, repeat_hours: float, queue_file: Path | None):
        self.send = send
        self.language = language
        self.host = host
        self.repeat_s = repeat_hours * 3600
        self.queue_file = queue_file
        self.active: dict[str, Active] = {}
        self.queue: list[dict[str, str]] = self._load_queue()
        self.held = bool(self.queue)  # alerts are waiting from a time without internet
        self.since: dict[str, float] = {}  # start time of every problem on the display, alerting or not

    def _load_queue(self) -> list[dict[str, str]]:
        if self.queue_file and self.queue_file.exists():
            try:
                return json.loads(self.queue_file.read_text())
            except (OSError, ValueError):
                log.warning("alert queue unreadable, starting empty")
        return []

    def _save_queue(self) -> None:
        if not self.queue_file:
            return
        self.queue_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.queue_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.queue))
        tmp.replace(self.queue_file)

    def _clock(self, ts: float) -> str:
        return datetime.fromtimestamp(ts).strftime("%H:%M")

    def update(self, problems: list[Problem], now: float, online: bool) -> list[Alert]:
        """Compares the current problems with the active ones and returns the alerts produced in this round."""
        out: list[Alert] = []
        lang, host = self.language, self.host
        current = {p.id: p for p in problems}
        self.since = {pid: self.since.get(pid, now) for pid in current}

        for pid, p in current.items():
            if not p.alert:
                continue
            a = self.active.get(pid)
            if a is None:
                self.active[pid] = Active(p, now, now)
                out.append(Alert(p.level or "warning", p.text, t("since", lang, host=host, text=p.text, time=self._clock(now))))
            else:
                if LEVEL_ORDER.get(p.level or "", 0) > LEVEL_ORDER.get(a.problem.level or "", 0):
                    # got worse (temperature warning to critical): alert again now
                    a.last_sent = now
                    out.append(Alert(p.level or "warning", p.text, t("since", lang, host=host, text=p.text, time=self._clock(a.since))))
                elif now - a.last_sent >= self.repeat_s:
                    a.last_sent = now
                    out.append(Alert(p.level or "warning", p.text, t("still", lang, host=host, text=p.text, duration=duration(now - a.since))))
                a.problem = p

        for pid in [pid for pid in self.active if pid not in current or not current[pid].alert]:
            a = self.active.pop(pid)
            text = a.problem.text
            out.append(Alert("resolved", t("resolved_title", lang, text=text), t("resolved", lang, host=host, text=text, duration=duration(now - a.since))))

        for alert in out:
            self.queue.append(alert.body())
        if out:
            self._save_queue()
        if online:
            self.flush()
        elif self.queue:
            self.held = True
        return out

    def flush(self) -> None:
        """Sends what is waiting. Alerts held while offline go out as one summary; the rest go one by one."""
        if not self.queue:
            return
        if self.held and len(self.queue) > 1:
            level = max((a["level"] for a in self.queue), key=lambda lv: LEVEL_ORDER.get(lv, 0))
            lines = "\n".join(f"- {a['title']}" for a in self.queue)
            batches = [(Alert(level, t("offline_title", self.language, count=len(self.queue)), lines), len(self.queue))]
        else:
            batches = [(Alert(**a), 1) for a in self.queue]
        for alert, count in batches:
            try:
                self.send(alert)
            except SendError as e:
                log.warning("alert not sent, kept in the queue: %s", e)
                self.held = True
                break
            self.queue = self.queue[count:]
        else:
            self.held = False
        self._save_queue()

    def status_entries(self, problems: list[Problem]) -> list[dict[str, object]]:
        """`alerts` of GET /status: every problem on the display, alerting or not."""
        return [
            {"id": p.id, "level": p.level or "critical", "text": p.text, "since": int(self.since.get(p.id, time.time()))}
            for p in problems
        ]
