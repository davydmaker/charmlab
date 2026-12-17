"""Menu of the rescue terminal: the actions of `charmlab-rescue` for a small keyboard and a small round display.

It draws with the plain escape codes of the Linux console and changes the size of the terminal, which sets the size of
the letters on the display: large in the menu, small in the texts.
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import select
import struct
import subprocess
import sys
import termios
import textwrap
import tty
from collections.abc import Callable, Sequence

from .console import MENU, TERMINAL
from .readings import hostname, network
from .rescue import ACTIONS, COMMAND, available, status

SHELL = 10  # exit status that leaves the user in the shell
# short enough for one line of the menu
LABELS = {"status": "Network status", "network-restart": "Restart network", "wifi-scan": "Wi-Fi nearby", "wifi-join": "Join a Wi-Fi",
          "ssh-restart": "Restart SSH", "firewall-open": "Open firewall", "firewall-close": "Close firewall", "docker-restart": "Restart Docker",
          "logs": "Latest errors", "reboot": "Reboot", "poweroff": "Power off"}
KEYS = {b"\x1b[A": "up", b"\x1b[B": "down", b"\x1b[5~": "pageup", b"\x1b[6~": "pagedown", b"\r": "enter", b"\n": "enter",
        b"\x1b[D": "back", b"\x1b": "back", b"\x7f": "back", b"q": "back", b"k": "up", b"j": "down"}
YELLOW, GREEN, RED, GREY, SELECTED, PLAIN = "1;33", "1;32", "1;31", "1;30", "30;43", "0"


def menu_rows(title: str, labels: Sequence[str], selected: int, footer: str, size: tuple[int, int] = MENU) -> list[tuple[str, str]]:
    """Text and color of each line. The list scrolls to keep the selected line near the middle."""
    cols, rows = size
    room = rows - 2
    first = min(max(0, selected - room // 2), max(0, len(labels) - room))
    out = [(title, YELLOW)]
    for n in range(first, first + room):
        label = labels[n][: cols - 2] if n < len(labels) else ""
        out.append((label, SELECTED if n == selected else PLAIN))
    more = ("^ " if first > 0 else "  ", " v" if first + room < len(labels) else "  ")
    out.append((more[0] + footer[: cols - 4] + more[1], GREY))
    return [(text.center(cols)[:cols], color) for text, color in out]


def wrap(lines: Sequence[str], cols: int = TERMINAL[0]) -> list[str]:
    out: list[str] = []
    for line in lines:
        out += textwrap.wrap(line, cols, subsequent_indent=" ", break_long_words=True) or [""]
    return out


def centered(rows: Sequence[tuple[str, str]], size: tuple[int, int] = TERMINAL) -> list[tuple[str, str]]:
    cols, height = size
    return [("", PLAIN)] * max(0, (height - len(rows)) // 2) + [(text.center(cols)[:cols], color) for text, color in rows][:height]


class Terminal:
    def __init__(self, fd: int = 0):
        self.fd = fd
        self.saved = termios.tcgetattr(fd)
        self.size = os.get_terminal_size(fd)
        self.is_raw = False

    def write(self, text: str) -> None:
        sys.stdout.write(text)
        sys.stdout.flush()

    def resize(self, size: tuple[int, int]) -> None:
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", size[1], size[0], 0, 0))

    def show(self, rows: Sequence[tuple[str, str]], size: tuple[int, int]) -> None:
        self.resize(size)
        # without a new line after the last row, which would scroll the screen
        body = "\r\n".join(f"\x1b[{color}m{text}\x1b[0m" for text, color in rows)
        self.write(f"\x1b[0m\x1b[2J\x1b[H{body}")

    def restore(self) -> None:
        """Back to how the shell had it: over SSH the window is not the size of the display."""
        self.cooked()
        if min(self.size) > 0:
            self.resize(self.size)

    def key(self) -> str:
        """One key, as a name. An escape sequence arrives whole; Esc alone comes by itself."""
        self.raw()
        while True:
            data = os.read(self.fd, 1)
            if not data:
                raise EOFError
            if data == b"\x1b":
                while select.select([self.fd], [], [], 0.05)[0] and len(data) < 6:
                    data += os.read(self.fd, 1)
                    if re.fullmatch(rb"\x1b\[[0-9;]*[A-Za-z~]", data):
                        break
            if data in KEYS:
                return KEYS[data]

    def raw(self) -> None:
        """Keys one by one and without echo. TCSANOW keeps what was typed ahead."""
        if not self.is_raw:
            tty.setraw(self.fd, termios.TCSANOW)
            self.is_raw = True

    def cooked(self) -> None:
        """For the questions of other programs, such as the password of sudo."""
        if self.is_raw:
            termios.tcsetattr(self.fd, termios.TCSANOW, self.saved)
            self.is_raw = False


class Menu:
    def __init__(self, term: Terminal, run: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run):
        self.term = term
        self.run = run

    def choose(self, title: str, labels: Sequence[str], footer: str = "", selected: int = 0) -> int | None:
        while True:
            self.term.show(menu_rows(title, labels, selected, footer), MENU)
            key = self.term.key()
            if key == "enter":
                return selected
            if key == "back":
                return None
            step = {"up": -1, "down": 1, "pageup": -4, "pagedown": 4}[key]
            # the arrows go around; a page stops at the ends
            selected = (selected + step) % len(labels) if abs(step) == 1 else min(max(0, selected + step), len(labels) - 1)

    def page(self, title: str, color: str, lines: Sequence[str], footer: str = "Enter: back") -> None:
        cols, rows = TERMINAL
        text, room, first = wrap(lines), rows - 2, 0
        while True:
            body = [(t.ljust(cols), PLAIN) for t in text[first : first + room]]
            body += [(" " * cols, PLAIN)] * (room - len(body))
            last = max(0, len(text) - room)
            more = f"{first + 1}-{min(first + room, len(text))}/{len(text)}" if last else footer
            self.term.show([(title.center(cols)[:cols], color), *body, (more.center(cols)[:cols], GREY)], TERMINAL)
            key = self.term.key()
            if key in ("enter", "back"):
                return
            first = min(max(0, first + {"up": -1, "down": 1, "pageup": -room, "pagedown": room}[key]), last)

    def confirm(self, question: str) -> bool:
        self.term.show(centered([*((t, PLAIN) for t in wrap([question])), ("", PLAIN), ("Enter: yes   Esc: no", YELLOW)]), TERMINAL)
        while True:
            key = self.term.key()
            if key in ("enter", "back"):
                return key == "enter"

    def working(self, label: str) -> None:
        self.term.show(centered([(label, YELLOW), ("", PLAIN), ("working...", GREY)]), TERMINAL)

    def sudo(self) -> bool:
        """Asks for the password once; sudo remembers it in this terminal for some minutes."""
        if self.run(["sudo", "-n", "true"], capture_output=True).returncode == 0:
            return True
        self.term.show([("", PLAIN), ("", PLAIN), ("Your password, to repair", YELLOW), ("", PLAIN)], TERMINAL)
        self.term.cooked()
        return self.run(["sudo", "-v", "-p", "> "]).returncode == 0

    def action(self, action_id: str) -> tuple[bool, list[str]] | None:
        """Runs one action and returns what it says; None when the user gives up."""
        action, label = ACTIONS[action_id], LABELS[action_id]
        extra: list[str] = []
        network_name: str | None = ""
        if action_id == "wifi-join":
            network_name = self.pick_network()
            if network_name is None:
                return None
            extra = [f"--network={network_name}"]
        if action.confirm and not self.confirm(action.confirm):
            return None
        if not action.root:
            self.working(label)
            result = status()
            return result.ok, result.lines
        if not self.sudo():
            return False, ["Wrong password"]
        if action_id == "wifi-join":
            # it asks for the password of the network itself
            self.term.cooked()
            self.term.show([("", PLAIN), ("", PLAIN), (network_name[: TERMINAL[0]], YELLOW), ("", PLAIN)], TERMINAL)
            p = self.run(["sudo", COMMAND, "--json", "run", action_id, *extra], stdout=subprocess.PIPE, text=True)
        else:
            self.working(label)
            p = self.run(["sudo", COMMAND, "--json", "run", action_id], capture_output=True, text=True)
        try:
            answer = json.loads(p.stdout.strip().splitlines()[-1])
            return bool(answer["ok"]), list(answer["lines"])
        except (ValueError, KeyError, IndexError):
            return False, ["No answer from the action", *(p.stderr or "").splitlines()[-3:]]

    def pick_network(self) -> str | None:
        if not self.sudo():
            return None
        answer = self.action("wifi-scan")
        names = [re.sub(r"^-?\d+ dBm  ", "", line) for line in answer[1]] if answer and answer[0] else []
        if not names:
            self.page("Failed", RED, answer[1] if answer else [])
            return None
        chosen = self.choose("NETWORK", names)
        return None if chosen is None else names[chosen]

    def loop(self) -> int:
        selected = 0
        while True:
            ids = [i for i in ACTIONS if available(ACTIONS[i])]
            labels = [*(LABELS[i] for i in ids), "Terminal", "Log out"]
            chosen = self.choose("RESCUE", labels, network()[0] or hostname(), min(selected, len(labels) - 1))
            if chosen is None:
                continue
            selected = chosen
            if chosen == len(ids):
                self.term.write("\x1b[0m\x1b[2J\x1b[H")
                return SHELL
            if chosen == len(ids) + 1:
                return 0
            answer = self.action(ids[chosen])
            if answer:
                self.page("Done" if answer[0] else "Failed", GREEN if answer[0] else RED, answer[1])


def main() -> int:
    if not sys.stdin.isatty():
        print("the menu needs a terminal", file=sys.stderr)
        return 1
    term = Terminal()
    try:
        term.raw()
        return Menu(term).loop()
    except (KeyboardInterrupt, EOFError):
        return 0
    finally:
        term.restore()
