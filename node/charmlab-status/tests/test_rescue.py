import json
import stat
from subprocess import CompletedProcess

import pytest

from charmlab_status import rescue


class Shell:
    """Records the commands and answers them from a table of prefixes."""

    def __init__(self, answers=()):
        self.calls = []
        self.answers = dict(answers)

    def __call__(self, *args, **_):
        self.calls.append(args)
        line = " ".join(args)
        for prefix, answer in self.answers.items():
            if line.startswith(prefix):
                code, out = answer(args) if callable(answer) else answer
                return CompletedProcess(args, code, out, "")
        return CompletedProcess(args, 0, "", "")

    def ran(self, prefix):
        return [c for c in self.calls if " ".join(c).startswith(prefix)]


@pytest.fixture
def shell(monkeypatch):
    s = Shell()
    monkeypatch.setattr(rescue, "sh", s)
    monkeypatch.setattr(rescue, "WIFI_WAIT_S", 0)
    monkeypatch.setattr(rescue, "wifi_interface", lambda: "wlan0")
    monkeypatch.setattr(rescue, "network", lambda: ("192.0.2.20", None))
    return s


def test_wifi_file_keeps_the_country_and_hides_the_password():
    # WPA2 test vector of IEEE 802.11i: "password" on the network "IEEE"
    text = rescue.netplan_wifi("wlan0", "IEEE", "password", "      regulatory-domain: BR\n")
    assert "f42c6fc52df0ebef9ebb4b90b38a5f902e83fe1b135a70e23aed762e9710a12e" in text
    assert "regulatory-domain: BR" in text
    assert '"password"' not in text
    assert '"Open": {}' in rescue.netplan_wifi("wlan0", "Open", "")
    assert '"a\\"b: #c"' in rescue.netplan_wifi("wlan0", 'a"b: #c', "12345678")


def test_wifi_join_connects(shell, tmp_path):
    shell.answers = {"iw dev wlan0 link": (0, "Connected to 00:00:00:00:00:00\n\tSSID: New\n")}
    path = tmp_path / "wifi.yaml"
    path.write_text("old")
    r = rescue.wifi_join("New", "12345678", path)
    assert r.ok and "192.0.2.20" in r.lines[0]
    assert '"New"' in path.read_text()
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_wifi_join_goes_back_when_it_fails(shell, tmp_path):
    shell.answers = {"iw dev wlan0 link": (0, "Not connected.")}
    path = tmp_path / "wifi.yaml"
    path.write_text("old")
    assert not rescue.wifi_join("New", "wrong-password", path).ok
    assert path.read_text() == "old"
    assert len(shell.ran("netplan apply")) == 2
    path.unlink()
    assert not rescue.wifi_join("New", "wrong-password", path).ok
    assert not path.exists()


def test_wifi_join_goes_back_when_interrupted(shell, tmp_path, monkeypatch):
    def interrupt(*_):
        raise KeyboardInterrupt

    monkeypatch.setattr(rescue, "wait_address", interrupt)
    path = tmp_path / "wifi.yaml"
    path.write_text("old")
    with pytest.raises(KeyboardInterrupt):
        rescue.wifi_join("New", "12345678", path)
    assert path.read_text() == "old" and len(shell.ran("netplan apply")) == 2


@pytest.mark.parametrize(("ssid", "password"), [("", "12345678"), ("x" * 33, "12345678"), ("New", "short"), ("a\nb", "12345678")])
def test_wifi_join_refuses_bad_input(shell, tmp_path, ssid, password):
    path = tmp_path / "wifi.yaml"
    assert not rescue.wifi_join(ssid, password, path).ok
    assert not path.exists() and not shell.calls


def test_wifi_scan_sorts_by_signal(shell):
    shell.answers = {"iw dev wlan0 scan": (0, "BSS a\n\tsignal: -70.00 dBm\n\tSSID: Far\nBSS b\n\tsignal: -40.00 dBm\n\tSSID: Near\x1b[2J\nBSS c\n\tsignal: -50.00 dBm\n\tSSID: Far\nBSS d\n\tsignal: -30.00 dBm\n\tSSID: \n")}
    assert rescue.wifi_scan().lines == ["-40 dBm  Near [2J", "-50 dBm  Far"]


def test_network_names_with_accents(shell):
    shell.answers = {"iw dev wlan0 link": (0, "Connected to 00:00:00:00:00:00\n\tSSID: Caf\\xc3\\xa9 5G\n")}
    assert rescue.wifi_name("wlan0") == "Café 5G"


def test_ssh_is_not_restarted_with_a_broken_configuration(shell):
    shell.answers = {"sshd -t": (255, "/etc/ssh/sshd_config line 3: bad option\n")}
    r = rescue.ssh_restart()
    assert not r.ok and "line 3" in r.lines[1]
    assert not shell.ran("systemctl restart")


def rules(shell):
    """iptables and ip6tables with a real count of the rescue rules."""
    count = {"iptables": 0, "ip6tables": 0}

    def answer(args):
        tool, operation = args[0], args[2]
        if operation == "-I":
            count[tool] += 1
            return 0, ""
        if not count[tool]:
            return 1, ""
        if operation == "-D":
            count[tool] -= 1
        return 0, ""

    shell.answers.update({"iptables": answer, "ip6tables": answer})
    return count


def test_firewall_opens_once_and_closes(shell):
    count = rules(shell)
    assert rescue.firewall_open().ok and rescue.firewall_open().ok
    assert count == {"iptables": 1, "ip6tables": 1}
    timer = " ".join(shell.ran("systemd-run")[0])
    assert "--on-active=10min" in timer and timer.endswith("charmlab-rescue run firewall-close")
    assert rescue.firewall_close().ok
    assert count == {"iptables": 0, "ip6tables": 0}


def test_firewall_stays_closed_without_the_timer(shell):
    count = rules(shell)
    shell.answers["systemd-run"] = (1, "no bus\n")
    assert not rescue.firewall_open().ok
    assert count == {"iptables": 0, "ip6tables": 0}


def test_power_actions_answer_before_they_run(shell):
    assert rescue.reboot().ok and rescue.poweroff().ok
    assert [c[-1] for c in shell.calls] == ["reboot", "poweroff"]
    assert all("--on-active=3" in c for c in shell.calls)


def test_list_and_permissions(shell, monkeypatch, capsys):
    monkeypatch.setattr(rescue, "is_mounted", lambda mount: False)
    assert rescue.main(["--json", "list"]) == 0
    items = {i["id"]: i for i in json.loads(capsys.readouterr().out)}
    assert items["docker-restart"]["available"] is False and items["reboot"]["confirm"]
    monkeypatch.setattr(rescue.os, "geteuid", lambda: 1000)
    assert rescue.main(["--json", "run", "reboot"]) == 1
    assert json.loads(capsys.readouterr().out)["lines"] == ["This action needs sudo"]
    monkeypatch.setattr(rescue.os, "geteuid", lambda: 0)
    assert rescue.main(["run", "docker-restart"]) == 1
    assert "SSD is off" in capsys.readouterr().out
    assert not shell.calls


def test_unknown_action_is_refused(shell):
    with pytest.raises(SystemExit):
        rescue.main(["run", "rm"])


def test_missing_command_is_a_failure():
    assert rescue.sh("charmlab-no-such-command").returncode == 127
