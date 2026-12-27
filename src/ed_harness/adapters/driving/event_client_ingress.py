"""Driving ingress adapter stub for hydrated ed-event-client bus."""

from __future__ import annotations

from collections.abc import AsyncIterator

from ed_harness.core.domain.envelope import HarnessEnvelope
from ed_harness.core.ports.base import HydratedModelDTO


class EdEventClientIngressAdapter:
    """Scaffold stub for live ed-event-client hydrated model ingress."""

    def stream(self) -> AsyncIterator[HarnessEnvelope[HydratedModelDTO]]:
        raise NotImplementedError("EdEventClientIngressAdapter is scaffold-only.")

    async def close(self) -> None:
        return None
