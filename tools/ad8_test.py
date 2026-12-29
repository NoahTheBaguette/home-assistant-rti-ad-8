#!/usr/bin/env python3
"""Test the AD-8 link from a computer. Usage: python ad8_test.py BRIDGE_IP [PORT]"""

import socket
import sys

if len(sys.argv) < 2:
    sys.exit(__doc__)
host = sys.argv[1]
port = int(sys.argv[2]) if len(sys.argv) > 2 else 20108

STEPS = [
    ("*ZN05SRC07", "Zone 5 should turn ON and play input 7"),
    ("`SMTONR05", "Zone 5 should MUTE"),
    ("`SMTOFR05", "Zone 5 should UNMUTE"),
    ("`SVLDNR05", "Slightly quieter"),
    ("`SVLUPR05", "Slightly louder"),
    ("`SLDONR05", "Loudness ON (more bass at low volume, may be subtle)"),
    ("`SLDOFR05", "Loudness OFF"),
    ("*ZN05VOL40", "Note how loud this is"),
    ("*ZN05VOL45", "Louder or quieter than the last one? Louder = higher is louder"),
    ("`SRMOFR05", "Zone 5 should turn OFF"),
]


def send(command):
    with socket.create_connection((host, port), timeout=3) as link:
        link.sendall((command + "\r").encode("ascii"))
        link.settimeout(1)
        try:
            return link.recv(256)
        except TimeoutError:
            return b""


print("Before starting: play something on input 7 with the SOURCE volume very low.")
for command, expect in STEPS:
    input(f"\nPress Enter to send {command}  ({expect})")
    print("Reply from amp:", send(command) or "none")

print("\nType any command to send it (e.g. *ZN05STA00), or blank to quit.")
while command := input("> ").strip():
    print("Reply from amp:", send(command) or "none")
