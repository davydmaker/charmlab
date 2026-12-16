import json
import re

import pytest

from charmlab_status import alerts
from charmlab_status.alerts import Alert, AlertManager, SendError
from charmlab_status.i18n import hint
from charmlab_status.problems import Problem

SSD = Problem("ssd", "critical", "SSD disconnected", "red", "fast", True)
TEMP_W = Problem("temp", "warning", "Temperature 74 °C", "yellow", "slow", True)
TEMP_C = Problem("temp", "critical", "Temperature 82 °C", "red", "fast", True)
NET = Problem("internet", None, "No internet", "red", "solid", False)


class Box:
    def __init__(self):
        self.sent: list[Alert] = []
        self.fail = False

    def __call__(self, alert: Alert):
        if self.fail:
            raise SendError("offline")
        self.sent.append(alert)


@pytest.fixture
def box():
    return Box()


def manager(box, tmp_path, lang="en"):
    return AlertManager(box, lang, "rock-01", 6, tmp_path / "queue.json")


def test_start_repeat_resolve(box, tmp_path):
    m = manager(box, tmp_path)
    m.update([SSD], 0, True)
    assert [a.level for a in box.sent] == ["critical"] and box.sent[0].title == "SSD disconnected"
    assert re.fullmatch(r"rock-01, since \d\d:\d\d\n\nDocker is down with it\. .+", box.sent[0].message)
    m.update([SSD], 3600, True)
    assert len(box.sent) == 1
    m.update([SSD], 6 * 3600, True)
    assert box.sent[-1].message.startswith("rock-01, still going after 6 h\n\n")
    m.update([], 6 * 3600 + 720, True)
    assert box.sent[-1].level == "resolved"
    assert box.sent[-1].message == "rock-01, after 6 h 12 min"


def test_escalation_alerts_again(box, tmp_path):
    m = manager(box, tmp_path)
    m.update([TEMP_W], 0, True)
    m.update([TEMP_C], 60, True)
    assert [a.level for a in box.sent] == ["warning", "critical"]


def test_non_alerting_problem_is_silent(box, tmp_path):
    m = manager(box, tmp_path)
    m.update([NET], 0, True)
    assert box.sent == []
    assert m.status_entries([NET])[0]["id"] == "internet"


def test_offline_queue_becomes_summary(box, tmp_path):
    m = manager(box, tmp_path)
    m.update([SSD, NET], 0, False)
    m.update([NET], 60, False)
    assert box.sent == []
    assert len(json.loads((tmp_path / "queue.json").read_text())) == 2  # survives a restart
    m.update([], 120, True)
    assert len(box.sent) == 1
    assert box.sent[0].title == "2 alerts while offline" and box.sent[0].level == "critical"
    assert "- SSD disconnected" in box.sent[0].message and "- Resolved: SSD disconnected" in box.sent[0].message
    assert json.loads((tmp_path / "queue.json").read_text()) == []


def test_failed_send_is_kept(box, tmp_path):
    m = manager(box, tmp_path)
    box.fail = True
    m.update([SSD], 0, True)
    assert box.sent == [] and len(m.queue) == 1
    box.fail = False
    m.flush()
    assert [a.title for a in box.sent] == ["SSD disconnected"]


def test_online_alerts_go_one_by_one(box, tmp_path):
    m = manager(box, tmp_path)
    m.update([SSD, TEMP_C], 0, True)
    assert [a.title for a in box.sent] == ["SSD disconnected", "Temperature 82 °C"]


def test_portuguese_messages(box, tmp_path):
    m = manager(box, tmp_path, "pt-BR")
    p = Problem("ssd", "critical", "SSD desconectado", "red", "fast", True)
    m.update([p], 0, True)
    m.update([], 90, True)
    assert box.sent[1].title == "Resolvido: SSD desconectado"
    assert box.sent[1].message == "rock-01, depois de 1 min"


def test_every_alerting_problem_says_what_to_do():
    for problem_id in ("ssd", "docker", "temp", "disk-emmc", "disk-ssd", "service:web-app", "tunnel", "backup"):
        assert hint(problem_id, "en") and hint(problem_id, "pt-BR"), problem_id
    assert hint("unknown", "en") == ""


def test_alerts_carry_short_facts(box, tmp_path):
    m = manager(box, tmp_path)
    m.update([SSD], 0, True, temp_c=51.4)
    m.update([], 240, True)
    names = [[f["name"] for f in a.fields] for a in box.sent]
    assert names == [["Node", "Since", "Temperature"], ["Node", "Duration"]]
    assert box.sent[0].fields[2]["value"] == "51 °C" and box.sent[1].fields[1]["value"] == "4 min"


def test_queue_written_by_an_older_version_is_still_sent(box, tmp_path):
    (tmp_path / "queue.json").write_text(json.dumps([{"level": "warning", "title": "a", "message": "b", "source": "c"}]))
    manager(box, tmp_path).update([], 0, True)
    assert box.sent[0].title == "a" and box.sent[0].fields == []


def test_failed_delivery_waits_before_the_next_try(tmp_path):
    tries = []

    def refuse(alert):
        tries.append(alert)
        raise SendError("status 403")

    m = manager(refuse, tmp_path)
    for now in range(0, 60, 5):
        m.update([SSD], now, True)
    assert len(tries) == 2 and len(m.queue) == 1


def test_request_does_not_use_the_default_client_name(monkeypatch):
    seen = {}

    class Answer:
        status = 202

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

    def urlopen(request, timeout):
        seen.update(request.header_items())
        return Answer()

    monkeypatch.setattr(alerts.urllib.request, "urlopen", urlopen)
    alerts.http_sender("https://alerts.example/alerts", "x")(Alert("warning", "a", "b"))
    assert seen["User-agent"].startswith("charmlab-status/")
