"""The Web Inspector of an iOS, iPadOS or visionOS simulator booted on this Mac.

A simulator's webinspectord listens on a Unix socket on the host (the simulator's ``RWI_LISTEN_SOCKET``) and speaks
the same length-prefixed plists as a device's ``com.apple.webinspector`` service, without lockdown or TLS. So
`WebinspectorService` runs over that socket unchanged once its handshake skips the device's lockdown connection and
disabled notification.
"""

import asyncio
import os
import shutil
import subprocess
from typing import Any, cast

from pymobiledevice3.service_connection import ServiceConnection
from pymobiledevice3.services.webinspector import WebinspectorService


class _SimulatorProvider:
    """Stands in for a lockdown provider. WebinspectorService asks it only for the date, to tell a refused session
    from a device that went away: the simulator is there while its socket is."""

    def __init__(self, socket_path: str) -> None:
        self.socket_path = socket_path

    async def get_date(self) -> int:
        if not os.path.exists(self.socket_path):
            raise ConnectionError(f"{self.socket_path} is gone: the simulator shut down")
        return 0


class SimulatorWebinspectorService(WebinspectorService):
    def __init__(self, socket_path: str) -> None:
        super().__init__(lockdown=cast(Any, _SimulatorProvider(socket_path)))
        self.socket_path = socket_path

    async def _connect_or_raise_disabled(self) -> None:
        reader, writer = await asyncio.open_unix_connection(self.socket_path)
        self._service = ServiceConnection(reader, writer)
        await self._report_identifier()
        await self._handle_recv(await self._recv_message())


def find_simulator_socket(udid: str = "booted") -> str:
    """The Web Inspector socket of the simulator `udid` (or the one booted), from ``xcrun simctl``."""
    if shutil.which("xcrun") is None:
        raise RuntimeError("xcrun isn't on PATH: simulators are reached from the Mac that runs them")
    result = subprocess.run(
        ["xcrun", "simctl", "getenv", udid, "RWI_LISTEN_SOCKET"], capture_output=True, text=True, check=False
    )
    path = result.stdout.strip()
    if result.returncode or not path:
        raise RuntimeError(
            f"no Web Inspector socket for simulator {udid!r}: {result.stderr.strip() or 'is it booted?'}"
        )
    return path
