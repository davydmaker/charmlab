"""Rescue actions: a short, fixed list of repairs for a node that lost its network.

The rescue dongle page and the rescue menu of the round display run these actions; `charmlab-rescue` is the same list on
the command line. Nothing here needs the SSD, Docker or the network.
"""

from __future__ import annotations

import argparse
import getpass
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .readings import disk_usage, is_mounted, network, ping, temperature, unit_state

COMMAND = "/usr/local/sbin/charmlab-rescue"
NETPLAN = Path("/etc/netplan/30-wifis-dhcp.yaml")
FIREWALL_MINUTES = 10
FIREWALL_UNIT = "charmlab-rescue-firewall"
WIFI_WAIT_S = 40
UNITS = ("ssh", "ufw", "docker", "charmlab-status")


@dataclass
class Result:
    ok: bool
    lines: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Action:
    id: str
    label: str
    run: Callable[..., Result]
    confirm: str = ""  # question to ask before running; empty when nothing is interrupted
    root: bool = True
    needs_ssd: bool = False


def sh(*args: str, timeout_s: float = 30, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    """Runs a command with English messages; a missing command or a timeout is a failure, never an exception."""
    # fixed PATH: a login without root has no sbin, where iw and netplan are
    env = {**os.environ, "LC_ALL": "C", "PATH": "/usr/sbin:/usr/bin:/sbin:/bin"}
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout_s, input=stdin, env=env)
    except (OSError, subprocess.SubprocessError) as e:
        return subprocess.CompletedProcess(args, 127, "", str(e))


def clean(text: str) -> str:
    """Network names and log lines come from outside: no control characters reach the terminal."""
    return "".join(c if c.isprintable() else " " for c in text).rstrip()


def ssid_text(escaped: str) -> str:
    """`iw` prints every byte outside ASCII as \\xNN."""
    raw = re.sub(rb"\\x([0-9a-fA-F]{2})", lambda m: bytes.fromhex(m.group(1).decode()), escaped.encode())
    return clean(raw.decode("utf-8", "replace"))


def output(p: subprocess.CompletedProcess[str]) -> list[str]:
    return [clean(line) for line in (p.stdout + p.stderr).splitlines() if line.strip()]


# ---------- network ----------


def wifi_interface(root: Path = Path("/")) -> str | None:
    for dev in sorted((root / "sys/class/net").glob("*")):
        if (dev / "phy80211").exists() or (dev / "wireless").exists():
            return dev.name
    return None


def wifi_name(interface: str) -> str | None:
    """Name of the network the interface is connected to."""
    m = re.search(r"^\s*SSID: (.+)$", sh("iw", "dev", interface, "link").stdout, re.M)
    return ssid_text(m.group(1)) if m else None


def gateway() -> str | None:
    m = re.search(r"^default via (\S+)", sh("ip", "-4", "route").stdout, re.M)
    return m.group(1) if m else None


def status() -> Result:
    ip, mbps = network()
    wifi = wifi_interface()
    name = wifi_name(wifi) if wifi else None
    gw = gateway()
    internet = ping("1.1.1.1") is not None
    names = sh("getent", "ahostsv4", "debian.org", timeout_s=8).returncode == 0
    temp = temperature()
    lines = [
        f"Address: {ip or 'none'}",
        f"Cable: {f'{mbps} Mbps' if mbps else 'not connected'}",
        f"Wi-Fi: {name or 'not connected'}",
        f"Router: {'none' if not gw else 'ok' if ping(gw) is not None else 'no answer'}{f' ({gw})' if gw else ''}",
        f"Internet: {'ok' if internet else 'no answer'}",
        f"Names (DNS): {'ok' if names else 'failing'}",
        *(f"{unit}: {unit_state(unit)}" for unit in UNITS),
        f"SSD: {'mounted' if is_mounted('/srv') else 'off'}",
        f"eMMC: {disk_usage('/')}% used",
        f"Temperature: {'unknown' if temp is None else f'{round(temp)} °C'}",
    ]
    return Result(bool(ip and internet and names), lines)


def wait_address(seconds: float, ready: Callable[[], bool] = lambda: True) -> str | None:
    end = time.monotonic() + seconds
    while True:
        ip, _ = network()
        if ip and ready():
            return ip
        if time.monotonic() >= end:
            return None
        time.sleep(1)


def network_restart() -> Result:
    p = sh("netplan", "apply", timeout_s=60)
    if p.returncode:
        return Result(False, ["The network configuration was refused:", *output(p)[-5:]])
    ip = wait_address(WIFI_WAIT_S)
    return Result(bool(ip), [f"Network restarted, address {ip}" if ip else "Network restarted, but there is no address yet"])


