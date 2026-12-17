# Recovery

## Power cycle

1. `sudo poweroff` over SSH or the rescue dongle; wait for the blue LED to go off.
2. Unplug the board's USB-C cable from the charger, wait 10 seconds and plug it back. The board powers on by itself.
3. Frozen system, no SSH and no dongle: unplug the cable directly.

- Only the board's cable; the charger, switch and panel stay on.
- The Reset button on the board is a hard reset, the same as unplugging for the file systems, and it may keep the SSD enclosure powered. Prefer the cable.

## System on the eMMC does not boot

1. Power on with the recovery microSD in the slot. Armbian's bootloader on the eMMC is expected to try the microSD first.
2. No boot from the microSD: maskrom mode (below).
3. From the microSD: repair the eMMC, or reinstall with `armbian-install` and restore the backup ([maintenance.md](maintenance.md#backup)).

## Maskrom mode

1. On another computer, `rkdeveloptool` and a USB-A to USB-A cable to the upper USB 3.0 port (OTG) of the board.
2. Hold the Maskrom button, power on, release it, and write the Armbian image to the eMMC following Radxa's documentation for the ROCK 4B+.

## Rescue keyboard and round display

A small USB keyboard turns the round display into a login and a menu of repairs, with nothing else to connect. It needs the [round display](status-display.md) working.

1. Plug the keyboard, or its receiver, into a USB 2.0 port of the node. The display changes from the panel to a login.
2. Log in with `<user>` and its password. The menu opens by itself.
3. Choose with the arrows and Enter; Esc goes back. Long texts scroll with the arrows or Page Up and Page Down.
4. `Terminal` opens a shell of 26 columns by 11 lines. Type `menu` to come back.
5. When done, choose `Log out` and remove the keyboard: the session ends and the panel returns. Removing it without logging out also ends the session.

- The menu runs the same [rescue actions](../node/charmlab-status/README.md#rescue-actions) as the dongle. All but `Network status` ask for the password of `sudo`, and the riskier ones also ask for confirmation.
- It uses no network, SSD or Docker. It does need the system running and `charmlab-status` active, since that service draws the display. With either of them down, use HDMI or the dongle.
- The display stays lit while the keyboard is in, even in the hours when it is normally off.

One-time setup on the node, after [installing charmlab-status](../node/charmlab-status/README.md):

1. Plug the keyboard in and find its numbers in the ID column of `lsusb`, such as `1915:1025`.
2. Install the udev rule, the login service and the menu:

```bash
sudo deploy/install-rescue-keyboard.sh <vendor>:<product>
```

- Every other USB keyboard or mouse is blocked as soon as it is plugged in, also with an HDMI monitor. Without this, any keyboard could restart the node with Ctrl+Alt+Del, with no login. Disks, serial adapters and the rescue dongle are not affected.
- The block goes by the model numbers, which a device built for attacks can copy, and it acts a moment after the device connects. It stops mistakes and curious hands; the password is what protects the node. Never enable automatic login on this terminal.
- To use another keyboard, run the script again with its numbers. Lost the keyboard: do it over SSH or the dongle. To remove the block, and with it the login on the round display, delete `/etc/udev/rules.d/99-rescue-keyboard.rules`, run `sudo udevadm control --reload` and plug the keyboard again.
- A system started from the recovery microSD does not have this rule and accepts any keyboard.

## Rescue dongle

An ESP32 USB dongle running [firmware/rescue-bridge](../firmware/rescue-bridge/). It is kept with the recovery microSD, outside the rack.

How it works:

<!-- site-diagram: rescue-dongle -->
```mermaid
flowchart LR
  computer["Phone or computer<br/>page, or nc 192.168.4.1 23"]
  dongle["ESP32 dongle<br/>Wi-Fi access point, page, TCP port 23"]
  node["rock-01<br/>agetty, login, shell"]
  computer <-- "Wi-Fi rock-rescue" --> dongle
  dongle <-- "USB serial, 115200 baud" --> node
```

- The dongle creates its own Wi-Fi network, a page with ready-made repairs and a TCP server on port 23. Bytes from TCP go to the USB serial port and back, at 115200 baud.
- On the node it shows up as a USB serial port. A udev rule names it `/dev/ttyrescue` and starts `agetty` on it, the same login program used on a local console.
- The node side uses no network at all, so it works when Ethernet, the firewall, `sshd` or Tailscale are broken.
- One device on the Wi-Fi network and one TCP connection at a time; a new connection replaces the previous one.

| Situation | Solved? |
| --- | --- |
| Ethernet, switch or router down | Yes |
| `sshd` stopped or misconfigured, firewall blocking, Tailscale down | Yes |
| Boot failure or frozen system | No: HDMI monitor and the [registered keyboard](#rescue-keyboard-and-round-display), power cycle or recovery microSD |

Use:

1. Plug the dongle into a USB 2.0 port and wait about 20 seconds: the node stops Docker, unmounts the SSD and turns its USB port off.
2. Join the `rock-rescue` Wi-Fi network from a phone or a computer. It has no internet while connected.
3. The page opens by itself; if not, go to `http://192.168.4.1`. Log in with `<user>` and its password, and use the buttons: network status, restart network, join another Wi-Fi network, restart SSH, open the firewall for 10 minutes, latest errors, reboot and power off.
   For the full console, from a computer: `nc -v 192.168.4.1 23`, press Enter and log in.
4. When done: Log out on the page, or `exit` and Ctrl+C in `nc`. A connection that drops ends the session and stops what was running in it. Rejoin the home network and unplug the dongle. The SSD and Docker come back by themselves, without a reboot.

- On macOS, the terminal app needs the Local Network permission (System Settings, Privacy & Security, Local Network).
- Use `nc`, not `telnet`: `telnet` sends negotiation bytes that end up in the login prompt.
- Why the SSD goes off: USB 3.0 devices emit noise at 2.4 GHz. With the SSD on, a phone beside the node could not join `rock-rescue`, and a computer in the same room did not see it; with its port off, the signal was about -30 dBm. Services in Docker stop while the dongle is in. The SSD stays on if something on `/srv` is busy: `systemctl status charmlab-rescue`.
- Computer cannot join `rock-rescue`: unplug the dongle, wait 5 seconds and plug it back.

One-time setup on the node, after installation:

1. Find the dongle serial number with the dongle plugged in:

```bash
udevadm info -q property -n /dev/ttyACM0 | grep -E "ID_VENDOR_ID|ID_MODEL_ID|ID_SERIAL_SHORT"
```

2. Install the udev rule, the login override and the service that turns the SSD off, with that serial number:

```bash
sudo deploy/install-rescue-dongle.sh <dongle-serial>
```

3. Unplug and plug the dongle, then check:

```bash
ls -l /dev/ttyrescue
systemctl is-active serial-getty@ttyrescue.service
```

4. Test a login from your computer once and store the dongle.

- Strong password for `<user>`; root has a password (Armbian asks for it on first login).
- Never enable automatic login on this `getty`.
