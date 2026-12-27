"""Driven port contract for persistence and observability sink adapters."""

from __future__ import annotations

from typing import Protocol, TypeVar

from ed_harness.core.domain.envelope import HarnessEnvelope
from ed_harness.core.ports.base import DrivenPort

T = TypeVar("T", contravariant=True)


class DataSinkPort(DrivenPort, Protocol[T]):
    """Single write contract for all storage and streaming sink targets."""

    def write(self, envelope: HarnessEnvelope[T]) -> None:
        """Write a single normalized envelope to the sink."""
        ...

    def flush(self) -> None:
        """Flush buffered writes to the underlying target."""
        ...

    def close(self) -> None:
        """Flush and release underlying sink resources."""
        ...
