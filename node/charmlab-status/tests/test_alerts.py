import json

import pytest

from charmlab_status.alerts import Alert, AlertManager, SendError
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
    assert "rock-01: SSD disconnected since" in box.sent[0].message
    m.update([SSD], 3600, True)
    assert len(box.sent) == 1
    m.update([SSD], 6 * 3600, True)
    assert box.sent[-1].message == "rock-01: SSD disconnected, still going after 6 h"
    m.update([], 6 * 3600 + 720, True)
    assert box.sent[-1].level == "resolved"
    assert box.sent[-1].message == "rock-01: SSD disconnected resolved after 6 h 12 min"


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
    assert box.sent[1].message == "rock-01: SSD desconectado resolvido depois de 1 min"
