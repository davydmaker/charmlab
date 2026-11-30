from pathlib import Path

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
