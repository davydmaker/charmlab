"""Alert lifecycle: one alert when a problem starts, a repeat every few hours, one `resolved` when it ends.

Every alert has the id of its problem, so the Worker can keep one incident per problem. The open problems are kept in
the state directory, so a restart neither repeats an alert nor forgets to say that the problem is over.

Without internet the alerts wait in a queue, also kept there. When the connection is back, what is still going on goes
out as usual, and what started and ended in the meantime goes out as one summary.
"""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import __version__
from .i18n import back, duration, hint, t
from .problems import Problem

log = logging.getLogger(__name__)

LEVEL_ORDER = {"critical": 2, "warning": 1, "resolved": 0}
MAX_MESSAGE = 2000
MAX_ID = 128
RETRY_S = 30  # after a failed delivery
# Cloudflare refuses the default name of urllib before the request reaches the Worker
USER_AGENT = f"charmlab-status/{__version__}"


@dataclass
class Alert:
    level: str
    title: str
    message: str
    source: str = "charmlab-status"
    fields: list[dict[str, str]] = field(default_factory=list)  # short facts, shown under the title where the channel allows it
    id: str = ""  # the same from the start of a problem to its end
    since: int | None = None  # unix time of the start

    def body(self) -> dict[str, object]:
        body = {"level": self.level, "title": self.title[:120], "message": self.message[:MAX_MESSAGE], "source": self.source, "fields": self.fields}
        if self.id:
            body["id"] = self.id[:MAX_ID]
        if self.since is not None:
            body["since"] = self.since
        return body


class SendError(Exception):
    """The Worker could not be reached; the alert should wait in the queue."""


