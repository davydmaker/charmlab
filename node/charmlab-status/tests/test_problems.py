from dataclasses import replace

from charmlab_status.problems import Evaluator, led
from charmlab_status.readings import Readings


def healthy() -> Readings:
    return Readings(temp_c=50, cpu=5, ram=30, emmc=20, ssd=10, ssd_present=True, docker_active=True, internet_ok=True,
                    tunnel_enabled=True, tunnel_active=True, services={"web-app": True, "db": True}, backup_age_h=3)


def ids(problems):
    return [p.id for p in problems]


def test_healthy_is_green(config):
    e = Evaluator(config)
    assert e.evaluate(healthy(), 0) == []
    assert led([], starting=False) == {"color": "green", "mode": "solid"}
    assert led([], starting=True) == {"color": "blue", "mode": "slow"}


def test_ssd_and_docker(config):
    p = Evaluator(config).evaluate(replace(healthy(), ssd_present=False, ssd=None, docker_active=False), 0)
    assert ids(p) == ["ssd", "docker"]  # red fast before red solid
    assert led(p, False) == {"color": "red", "mode": "fast"}
    assert p[0].text == "SSD disconnected" and p[0].level == "critical"


def test_temperature_window_and_critical(config):
    e = Evaluator(config)
    hot = replace(healthy(), temp_c=74)
    assert e.evaluate(hot, 0) == []
    assert e.evaluate(hot, 9 * 60) == []
    w = e.evaluate(hot, 10 * 60)
    assert ids(w) == ["temp"] and w[0].level == "warning" and w[0].text == "Temperature 74 °C"
    c = e.evaluate(replace(healthy(), temp_c=82.4), 11 * 60)
    assert c[0].level == "critical" and (c[0].color, c[0].mode) == ("red", "fast")
    assert e.evaluate(healthy(), 12 * 60) == []
    assert e.evaluate(hot, 13 * 60) == []  # the window starts again


def test_disks_tunnel_backup_internet(config):
    r = replace(healthy(), emmc=85, tunnel_active=False, backup_age_h=30, internet_ok=False)
    p = Evaluator(config).evaluate(r, 0)
    assert set(ids(p)) == {"disk-emmc", "tunnel", "backup", "internet"}
    assert next(x for x in p if x.id == "disk-emmc").text == "eMMC 85%"
    assert not next(x for x in p if x.id == "internet").alert
    assert led(p, False) == {"color": "red", "mode": "solid"}


def test_tunnel_ignored_when_not_enabled(config):
    assert Evaluator(config).evaluate(replace(healthy(), tunnel_enabled=False, tunnel_active=None), 0) == []


def test_services_need_two_failures(config):
    e = Evaluator(config)
    e.update_services({"web-app": False, "db": False})
    assert e.evaluate(healthy(), 0) == []
    e.update_services({"web-app": False, "db": False})
    p = {x.id: x for x in e.evaluate(healthy(), 0)}
    assert p["service:db"].alert and not p["service:web-app"].alert  # exposed: the outside watch alerts
    assert p["service:db"].text == "db down"
    e.update_services({"web-app": True, "db": True})
    assert e.evaluate(healthy(), 0) == []


def test_portuguese(config):
    e = Evaluator(replace(config, language="pt-BR"))
    p = e.evaluate(replace(healthy(), ssd_present=False, internet_ok=False), 0)
    assert [x.text for x in p] == ["SSD desconectado", "Sem internet"]
