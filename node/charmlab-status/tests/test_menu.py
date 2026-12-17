import json
import os
import pty
import subprocess

import pytest

from charmlab_status import menu
from charmlab_status.console import MENU, TERMINAL
from charmlab_status.menu import LABELS, SHELL, Menu, menu_rows, wrap
from charmlab_status.rescue import ACTIONS, Result


class FakeTerminal:
    def __init__(self, keys):
        self.keys = list(keys)
        self.screens: list[list[str]] = []

    def show(self, rows, size):
        assert len(rows) <= size[1] and all(len(text) <= size[0] for text, _ in rows)
        self.screens.append([text.strip() for text, _ in rows])

    def key(self):
        return self.keys.pop(0)

    def resize(self, size):
        self.size = size

    def write(self, text):
        self.written = text

    def cooked(self):
        pass


class FakeSudo:
    """Runs nothing: answers as sudo and the rescue command would."""

    def __init__(self, answers=None, password=True):
        self.answers, self.password, self.calls, self.cached = answers or {}, password, [], False

    def __call__(self, cmd, **_):
        self.calls.append(cmd)
        if cmd[:2] == ["sudo", "-n"]:
            return subprocess.CompletedProcess(cmd, 0 if self.cached else 1)
        if cmd[:2] == ["sudo", "-v"]:
            self.cached = self.password
            return subprocess.CompletedProcess(cmd, 0 if self.password else 1)
        ok, lines = self.answers[cmd[4]]
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"action": cmd[4], "ok": ok, "lines": lines}) + "\n", "")


@pytest.fixture(autouse=True)
def node(monkeypatch):
    monkeypatch.setattr(menu, "available", lambda a: not a.needs_ssd)
    monkeypatch.setattr(menu, "network", lambda: ("192.168.1.20", None))
    monkeypatch.setattr(menu, "status", lambda: Result(True, ["Address: 192.168.1.20"]))


def go_to(action_id):
    ids = [i for i in ACTIONS if not ACTIONS[i].needs_ssd]
    return ["down"] * ids.index(action_id) + ["enter"]


def test_every_action_has_a_label_that_fits():
    assert set(LABELS) == set(ACTIONS)
    assert max(map(len, LABELS.values())) <= MENU[0] - 2


def test_menu_scrolls_with_the_selection():
    labels = [f"item {n}" for n in range(9)]
    first = menu_rows("RESCUE", labels, 0, "ip")
    assert len(first) == MENU[1] and first[0][0].strip() == "RESCUE" and "item 0" in first[1][0] and first[-1][0].strip().endswith("v")
    last = menu_rows("RESCUE", labels, 8, "ip")
    assert "item 8" in last[-2][0] and last[-1][0].strip().startswith("^")
    assert [t for t, color in last if color == menu.SELECTED] == [last[-2][0]]


def test_wrap_breaks_long_words():
    assert all(len(line) <= TERMINAL[0] for line in wrap(["x" * 70, "Every port is reachable from the home network for 10 minutes."]))


def test_arrows_go_around_and_log_out_ends():
    term = FakeTerminal(["up", "enter"])
    assert Menu(term, FakeSudo()).loop() == 0


def test_terminal_leaves_to_the_shell():
    term = FakeTerminal(["up", "up", "enter"])
    assert Menu(term, FakeSudo()).loop() == SHELL


def test_action_without_root_shows_its_answer():
    term = FakeTerminal([*go_to("status"), "enter", "up", "enter"])
    sudo = FakeSudo()
    Menu(term, sudo).loop()
    assert sudo.calls == [] and any("Address: 192.168.1.20" in s for s in term.screens)


def test_repair_asks_first_and_takes_the_password_once():
    sudo = FakeSudo({"network-restart": (True, ["Network restarted"]), "ssh-restart": (False, ["SSH did not start"])})
    keys = [*go_to("network-restart"), "enter", "enter", "down", "down", "down", "enter", "enter", "up", "up", "up", "up", "up", "enter"]
    term = FakeTerminal(keys)
    assert Menu(term, sudo).loop() == 0
    assert [c for c in sudo.calls if c[1] == "-v"] == [["sudo", "-v", "-p", "> "]]
    assert ["sudo", menu.COMMAND, "--json", "run", "network-restart"] in sudo.calls
    assert [s[0] for s in term.screens if s[0] in ("Done", "Failed")] == ["Done", "Failed"]


def test_refused_question_runs_nothing():
    sudo = FakeSudo()
    ids = [i for i in ACTIONS if not ACTIONS[i].needs_ssd]
    Menu(FakeTerminal([*go_to("reboot"), "back", *["down"] * (len(ids) + 1 - ids.index("reboot")), "enter"]), sudo).loop()
    assert sudo.calls == []


def test_wifi_is_chosen_from_the_list():
    sudo = FakeSudo({"wifi-scan": (True, ["-40 dBm  --odd name", "-70 dBm  other"]), "wifi-join": (True, ["Connected"])})
    m = Menu(FakeTerminal(["enter", "enter"]), sudo)
    assert m.action("wifi-join") == (True, ["Connected"])
    assert sudo.calls[-1][-1] == "--network=--odd name"


def test_wrong_password_and_empty_answer_are_failures():
    assert Menu(FakeTerminal([]), FakeSudo(password=False)).action("logs") == (False, ["Wrong password"])

    def silent(cmd, **_):
        return subprocess.CompletedProcess(cmd, 1 if "run" in cmd else 0, "", "boom")

    assert Menu(FakeTerminal([]), silent).action("logs") == (False, ["No answer from the action", "boom"])


def test_terminal_reads_keys_typed_ahead():
    main, side = pty.openpty()
    try:
        term = menu.Terminal(side)
        term.raw()
        os.write(main, b"\x1b[A\x1b[6~\rjx\x7f")
        assert [term.key() for _ in range(5)] == ["up", "pagedown", "enter", "down", "back"]
        os.write(main, b"\x1b")
        assert term.key() == "back"
        term.resize(MENU)
        assert os.get_terminal_size(side) == MENU
    finally:
        os.close(main)
        os.close(side)


def test_terminal_gets_its_size_back():
    main, side = pty.openpty()
    try:
        menu.Terminal(side).resize((120, 40))
        term = menu.Terminal(side)
        term.raw()
        term.show([("RESCUE", menu.YELLOW)], MENU)
        assert os.get_terminal_size(side) == MENU
        term.restore()
        assert os.get_terminal_size(side) == (120, 40) and not term.is_raw
    finally:
        os.close(main)
        os.close(side)
