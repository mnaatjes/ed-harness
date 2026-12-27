"""Driving ingress adapter for raw ed-telemetry REST/SSE event streams."""

from __future__ import annotations

import time
from collections.abc import AsyncIterable, AsyncIterator, Callable, Mapping
from typing import Any

from ed_harness.core.domain.envelope import HarnessEnvelope, RawPayload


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
