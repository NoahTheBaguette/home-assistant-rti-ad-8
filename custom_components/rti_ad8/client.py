"""Sends RTI AD-8 commands through a serial-to-Ethernet bridge."""

import asyncio
import re

TIMEOUT = 3
GAP = 0.15  # pause between commands so the amp can keep up


# Example: #05,1,0,07,-40 is zone, power, mute, source, volume
STATUS = re.compile(r"#(\d\d),([01]),([01]),(\d\d),-(\d{1,2})")


class CommandRejected(Exception):
    """The amp answered #?."""


class AD8Client:
    """One short TCP connection per command, one command at a time."""

    def __init__(self, host: str, port: int) -> None:
        self.host = host
        self.port = port
        self.available = True
        self._lock = asyncio.Lock()

    async def _open(self):
        return await asyncio.wait_for(asyncio.open_connection(self.host, self.port), TIMEOUT)

    async def ping(self) -> bool:
        """Check the bridge is reachable (says nothing about the amp itself)."""
        async with self._lock:
            try:
                _, writer = await self._open()
                writer.close()
                await writer.wait_closed()
                self.available = True
            except (OSError, TimeoutError):
                self.available = False
        return self.available

    async def send(self, command: str) -> tuple | None:
        """Send a command and return (power, muted, source, volume) if the amp replies."""
        zone = command[3:5]
        async with self._lock:
            try:
                reader, writer = await self._open()
                try:
                    writer.write(f"{command}\r".encode("ascii"))
                    await asyncio.wait_for(writer.drain(), TIMEOUT)
                    reply = await self._read(reader, zone)
                    await asyncio.sleep(GAP)
                finally:
                    writer.close()
                await writer.wait_closed()
            except (OSError, TimeoutError):
                self.available = False
                raise
            self.available = True
        return reply

    async def _read(self, reader, zone):
        try:
            async with asyncio.timeout(1):
                while True:
                    line = (await reader.readuntil(b"\r")).decode("ascii", "ignore").strip()
                    if line == "#?":
                        raise CommandRejected(line)
                    match = STATUS.search(line)
                    if match and match[1] == zone:
                        return match[2] == "1", match[3] == "1", str(int(match[4])), int(match[5])
        except (TimeoutError, asyncio.IncompleteReadError):
            return None
