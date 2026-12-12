"""`webinspector simulator-cdp` runs upstream's `cdp` over a simulator: a change to `cdp` it can't follow fails here."""

import subprocess
import sys
from typing import Any, cast

import pytest

from pymobiledevice3.cli import simulator_webinspector as simulator_cli
from pymobiledevice3.cli import webinspector as webinspector_cli
from pymobiledevice3.services.simulator_webinspector import SimulatorWebinspectorService


async def test_cdp_serves_the_simulators_inspector(monkeypatch: pytest.MonkeyPatch) -> None:
    connected: list[SimulatorWebinspectorService] = []
    served: list[Any] = []

    async def connect(self: SimulatorWebinspectorService) -> None:
        connected.append(self)

    async def serve(self: Any) -> None:
        served.append(self.config)

    device_service = webinspector_cli.WebinspectorService
    monkeypatch.setattr(SimulatorWebinspectorService, "connect", connect)
    monkeypatch.setattr(webinspector_cli.uvicorn.Server, "serve", serve)
    monkeypatch.setattr(webinspector_cli, "find_chrome", lambda chrome: None)

    simulator_cdp = cast(Any, simulator_cli.simulator_cdp).__wrapped__
    await simulator_cdp(port=9333, no_console_rewrite=True, socket="/tmp/rwi.sock")

    assert [inspector.socket_path for inspector in connected] == ["/tmp/rwi.sock"]
    assert webinspector_cli.app.state.inspector is connected[0]
    assert webinspector_cli.app.state.console_rewrite is False
    assert [config.port for config in served] == [9333]
    assert webinspector_cli.WebinspectorService is device_service


def test_the_cli_lists_it() -> None:
    """In a process of its own, as the CLI loads it: webinspector.py first, which imports our file at its end."""
    result = subprocess.run(
        [sys.executable, "-m", "pymobiledevice3", "webinspector", "simulator-cdp", "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "simulator booted on this Mac" in result.stdout
