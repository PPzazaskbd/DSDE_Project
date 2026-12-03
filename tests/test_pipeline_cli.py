import asyncio
import logging
import runpy
import sys
from pathlib import Path
from unittest.mock import Mock

import prefect
import pytest


@pytest.mark.skipif(sys.platform != "win32", reason="Windows Proactor socket cleanup")
def test_cli_filters_only_expected_socket_cleanup_error(monkeypatch, capfd):
    from asyncio.proactor_events import _ProactorBasePipeTransport

    def run_pipeline(force):
        assert force

        async def close_connections():
            loop = asyncio.get_running_loop()
            transport = _ProactorBasePipeTransport(loop, Mock(), Mock(), None, None)
            transport._sock.shutdown.side_effect = ConnectionResetError(
                10054, "peer reset during shutdown", None, 10054
            )
            loop.call_soon(transport._call_connection_lost, None)

            def unrelated_callback():
                raise ConnectionResetError(10054, "peer reset during a request", None, 10054)

            loop.call_soon(unrelated_callback)
            await asyncio.sleep(0)

        asyncio.run(close_connections())

    logger = logging.getLogger("asyncio")
    monkeypatch.setattr(logger, "filters", logger.filters.copy())
    monkeypatch.setattr(prefect, "flow", lambda **kwargs: lambda fn: run_pipeline)
    monkeypatch.setattr(sys, "path", sys.path.copy())
    monkeypatch.setattr(sys, "argv", ["pipeline.py", "--force"])

    script = Path(__file__).resolve().parents[1] / "flows" / "pipeline.py"
    runpy.run_path(str(script), run_name="__main__")

    stderr = capfd.readouterr().err
    assert "peer reset during a request" in stderr
    assert "_ProactorBasePipeTransport._call_connection_lost" not in stderr
