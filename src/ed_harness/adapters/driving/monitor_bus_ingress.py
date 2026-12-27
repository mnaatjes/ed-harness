"""Driving ingress adapter for ed-monitor / ed-probes MetricRecord streams."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from typing import Protocol

from ed_harness.core.domain.envelope import HarnessEnvelope
from ed_harness.core.ports.base import MetricRecordDTO


class _MonitorBusLike(Protocol):
    def subscribe(self, callback: Callable[[MetricRecordDTO], None]) -> None: ...
    def unsubscribe(self, callback: Callable[[MetricRecordDTO], None]) -> None: ...


class MonitorBusIngressAdapter:
    """Bridges push-based ed-monitor MetricRecords into an async IngressPort stream."""

    def __init__(
        self,
        bus: _MonitorBusLike | None = None,
        *,
        maxsize: int = 1024,
    ) -> None:
        self._bus = bus
        self._queue: asyncio.Queue[HarnessEnvelope[MetricRecordDTO] | None] = asyncio.Queue(
            maxsize=maxsize
        )
        self._closed = False
        self._subscribed = False

    def on_metric(self, record: MetricRecordDTO) -> None:
        """Push callback for MonitorBus subscribers (drop-oldest when full)."""
        if self._closed:
            return
        envelope = HarnessEnvelope(
            category="observability_metric",
            topic=record.kind,
            timestamp_ns=record.timestamp_ns,
            source=record.source,
            payload=record,
        )
        if self._queue.full():
            try:
                self._queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
        self._queue.put_nowait(envelope)

    async def stream(self) -> AsyncIterator[HarnessEnvelope[MetricRecordDTO]]:
        """Yield ObservabilityEnvelope records until close() is called."""
        if self._bus is not None and not self._subscribed:
            self._bus.subscribe(self.on_metric)
            self._subscribed = True
        while True:
            item = await self._queue.get()
            if item is None:
                break
            yield item

    async def close(self) -> None:
        """Unsubscribe from bus and terminate the async stream."""
        if self._closed:
            return
        self._closed = True
        if self._bus is not None and self._subscribed:
            self._bus.unsubscribe(self.on_metric)
            self._subscribed = False
        if self._queue.full():
            try:
                self._queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
        await self._queue.put(None)
