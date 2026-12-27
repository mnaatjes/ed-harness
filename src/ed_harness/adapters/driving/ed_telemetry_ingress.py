"""Driving ingress adapter for raw ed-telemetry REST/SSE event streams."""

from __future__ import annotations

import asyncio
import json
import time
import urllib.request
from collections.abc import AsyncIterable, AsyncIterator, Callable, Mapping
from typing import Any

from ed_harness.core.domain.envelope import HarnessEnvelope, RawPayload


async def stream_telemetry_sse(
    base_url: str,
    *,
    api_key: str | None = None,
    endpoint: str = "/api/v1/stream",
) -> AsyncIterator[Mapping[str, Any]]:
    """Stream raw JSON payloads from an ed-telemetry SSE endpoint using stdlib."""
    url = f"{base_url.rstrip('/')}{endpoint}"
    headers = {"Accept": "text/event-stream"}
    if api_key:
        headers["X-API-Key"] = api_key
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, headers=headers)
    resp = await asyncio.to_thread(urllib.request.urlopen, req)
    try:
        while True:
            raw_line = await asyncio.to_thread(resp.readline)
            if not raw_line:
                break
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line or line.startswith(":") or not line.startswith("data:"):
                continue
            data_str = line[5:].strip()
            if not data_str:
                continue
            try:
                payload = json.loads(data_str)
            except json.JSONDecodeError:
                continue
            if isinstance(payload, Mapping):
                yield payload
    finally:
        await asyncio.to_thread(resp.close)


class EdTelemetryHttpIngressAdapter:
    """Normalizes raw ed-telemetry payloads into RawTelemetryEnvelope records."""

    def __init__(
        self,
        stream_factory: Callable[[], AsyncIterable[Mapping[str, Any]]],
        *,
        source: str = "ed-telemetry",
        default_topic: str = "raw",
    ) -> None:
        self._stream_factory = stream_factory
        self._source = source
        self._default_topic = default_topic
        self._active_stream: AsyncIterable[Mapping[str, Any]] | None = None
        self._closed = False

    async def stream(self) -> AsyncIterator[HarnessEnvelope[RawPayload]]:
        """Yield RawTelemetryEnvelope records from the upstream stream."""
        self._active_stream = self._stream_factory()
        async for raw in self._active_stream:
            if self._closed:
                break
            payload: RawPayload = dict(raw)
            topic = str(payload.get("topic") or payload.get("event") or self._default_topic)
            ts_ns = int(payload.get("timestamp_ns") or time.time_ns())
            yield HarnessEnvelope(
                category="raw_telemetry",
                topic=topic,
                timestamp_ns=ts_ns,
                source=self._source,
                payload=payload,
            )

    async def close(self) -> None:
        """Close the active upstream stream if supported."""
        self._closed = True
        aclose = getattr(self._active_stream, "aclose", None)
        if callable(aclose):
            await aclose()
        self._active_stream = None
