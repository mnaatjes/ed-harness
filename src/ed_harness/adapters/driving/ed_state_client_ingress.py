"""Driving ingress adapter for ed-state-client GameState snapshots."""

from __future__ import annotations

import time
from collections.abc import AsyncIterable, AsyncIterator, Callable

from ed_harness.core.domain.envelope import HarnessEnvelope
from ed_harness.core.ports.base import HydratedModelDTO


class EdStateClientIngressAdapter:
    """Normalizes GameState snapshots into HydratedModelEnvelope records."""

    def __init__(
        self,
        stream_factory: Callable[[], AsyncIterable[HydratedModelDTO]],
        *,
        source: str = "ed-state-client",
        topic: str = "game_state",
    ) -> None:
        self._stream_factory = stream_factory
        self._source = source
        self._topic = topic
        self._active_stream: AsyncIterable[HydratedModelDTO] | None = None
        self._closed = False

    async def stream(self) -> AsyncIterator[HarnessEnvelope[HydratedModelDTO]]:
        """Yield HydratedModelEnvelope records for each GameState snapshot."""
        self._active_stream = self._stream_factory()
        async for state in self._active_stream:
            if self._closed:
                break
            ts_ns = int(getattr(state, "timestamp_ns", None) or time.time_ns())
            yield HarnessEnvelope(
                category="hydrated_model",
                topic=self._topic,
                timestamp_ns=ts_ns,
                source=self._source,
                payload=state,
            )

    async def close(self) -> None:
        """Close the active snapshot stream if supported."""
        self._closed = True
        aclose = getattr(self._active_stream, "aclose", None)
        if callable(aclose):
            await aclose()
        self._active_stream = None
