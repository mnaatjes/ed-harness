"""Unit tests for continuous SSE streaming in ed-harness capture."""

from __future__ import annotations

import asyncio
import io
from pathlib import Path
from typing import Any

import pytest

from ed_harness.adapters.driving.ed_telemetry_ingress import (
    EdTelemetryHttpIngressAdapter,
    stream_telemetry_sse,
)
from ed_harness.bootstrap import cli


class _FakeSSEResponse:
    def __init__(self, lines: list[bytes]) -> None:
        self._buf = io.BytesIO(b"".join(lines))
        self.closed = False

    def readline(self) -> bytes:
        return self._buf.readline()

    def close(self) -> None:
        self.closed = True


def test_stream_telemetry_sse_parses_data_and_skips_comments(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_resp = _FakeSSEResponse(
        [
            b": heartbeat\n",
            b"\n",
            b'data: {"event": "connected"}\n',
            b"data: not-json\n",
            b'data: {"event": "FSDJump", "StarSystem": "Sol"}\n',
        ]
    )
    monkeypatch.setattr("urllib.request.urlopen", lambda _req: fake_resp)

    async def _collect() -> list[dict[str, Any]]:
        adapter = EdTelemetryHttpIngressAdapter(
            lambda: stream_telemetry_sse("http://localhost:8080", api_key="secret")
        )
        items = []
        async for env in adapter.stream():
            items.append(dict(env.payload))
        return items

    results = asyncio.run(_collect())
    assert results == [
        {"event": "connected"},
        {"event": "FSDJump", "StarSystem": "Sol"},
    ]
    assert fake_resp.closed is True


def test_cli_capture_uses_stream_telemetry_sse(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    called: dict[str, Any] = {}

    async def _fake_sse(base_url: str, *, api_key: str | None = None) -> Any:
        called["base_url"] = base_url
        called["api_key"] = api_key
        yield {"event": "FSDJump", "StarSystem": "Sol"}

    monkeypatch.setattr(cli, "stream_telemetry_sse", _fake_sse)
    out_file = tmp_path / "capture.jsonl"
    rc = cli.main(["capture", "--url", "http://michael-desktop:8080/", "--out", str(out_file)])
    assert rc == 0
    assert called == {"base_url": "http://michael-desktop:8080", "api_key": None}
    assert "processed=1" in capsys.readouterr().out
