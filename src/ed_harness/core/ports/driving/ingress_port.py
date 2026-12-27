"""Driving port contract for upstream stream and replay ingress adapters."""

from __future__ import annotations

from typing import AsyncIterator, Protocol, TypeVar  # noqa: UP035

from ed_harness.core.domain.envelope import HarnessEnvelope
from ed_harness.core.ports.base import DrivingPort

T = TypeVar("T", covariant=True)


class IngressPort(DrivingPort, Protocol[T]):
    """Normalizes upstream emissions into HarnessEnvelope records."""

    def stream(self) -> AsyncIterator[HarnessEnvelope[T]]:
        """Yield normalized envelopes from the upstream source."""
        ...

    async def close(self) -> None:
        """Release underlying connection or file resources."""
        ...
