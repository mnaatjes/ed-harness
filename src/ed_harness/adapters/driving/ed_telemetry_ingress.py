"""Driving ingress adapter stub for raw ed-telemetry REST/SSE endpoints."""

from __future__ import annotations

from collections.abc import AsyncIterator

from ed_harness.core.domain.envelope import HarnessEnvelope, RawPayload


class EdTelemetryHttpIngressAdapter:
    """Scaffold stub for live ed-telemetry HTTP/SSE ingress."""

    def stream(self) -> AsyncIterator[HarnessEnvelope[RawPayload]]:
        raise NotImplementedError("EdTelemetryHttpIngressAdapter is scaffold-only.")

    async def close(self) -> None:
        return None
