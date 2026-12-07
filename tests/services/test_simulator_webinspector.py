import asyncio
import plistlib
import struct
import tempfile
from pathlib import Path

import pytest

from pymobiledevice3.services.simulator_webinspector import SimulatorWebinspectorService


async def _read_plist(reader: asyncio.StreamReader) -> dict:
    (size,) = struct.unpack(">L", await reader.readexactly(4))
    return plistlib.loads(await reader.readexactly(size))


def _frame(message: dict) -> bytes:
    data = plistlib.dumps(message)
    return struct.pack(">L", len(data)) + data


async def test_connects_over_the_simulators_socket_with_no_lockdown() -> None:
    """A simulator's webinspectord takes the identifier plist straight on its Unix socket (no lockdown, no TLS) and
    answers with its current state, as a device's does after its handshake."""
    received: list[dict] = []

    async def webinspectord(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            received.append(await _read_plist(reader))
            writer.write(
                _frame({
                    "__selector": "_rpc_reportCurrentState:",
                    "__argument": {"WIRAutomationAvailabilityKey": "WIRAutomationAvailabilityAvailable"},
                })
            )
            await writer.drain()
            await reader.read()
        finally:
            writer.close()
            await writer.wait_closed()

    # A short path: a Unix socket's path is limited to about 100 bytes, which pytest's tmp_path can pass on macOS.
    with tempfile.TemporaryDirectory(dir="/tmp") as folder:
        path = str(Path(folder) / "rwi.sock")
        server = await asyncio.start_unix_server(webinspectord, path)
        inspector = SimulatorWebinspectorService(path)
        try:
            await asyncio.wait_for(inspector.connect(), 5)
            assert received[0]["__selector"] == "_rpc_reportIdentifier:"
            assert received[0]["__argument"]["WIRConnectionIdentifierKey"] == inspector.connection_id
            assert inspector.state == "WIRAutomationAvailabilityAvailable"
            assert await inspector._device_answers()
        finally:
            await inspector.close()
            server.close()
            await server.wait_closed()
        assert not await inspector._device_answers()


def test_a_missing_xcrun_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    from pymobiledevice3.services import simulator_webinspector

    monkeypatch.setattr(simulator_webinspector.shutil, "which", lambda _: None)
    with pytest.raises(RuntimeError, match="xcrun"):
        simulator_webinspector.find_simulator_socket()
