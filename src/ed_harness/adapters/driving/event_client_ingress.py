"""Driving ingress adapter for hydrated ed-event-client bus emissions."""

from __future__ import annotations

import time
from collections.abc import AsyncIterable, AsyncIterator, Callable

from ed_harness.core.domain.envelope import HarnessEnvelope
from ed_harness.core.ports.base import HydratedModelDTO


class EdEventClientIngressAdapter:
    """Normalizes hydrated ed-event-client models into HydratedModelEnvelope records."""

    def __init__(
        self,
        stream_factory: Callable[[], AsyncIterable[HydratedModelDTO]],
        *,
        source: str = "ed-event-client",
        default_topic: str = "hydrated",
    ) -> None:
        self._stream_factory = stream_factory
        self._source = source
        self._default_topic = default_topic
        self._active_stream: AsyncIterable[HydratedModelDTO] | None = None
        self._closed = False

    async def stream(self) -> AsyncIterator[HarnessEnvelope[HydratedModelDTO]]:
        """Yield HydratedModelEnvelope records from the upstream event bus."""
        self._active_stream = self._stream_factory()
        async for model in self._active_stream:
            if self._closed:
                break
            topic = str(
                getattr(model, "event", None) or type(model).__name__ or self._default_topic
            )
            ts_ns = int(getattr(model, "timestamp_ns", None) or time.time_ns())
            yield HarnessEnvelope(
                category="hydrated_model",
                topic=topic,
                timestamp_ns=ts_ns,
                source=self._source,
                payload=model,
            )

    async def close(self) -> None:
        """Close the active event stream if supported."""
        self._closed = True
        aclose = getattr(self._active_stream, "aclose", None)
        if callable(aclose):
            await aclose()
        self._active_stream = None
