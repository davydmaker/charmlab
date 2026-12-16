#!/usr/bin/env python3
"""Write a Wi-Fi network and an SSH public key into an Armbian image before flashing it.

The node then joins the network on its first boot and accepts the key for root, so the first login setup runs over SSH,
without a monitor, a keyboard or a cable. Needs debugfs and e2fsck (e2fsprogs); runs on Linux and macOS, without root.

Usage: prepare-image.py <image.img> [--country BR] [--interface wlan0] [--key ~/.ssh/id_ed25519.pub]
"""

import argparse
import getpass
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

SECTOR = 512
NETPLAN = "/etc/netplan/30-wifis-dhcp.yaml"
KEYS = "/root/.ssh/authorized_keys"
# Homebrew does not link e2fsprogs into the PATH
EXTRA_PATHS = ("/opt/homebrew/opt/e2fsprogs/sbin", "/usr/local/opt/e2fsprogs/sbin", "/usr/sbin", "/sbin")


def tool(name: str) -> str:
    path = shutil.which(name) or shutil.which(name, path=os.pathsep.join(EXTRA_PATHS))
    if not path:
        sys.exit(f"{name} not found. Install e2fsprogs (apt install e2fsprogs, or brew install e2fsprogs).")
    return path


def ext4_offset(image: Path) -> int:
    """Byte offset of the first ext4 partition, from the MBR or the GPT."""
    with image.open("rb") as f:
        mbr = f.read(SECTOR)
        starts = [struct.unpack_from("<I", mbr, 446 + 16 * i + 8)[0] for i in range(4)]
        header = f.read(92)
        if header[:8] == b"EFI PART":
            table, count, size = struct.unpack_from("<QII", header, 72)
            f.seek(table * SECTOR)
            entries = [f.read(size) for _ in range(count)]
            starts = [struct.unpack_from("<Q", e, 32)[0] for e in entries]
        for start in filter(None, starts):
            f.seek(start * SECTOR + 1024 + 56)
            if f.read(2) == b"\x53\xef":
                return start * SECTOR
    sys.exit("No ext4 partition found. Unpack the .xz first and pass the .img file.")


def read_wifi() -> tuple[str, str]:
    ssid = input("Wi-Fi network name: ").strip()
    password = getpass.getpass("Wi-Fi password (not shown): ")
    if password != getpass.getpass("Repeat the password: "):
        sys.exit("The passwords do not match. Nothing was written.")
    if not 1 <= len(ssid.encode()) <= 32 or not 8 <= len(password) <= 63:
        sys.exit("The name takes 1 to 32 bytes and the password 8 to 63 characters. Nothing was written.")
    # only the derived key is stored, not the password itself; the WPA2 standard sets SHA-1 and 4096 rounds
    return ssid, hashlib.pbkdf2_hmac("sha1", password.encode(), ssid.encode(), 4096, 32).hex()


def netplan(interface: str, country: str, ssid: str, psk: str) -> str:
    return f"""network:
  version: 2
  renderer: networkd
  wifis:
    {interface}:
      optional: true
      dhcp4: yes
      dhcp6: yes
      regulatory-domain: {country}
      access-points:
        {json.dumps(ssid, ensure_ascii=False)}:
          password: "{psk}"
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("image", type=Path)
    parser.add_argument("--country", default="BR", help="two-letter Wi-Fi country code (default: BR)")
    parser.add_argument("--interface", default="wlan0")
    parser.add_argument("--key", type=Path, default=Path.home() / ".ssh/id_ed25519.pub", help="SSH public key")
    args = parser.parse_args()
    if not args.image.is_file():
        parser.error(f"{args.image} is not a file")
    key = args.key.expanduser().read_text()
    if not key.startswith(("ssh-", "ecdsa-", "sk-")):
        parser.error(f"{args.key} is not an SSH public key")

    debugfs, e2fsck = tool("debugfs"), tool("e2fsck")
    target = f"{args.image}?offset={ext4_offset(args.image)}"

    def write(*commands: str) -> None:
        subprocess.run([debugfs, "-w", "-f", "/dev/stdin", target], input="\n".join(commands) + "\n", text=True, capture_output=True, check=True)

    def read(path: str) -> str:
        return subprocess.run([debugfs, "-R", f"cat {path}", target], text=True, capture_output=True, check=True).stdout

    def owned_by_root(path: str, mode: str) -> list[str]:
        return [f"sif {path} mode {mode}", f"sif {path} uid 0", f"sif {path} gid 0"]

    # replacing files with debugfs damages the file system, so each image is written once
    if read(NETPLAN) or read(KEYS):
        sys.exit("This image is already prepared. Unpack the .xz again to start over.")
    config = netplan(args.interface, args.country.upper(), *read_wifi())

    with tempfile.TemporaryDirectory() as tmp:
        files = {NETPLAN: config, KEYS: key}
        commands = ["mkdir /root/.ssh", *owned_by_root("/root/.ssh", "040700")]
        for i, (path, text) in enumerate(files.items()):
            source = Path(tmp) / str(i)
            source.write_text(text)
            commands += [f"write {source} {path}", *owned_by_root(path, "0100600")]
        write(*commands)

    check = subprocess.run([e2fsck, "-fn", target], check=False, text=True, capture_output=True)
    if check.returncode or any(read(path) != text for path, text in files.items()):
        sys.exit("The image was not written correctly. Unpack it again and retry.\n" + check.stdout)
    print("Done. Flash the image, then delete it: it holds the key of your Wi-Fi network.")


if __name__ == "__main__":
    main()
