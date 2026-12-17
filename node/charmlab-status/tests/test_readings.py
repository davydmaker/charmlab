from pathlib import Path

from charmlab_status import readings
from charmlab_status.readings import CpuMeter, backup_age_hours, is_mounted, memory, ssd_present, temperature, uptime


def tree(root: Path) -> Path:
    for i, v in enumerate(("45200", "48500")):
        z = root / f"sys/class/thermal/thermal_zone{i}"
        z.mkdir(parents=True)
        (z / "temp").write_text(v + "\n")
    (root / "proc").mkdir()
    (root / "proc/meminfo").write_text("MemTotal:  4000000 kB\nMemFree: 100 kB\nMemAvailable:  2480000 kB\n")
    (root / "proc/uptime").write_text("86400.55 1000.00\n")
    (root / "proc/mounts").write_text("/dev/mmcblk1p1 / ext4 rw 0 0\n/dev/sda1 /srv ext4 rw 0 0\n")
    (root / "dev/disk/by-uuid").mkdir(parents=True)
    (root / "dev/disk/by-uuid/1234").write_text("")
    return root


def test_proc_and_sys(tmp_path):
    root = tree(tmp_path)
    assert temperature(root) == 48.5
    assert memory(root) == 38.0
    assert uptime(root) == 86400
    assert is_mounted("/srv", root) and not is_mounted("/data", root)
    assert ssd_present("1234", root) and not ssd_present("9999", root) and not ssd_present("", root)


def test_cpu_between_reads(tmp_path):
    (tmp_path / "proc").mkdir()
    stat = tmp_path / "proc/stat"
    stat.write_text("cpu  100 0 100 800 0 0 0 0 0 0\n")
    meter = CpuMeter(tmp_path)
    assert meter.read() is None
    stat.write_text("cpu  150 0 150 900 0 0 0 0 0 0\n")  # 100 busy of 200
    assert meter.read() == 50.0


def test_backup_age(tmp_path):
    assert backup_age_hours(tmp_path) is None
    (tmp_path / "last-backup").write_text("1000\n")
    assert backup_age_hours(tmp_path, now=1000 + 7200) == 2.0


def interface(root: Path, name: str, state: str = "up", speed: str | None = None, wifi: bool = False) -> None:
    dev = root / "sys/class/net" / name
    (dev / "device").mkdir(parents=True)
    (dev / "operstate").write_text(state + "\n")
    if speed:
        (dev / "speed").write_text(speed + "\n")
    if wifi:
        (dev / "phy80211").mkdir()


def test_network_prefers_the_wired_address(tmp_path, monkeypatch):
    monkeypatch.setattr(readings, "ipv4", {"end0": "192.0.2.10", "wlan0": "192.0.2.20"}.get)
    interface(tmp_path, "end0", speed="1000")
    interface(tmp_path, "wlan0", wifi=True)
    assert readings.network(tmp_path) == ("192.0.2.10", 1000)


def test_network_falls_back_to_the_wifi_address(tmp_path, monkeypatch):
    monkeypatch.setattr(readings, "ipv4", {"wlan0": "192.0.2.20"}.get)
    interface(tmp_path, "end0", state="down", speed="-1")
    interface(tmp_path, "wlan0", wifi=True)
    assert readings.network(tmp_path) == ("192.0.2.20", None)
    (tmp_path / "sys/class/net/end0/operstate").write_text("up\n")
    assert readings.network(tmp_path) == ("192.0.2.20", None)


def test_network_without_any_link(tmp_path):
    (tmp_path / "sys/class/net/docker0").mkdir(parents=True)
    interface(tmp_path, "end0", state="down")
    assert readings.network(tmp_path) == (None, None)


def test_a_restarting_unit_is_not_a_problem(config, monkeypatch):
    state = {"docker": "active"}
    monkeypatch.setattr(readings, "unit_state", lambda unit, query="is-active": state[unit])
    r = readings.Reader(config)
    seen: bool | None = None
    for now, expected in (("active", True), ("activating", True), ("active", True), ("unknown", True), ("inactive", False), ("inactive", False), ("active", True)):
        state["docker"] = now
        seen = r.running("docker", seen)
        assert seen is expected, now
    state["docker"] = "inactive"
    assert readings.Reader(config).running("docker", None) is False