def wifi_scan() -> Result:
    interface = wifi_interface()
    if not interface:
        return Result(False, ["No Wi-Fi interface"])
    sh("ip", "link", "set", interface, "up")
    found: dict[str, float] = {}
    signal = -100.0
    for line in sh("iw", "dev", interface, "scan", timeout_s=20).stdout.splitlines():
        line = line.strip()
        if line.startswith("signal:"):
            signal = float(line.split()[1])
        elif line.startswith("SSID: ") and line[6:].strip():
            name = ssid_text(line[6:])
            found[name] = max(signal, found.get(name, -100.0))
    names = sorted(found, key=lambda n: -found[n])
    return Result(bool(names), [f"{round(found[n])} dBm  {n}" for n in names[:20]] or ["No network found"])


def netplan_wifi(interface: str, ssid: str, password: str, previous: str = "") -> str:
    """The Wi-Fi file of netplan. Only the derived WPA2 key is stored, as the standard defines it."""
    country = re.search(r"^\s*regulatory-domain: (\S+)", previous, re.M)
    lines = ["network:", "  version: 2", "  renderer: networkd", "  wifis:", f"    {interface}:", "      optional: true",
             "      dhcp4: yes", "      dhcp6: yes"]
    if country:
        lines.append(f"      regulatory-domain: {country.group(1)}")
    lines += ["      access-points:", f"        {json.dumps(ssid, ensure_ascii=False)}:"]
    if password:
        key = hashlib.pbkdf2_hmac("sha1", password.encode(), ssid.encode(), 4096, 32).hex()
        lines.append(f'          password: "{key}"')
    else:
        lines[-1] += " {}"
    return "\n".join(lines) + "\n"


def write_private(path: Path, text: str) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)


def wifi_join(ssid: str = "", password: str = "", path: Path = NETPLAN) -> Result:
    """Joins another network and goes back to the previous one when it does not connect."""
    interface = wifi_interface()
    if not interface:
        return Result(False, ["No Wi-Fi interface"])
    if not 1 <= len(ssid.encode()) <= 32 or not ssid.isprintable():
        return Result(False, ["The network name takes 1 to 32 bytes"])
    if password and not 8 <= len(password) <= 63:
        return Result(False, ["The password takes 8 to 63 characters"])

    previous = path.read_text(encoding="utf-8") if path.exists() else None
    write_private(path, netplan_wifi(interface, ssid, password, previous or ""))
    ip = None
    try:
        p = sh("netplan", "apply", timeout_s=60)
        ip = None if p.returncode else wait_address(WIFI_WAIT_S, lambda: wifi_name(interface) == ssid)
    finally:
        # also when interrupted: the node never stays on a network that does not work
        if not ip:
            if previous is None:
                path.unlink(missing_ok=True)
            else:
                write_private(path, previous)
            sh("netplan", "apply", timeout_s=60)
    if ip:
        return Result(True, [f"Connected to {ssid}, address {ip}"])
    reason = output(p)[-3:] if p.returncode else ["Check the name and the password"]
    return Result(False, [f"Could not join {ssid}; the previous network is back", *reason])


# ---------- access ----------


def ssh_restart() -> Result:
    check = sh("sshd", "-t")
    if check.returncode:
        return Result(False, ["SSH was not restarted: its configuration has errors", *output(check)[-5:]])
    p = sh("systemctl", "restart", "ssh")
    return Result(p.returncode == 0, ["SSH restarted"] if p.returncode == 0 else ["SSH did not start", *output(p)[-5:]])


def firewall_rule(operation: str) -> list[subprocess.CompletedProcess[str]]:
    """The rule lives only in memory, so a reboot also closes the firewall."""
    position = ["1"] if operation == "-I" else []
    return [sh(tool, "-w", operation, "INPUT", *position, "-m", "comment", "--comment", "charmlab-rescue", "-j", "ACCEPT")
            for tool in ("iptables", "ip6tables")]


def firewall_close() -> Result:
    for _ in range(5):  # removes repeated rules too
        if all(p.returncode for p in firewall_rule("-D")):
            break
    return Result(not any(p.returncode == 0 for p in firewall_rule("-C")), ["Firewall closed, the usual rules are back"])


