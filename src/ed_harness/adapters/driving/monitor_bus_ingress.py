"""Driving ingress adapter stub for ed-monitor / ed-probes MetricRecord stream."""

from __future__ import annotations

from collections.abc import AsyncIterator

from ed_harness.core.domain.envelope import HarnessEnvelope
from ed_harness.core.ports.base import MetricRecordDTO


class MonitorBusIngressAdapter:
    """Scaffold stub for live ed-monitor MetricRecord ingress."""

    def stream(self) -> AsyncIterator[HarnessEnvelope[MetricRecordDTO]]:
        raise NotImplementedError("MonitorBusIngressAdapter is scaffold-only.")

    async def close(self) -> None:
        return None
