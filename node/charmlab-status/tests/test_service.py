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
    s.reader = FakeReader(Readings(temp_c=48.5, cpu=7, ram=38, emmc=22, ssd=None, ssd_present=False, uptime_s=86400, ip="192.168.1.20",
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