def firewall_open() -> Result:
    sh("systemctl", "stop", f"{FIREWALL_UNIT}.timer")
    firewall_close()
    timer = sh("systemd-run", "--collect", f"--unit={FIREWALL_UNIT}", f"--on-active={FIREWALL_MINUTES}min", COMMAND, "run", "firewall-close")
    if timer.returncode:
        # without the timer nothing would close it again
        return Result(False, ["The firewall stays closed: the timer did not start", *output(timer)[-3:]])
    ok = all(p.returncode == 0 for p in firewall_rule("-I"))
    if not ok:
        firewall_close()
    return Result(ok, [f"Firewall open for {FIREWALL_MINUTES} minutes"] if ok else ["The firewall rule was refused"])


# ---------- system ----------


def docker_restart() -> Result:
    p = sh("systemctl", "restart", "docker", timeout_s=120)
    return Result(p.returncode == 0, ["Docker restarted"] if p.returncode == 0 else ["Docker did not start", *output(p)[-5:]])


def logs() -> Result:
    p = sh("journalctl", "-b", "-p", "err", "-n", "30", "--no-pager", "-q", "-o", "short")
    return Result(p.returncode == 0, output(p) or ["No errors since the last boot"])


def later(*command: str) -> subprocess.CompletedProcess[str]:
    """A few seconds later, so the answer still gets out."""
    return sh("systemd-run", "--collect", "--on-active=3", *command)


def reboot() -> Result:
    p = later("systemctl", "reboot")
    return Result(p.returncode == 0, ["Rebooting, back in about 30 seconds"] if p.returncode == 0 else output(p))


def poweroff() -> Result:
    p = later("systemctl", "poweroff")
    text = ["Powering off. To turn it on again, unplug the power cable and plug it back"]
    return Result(p.returncode == 0, text if p.returncode == 0 else output(p))


ACTIONS: dict[str, Action] = {a.id: a for a in (
    Action("status", "Network status", status, root=False),
    Action("network-restart", "Restart network", network_restart, "Connections drop for a few seconds. Continue?"),
    Action("wifi-scan", "Wi-Fi networks nearby", wifi_scan),
    Action("wifi-join", "Join a Wi-Fi network", wifi_join, "The node leaves the current Wi-Fi network. Continue?"),
    Action("ssh-restart", "Restart SSH", ssh_restart),
    Action("firewall-open", f"Open the firewall for {FIREWALL_MINUTES} minutes", firewall_open,
           f"Every port is reachable from the home network for {FIREWALL_MINUTES} minutes. Continue?"),
    Action("firewall-close", "Close the firewall", firewall_close),
    Action("docker-restart", "Restart Docker", docker_restart, "Every service stops and starts again. Continue?", needs_ssd=True),
    Action("logs", "Latest errors", logs),
    Action("reboot", "Reboot", reboot, "The node restarts. Continue?"),
    Action("poweroff", "Power off", poweroff, "The node only comes back by unplugging its power cable. Continue?"),
)}


def available(action: Action) -> bool:
    return not action.needs_ssd or is_mounted("/srv")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="charmlab-rescue", description="Rescue actions of rock-01.")
    parser.add_argument("--json", action="store_true", help="one JSON line, for the dongle page")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="the actions")
    run = sub.add_parser("run", help="run one action")
    run.add_argument("action", choices=list(ACTIONS))
    run.add_argument("--network", help="name of the network for wifi-join; the password is always asked for")
    sub.add_parser("menu", help="the same actions as a menu, for the round display")
    args = parser.parse_args(argv)

    if args.command == "menu":
        from .menu import main as menu

        return menu()

    if args.command == "list":
        if args.json:
            print(json.dumps([{"id": a.id, "label": a.label, "confirm": a.confirm, "available": available(a)} for a in ACTIONS.values()]))
        else:
            for a in ACTIONS.values():
                print(f"{a.id:16} {a.label}{'' if available(a) else ' (needs the SSD)'}")
        return 0

    # the rescue dongle may leave in the middle of a repair: finish it without the terminal
    signal.signal(signal.SIGHUP, signal.SIG_IGN)
    action = ACTIONS[args.action]
    if action.root and os.geteuid() != 0:
        result = Result(False, ["This action needs sudo"])
    elif not available(action):
        result = Result(False, ["The SSD is off, so this action is not available"])
    elif action.id == "wifi-join":
        # asked for, never taken from the command line, where other users and the log would see it
        result = wifi_join(args.network or input("Network name: ").strip(), getpass.getpass("Password (empty for an open network): "))
    else:
        result = action.run()

    if args.json:
        print(json.dumps({"action": action.id, "ok": result.ok, "lines": result.lines}, ensure_ascii=False))
    else:
        print("\n".join(result.lines))
    return 0 if result.ok else 1


if __name__ == "__main__":
    sys.exit(main())