def http_sender(endpoint: str, token: str, timeout_s: float = 15) -> Callable[[Alert], None]:
    def send(alert: Alert) -> None:
        req = urllib.request.Request(  # noqa: S310
            endpoint,
            data=json.dumps(alert.body()).encode(),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": USER_AGENT},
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
    level: str
    since: float
    last_sent: float


class AlertManager:
    def __init__(self, send: Callable[[Alert], None], language: str, host: str, repeat_hours: float, state_dir: Path | None):
        self.send = send
        self.language = language
        self.host = host
        self.repeat_s = repeat_hours * 3600
        self.queue_file = state_dir / "alerts-queue.json" if state_dir else None
        self.active_file = state_dir / "alerts-active.json" if state_dir else None
        self.active: dict[str, Active] = self._load_active()
        self.queue: list[dict] = self._load_queue()  # {"alert": body, "first": the alert that opens the problem}
        self.held = bool(self.queue)  # alerts are waiting from a time without internet
        self.retry_at = 0.0
        # start time of every problem on the display, alerting or not
        self.since: dict[str, float] = {pid: a.since for pid, a in self.active.items()}

    def _load(self, file: Path | None, empty: list | dict) -> list | dict:
        if file and file.exists():
            try:
                data = json.loads(file.read_text())
                if isinstance(data, type(empty)):
                    return data
            except (OSError, ValueError):
                pass
            log.warning("%s unreadable, starting empty", file.name)
        return empty

    def _load_active(self) -> dict[str, Active]:
        try:
            return {pid: Active(**a) for pid, a in self._load(self.active_file, {}).items()}
        except TypeError:
            log.warning("open problems unreadable, starting empty")
            return {}

    def _load_queue(self) -> list[dict]:
        # older versions wrote only the body
        return [e if "alert" in e else {"alert": e, "first": True} for e in self._load(self.queue_file, [])]

    def _save(self, file: Path | None, data: list | dict) -> None:
        if not file:
            return
        try:
            file.parent.mkdir(parents=True, exist_ok=True)
            tmp = file.with_suffix(".tmp")
            tmp.write_text(json.dumps(data))
            tmp.replace(file)
        except OSError as e:  # a full or read-only disk is when the alert matters most
            log.warning("%s not saved: %s", file.name, e)

    def _clock(self, ts: float) -> str:
        return datetime.fromtimestamp(ts).strftime("%H:%M")

    def _alert(self, pid: str, level: str, title: str, when: str, since: float) -> Alert:
        """A blank line separates when it happened from what to do, so the Worker can tell them apart."""
        advice = hint(pid, self.language) if level != "resolved" else ""
        return Alert(level, title, f"{when}\n\n{advice}" if advice else when, id=f"{self.host}:{pid}", since=int(since),
                     fields=[{"name": t("field_node", self.language), "value": self.host}])

    def update(self, problems: list[Problem], now: float, online: bool) -> list[Alert]:
        """Compares the current problems with the active ones and returns the alerts produced in this round."""
        out: list[tuple[Alert, bool]] = []
        lang, host = self.language, self.host
        current = {p.id: p for p in problems}
        self.since = {pid: self.since.get(pid, now) for pid in current}

        for pid, p in current.items():
            if not p.alert:
                continue
            level = p.level or "warning"
            a = self.active.get(pid)
            if a is None:
                self.active[pid] = Active(level, now, now)
                out.append((self._alert(pid, level, p.text, t("since", lang, host=host, time=self._clock(now)), now), True))
                continue
            worse = LEVEL_ORDER.get(level, 0) > LEVEL_ORDER.get(a.level, 0)
            if worse or now - a.last_sent >= self.repeat_s:
                a.last_sent = now
                when = t("since", lang, host=host, time=self._clock(a.since)) if worse else t("still", lang, host=host, duration=duration(now - a.since))
                out.append((self._alert(pid, level, p.text, when, a.since), False))
            a.level = level

        for pid in [pid for pid in self.active if pid not in current or not current[pid].alert]:
            a = self.active.pop(pid)
            out.append((self._alert(pid, "resolved", back(pid, lang), t("resolved", lang, host=host, duration=duration(now - a.since)), a.since), False))

        if out:
            self.queue.extend({"alert": alert.body(), "first": first} for alert, first in out)
            self._save(self.queue_file, self.queue)
            self._save(self.active_file, {pid: asdict(a) for pid, a in self.active.items()})
        if online and now >= self.retry_at:
            self.flush(now)
        elif self.queue and not online:
            self.held = True
        return [alert for alert, _ in out]

    def _batches(self) -> list[tuple[Alert, list[dict]]]:
        """Each alert to send with the queue entries that it covers."""
        if not self.held:
            return [(Alert(**e["alert"]), [e]) for e in self.queue]
        groups: dict[object, list[dict]] = {}
        for n, e in enumerate(self.queue):
            groups.setdefault(e["alert"].get("id") or n, []).append(e)
        out: list[tuple[Alert, list[dict]]] = []
        over: list[list[dict]] = []
        for entries in groups.values():
            last = entries[-1]["alert"]
            if last["level"] == "resolved" and entries[0]["first"] and len(entries) > 1:
                over.append(entries)  # nobody was told that it started
            else:
                out.append((Alert(**last), entries))
        if over:
            lines = "\n".join(f"- {entries[0]['alert']['title']}" for entries in over)
            out.append((Alert("resolved", t("offline_title", self.language, count=len(over)), lines), [e for entries in over for e in entries]))
        return out

    def flush(self, now: float = 0) -> None:
        if not self.queue:
            return
        for alert, entries in self._batches():
            try:
                self.send(alert)
            except SendError as e:
                log.warning("alert not sent, kept in the queue: %s", e)
                self.held = True
                self.retry_at = now + RETRY_S
                break
            self.queue = [e for e in self.queue if not any(e is sent for sent in entries)]
        else:
            self.held = False
        self._save(self.queue_file, self.queue)

    def status_entries(self, problems: list[Problem]) -> list[dict[str, object]]:
        """`alerts` of GET /status: every problem on the display, alerting or not."""
        return [
            {"id": p.id, "level": p.level or "critical", "text": p.text, "since": int(self.since.get(p.id, time.time()))}
            for p in problems
        ]
