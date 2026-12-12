"""`webinspector simulator-cdp`: upstream's `cdp`, run as it is, over a booted simulator instead of a device.

Kept out of webinspector.py, which only imports this file at its end, so upstream's changes there merge cleanly.
"""

from pathlib import Path
from typing import Annotated, Any, Optional, cast

import typer

from pymobiledevice3.cli import webinspector
from pymobiledevice3.cli.cli_common import async_command
from pymobiledevice3.services.simulator_webinspector import SimulatorWebinspectorService, find_simulator_socket


@webinspector.cli.command("simulator-cdp")
@async_command
async def simulator_cdp(
    udid: Annotated[str, typer.Argument(help="The simulator's UDID; by default, the one booted.")] = "booted",
    host: str = "127.0.0.1",
    port: int = 9222,
    chrome: Optional[str] = None,
    pause_new_targets: Annotated[
        bool, typer.Option("--pause-new-targets", help="As cdp's: stop every new JSContext on its first statement.")
    ] = False,
    no_console_rewrite: Annotated[
        bool, typer.Option("--no-console-rewrite", help="As cdp's: evaluate console input exactly as typed.")
    ] = False,
    trace: Annotated[
        Optional[Path], typer.Option("--trace", help="Record every protocol message to this JSON-lines file.")
    ] = None,
    socket: Annotated[
        Optional[str],
        typer.Option("--socket", help="The Web Inspector socket itself, instead of asking `xcrun simctl` for it."),
    ] = None,
) -> None:
    """
    Start `cdp`'s server for a simulator booted on this Mac (iOS, iPadOS or visionOS).

    \b
    The simulator's webinspectord listens on a Unix socket here (`xcrun simctl getenv <udid>
    RWI_LISTEN_SOCKET`), with no device, lockdown or pairing in between. Its pages are then
    listed and inspected just as a device's are: http://127.0.0.1:9222/
    """
    inspector = SimulatorWebinspectorService(socket or find_simulator_socket(udid))
    upstream = cast(Any, webinspector)
    device_service = upstream.WebinspectorService
    # cdp builds its service from the device it's given: here it gets the simulator's.
    upstream.WebinspectorService = lambda lockdown: inspector
    try:
        # `cdp` is the sync wrapper Typer registers; `__wrapped__` is the coroutine underneath.
        await upstream.cdp.__wrapped__(
            inspector.lockdown,
            host=host,
            port=port,
            chrome=chrome,
            pause_new_targets=pause_new_targets,
            no_console_rewrite=no_console_rewrite,
            trace=trace,
        )
    finally:
        upstream.WebinspectorService = device_service
