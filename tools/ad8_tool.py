#!/usr/bin/env python3
"""RTI AD-8 helper tools. Usage: python3 ad8_tool.py [BRIDGE_IP] [PORT]

Needs only Python 3. Works through a serial-to-Ethernet bridge in TCP Server mode.
"""

import re
import socket
import sys
import time

STATUS = re.compile(r"#(\d\d),([01]),([01]),(\d\d),-(\d\d)")


def ask(prompt, default=None):
    hint = f" [{default}]" if default is not None else ""
    return input(f"{prompt}{hint}: ").strip() or (str(default) if default is not None else "")


def ask_number(prompt, low, high, default=None):
    while True:
        answer = ask(f"{prompt} ({low}-{high})", default)
        if answer.isdigit() and low <= int(answer) <= high:
            return int(answer)
        print("Please enter a number in that range.")


class Amp:
    def __init__(self, host, port):
        self.address = (host, port)

    def send(self, command):
        """Send one command and return whatever comes back within a second."""
        with socket.create_connection(self.address, timeout=3) as link:
            link.sendall((command + "\r").encode("ascii", "ignore"))
            link.settimeout(0.2)
            reply, end = b"", time.time() + 1
            while time.time() < end:
                try:
                    data = link.recv(256)
                except socket.timeout:
                    if reply:
                        break
                    continue
                if not data:
                    break
                reply += data
        return reply.decode("ascii", "ignore").replace("\r", " ").strip()


def describe(reply):
    if not reply:
        return "no reply (check wiring, baud rate, or try a null-modem adapter)"
    if "#?" in reply:
        return "rejected by the amp (#?)"
    match = STATUS.search(reply)
    if not match:
        return reply
    zone, power, mute, source, volume = match.groups()
    return (f"zone {int(zone)}: {'ON' if power == '1' else 'off'}, source {int(source)}, "
            f"volume number {int(volume)}{', MUTED' if mute == '1' else ''}")


def run(amp, command):
    reply = amp.send(command)
    print(f"  {command} -> {describe(reply)}")
    return reply


def guided_test(amp):
    print("\nThis checks every control on one zone. Play something quietly on one input.")
    zone = ask_number("Which zone should I test", 1, 8)
    source = ask_number("Which input is playing", 1, 8)
    quiet = ask_number("Starting volume number (higher is quieter)", 40, 80, 60)
    prefix = f"*ZN{zone:02d}"
    steps = [
        (f"SRC{source:02d}", f"Zone {zone} turns on and selects input {source}"),
        (f"VOL{quiet:02d}", "Volume is set to your quiet starting level"),
        ("MUT01", "Zone mutes"),
        ("MUT00", "Zone unmutes"),
        ("VOLUP", "Slightly louder"),
        ("VOLDN", "Slightly quieter"),
        ("STA00", "Nothing changes; the amp reports its status"),
        ("PWR00", "Zone turns off"),
    ]
    for code, expected in steps:
        if ask(f"\nExpected: {expected}. Enter to send, q to stop").lower() == "q":
            return
        run(amp, prefix + code)


def all_status(amp):
    print()
    for zone in range(1, 9):
        print(" ", describe(amp.send(f"*ZN{zone:02d}STA00")))


def volume_finder(amp):
    print("\nFinds your preferred limits. Lower numbers are LOUDER.")
    zone = ask_number("Zone", 1, 8)
    source = ask_number("Input that is playing", 1, 8)
    prefix = f"*ZN{zone:02d}"
    run(amp, f"{prefix}SRC{source:02d}")
    level = 70
    print("Starting very quiet. Press Enter to get louder.")
    print("Type a when you can just hear it, s to stop at your maximum.")
    quietest = None
    while level >= 20:
        run(amp, f"{prefix}VOL{level:02d}")
        answer = ask("Enter / a / s").lower()
        if answer == "a":
            quietest = level
        elif answer == "s":
            break
        level -= 2
    level = max(level, 20)
    print(f"\nLoudest: {level}   Quietest: {quietest or 'not marked'}")
    run(amp, f"{prefix}VOL{quietest or 60:02d}")


def all_off(amp):
    if ask("Turn off all 8 zones? (y/n)", "n").lower() == "y":
        for zone in range(1, 9):
            run(amp, f"*ZN{zone:02d}PWR00")


def console(amp):
    print("\nType commands such as *ZN01STA00. Blank line returns to the menu.")
    print("Unknown commands could change settings, so start at low volume.")
    while command := ask("command"):
        run(amp, command)


TOOLS = [
    ("Guided test of one zone", guided_test),
    ("Show the status of all zones", all_status),
    ("Find volume limits by ear", volume_finder),
    ("Turn all zones off", all_off),
    ("Send your own commands", console),
]


def main():
    args = sys.argv[1:]
    host = args[0] if args else ask("IP address of your serial bridge")
    port = int(args[1]) if len(args) > 1 else ask_number("Port", 1, 65535, 20108)
    amp = Amp(host, port)
    while True:
        print("\n" + "\n".join(f"{i}. {name}" for i, (name, _) in enumerate(TOOLS, 1)))
        choice = ask("Choose a tool, or q to quit").lower()
        if choice == "q":
            return
        if choice.isdigit() and 1 <= int(choice) <= len(TOOLS):
            try:
                TOOLS[int(choice) - 1][1](amp)
            except OSError as err:
                print(f"Could not reach the bridge: {err}")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print()
