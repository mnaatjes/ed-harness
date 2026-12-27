"""Driving ingress adapter for ed-rules DecisionObserver outcomes."""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator

from ed_harness.core.domain.envelope import HarnessEnvelope
from ed_harness.core.ports.base import DecisionDTO


class EdRulesIngressAdapter:
    """Bridges push-based ed-rules Decision outcomes into an async IngressPort stream."""

    def __init__(
        self,
        *,
        source: str = "ed-rules",
        default_topic: str = "decision",
        maxsize: int = 1024,
    ) -> None:
        self._source = source
        self._default_topic = default_topic
        self._queue: asyncio.Queue[HarnessEnvelope[DecisionDTO] | None] = asyncio.Queue(
            maxsize=maxsize
        )
        self._closed = False

    def on_decision(self, decision: DecisionDTO) -> None:
        """Observer callback receiving DecisionDTO outcomes (drop-oldest when full)."""
        if self._closed:
            return
        topic = str(getattr(decision, "rule_id", None) or self._default_topic)
        ts_ns = int(getattr(decision, "timestamp_ns", None) or time.time_ns())
        envelope = HarnessEnvelope(
            category="rule_outcome",
            topic=topic,
            timestamp_ns=ts_ns,
            source=self._source,
            payload=decision,
        )
        if self._queue.full():
            try:
                self._queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
        self._queue.put_nowait(envelope)

    async def stream(self) -> AsyncIterator[HarnessEnvelope[DecisionDTO]]:
        """Yield RuleOutcomeEnvelope records until close() is called."""
        while True:
            item = await self._queue.get()
            if item is None:
                break
            yield item

    async def close(self) -> None:
        """Terminate the async stream."""
        if self._closed:
            return
        self._closed = True
        if self._queue.full():
            try:
                self._queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
        await self._queue.put(None)
