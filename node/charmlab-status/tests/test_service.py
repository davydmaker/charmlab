from charmlab_status.readings import Readings
from charmlab_status.service import Service, append_temperature


class FakeReader:
    def __init__(self, readings):
        self.readings = readings

    def every_5s(self):
        pass

    every_30s = every_60s = every_5s


def test_status_follows_the_api(config):
    s = Service(config)
    assert s.snapshot()["led"] == {"color": "blue", "mode": "slow"}
    s.reader = FakeReader(Readings(temp_c=48.5, cpu=7, ram=38, emmc=22, ssd=None, ssd_present=False, uptime_s=86400, clock_synced=True, ip="192.168.1.20",
                                   eth_mbps=1000, docker_active=True, internet_ok=True, latency_ms=18, tailscale=True,
                                   services={"web-app": True, "db": True}))
    sent = []
    s.alerts.send = sent.append
    s.step(["every_5s", "every_30s", "every_60s"], 1000)
    st = s.snapshot()
    assert set(st) == {"led", "summary", "alerts", "node", "network", "internet", "access", "services"}
    assert st["led"] == {"color": "red", "mode": "fast"}
    assert st["alerts"] == [{"id": "ssd", "level": "critical", "text": "SSD disconnected", "since": 1000}]
    assert st["node"] == {"temp_c": 48.5, "cpu": 7, "ram": 38, "emmc": 22, "ssd": None, "uptime_s": 86400}
    assert st["network"] == {"ip": "192.168.1.20", "eth_mbps": 1000}
    assert st["access"] == {"tailscale": True, "tunnel": False}
    assert st["services"] == [{"name": "web-app", "ok": True}, {"name": "db", "ok": True}]
    assert [a.title for a in sent] == ["SSD disconnected"]


def test_temperature_log(tmp_path):
    f = tmp_path / "temperature.csv"
    append_temperature(f, 48.5, 0)
    append_temperature(f, None, 300)
    append_temperature(f, 49.0, 300)
    lines = f.read_text().splitlines()
    assert lines[0] == "time,temp_c" and len(lines) == 3 and lines[2].endswith(",49.0")


def booting(config, **readings):
    s = Service(config)
    s.reader = FakeReader(Readings(**{"ssd_present": True, "docker_active": True, "tunnel_enabled": True, "tunnel_active": True, "clock_synced": True,
                                      "internet_ok": True, "uptime_s": 20, **readings}))
    s.sent = []
    s.alerts.send = s.sent.append
    s.step(["every_5s", "every_30s", "every_60s"], 1000)
    return s


def test_services_still_starting_are_not_problems(config):
    for late in ({"docker_active": False}, {"tunnel_active": False}, {"ssd_present": False}, {"clock_synced": False}):
        s = booting(config, **late)
        assert s.sent == [] and s.snapshot()["summary"] == "Starting", late
        for name in late:
            setattr(s.reader.readings, name, True)
        s.step(["every_5s"], 1030)
        assert s.sent == [] and s.snapshot()["summary"] == "All good"


def test_services_that_never_start_are_problems(config):
    s = booting(config, docker_active=False)
    s.reader.readings.uptime_s = 180
    s.step(["every_5s"], 1160)
    assert [a.title for a in s.sent] == ["Docker stopped"]


def test_docker_that_stops_right_after_starting_is_a_problem(config):
    s = booting(config)
    s.reader.readings.docker_active = False
    s.step(["every_5s"], 1010)
    assert [a.title for a in s.sent] == ["Docker stopped"]


def test_service_is_alive_while_the_checks_run(config, monkeypatch):
    s = booting(config)
    assert s.alive()
    later = s.last_step + 181
    monkeypatch.setattr("charmlab_status.service.time.monotonic", lambda: later)
    assert not s.alive()
    s.step(["every_5s"], 1200)
    assert s.alive()
