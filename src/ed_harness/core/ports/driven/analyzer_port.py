"""Driven port contract for domain-blind streaming envelope analyzers (ADR 0012)."""

from __future__ import annotations

from typing import Any, Protocol

from ed_harness.core.domain.envelope import AnalyzerOutput, DataCategory, HarnessEnvelope
from ed_harness.core.ports.base import DrivenPort


class EnvelopeAnalyzerPort(DrivenPort, Protocol):
    """Domain-blind streaming analyzer port over HarnessEnvelope streams."""

    @property
    def name(self) -> str:
        """Unique identifier for registry lookup and report naming."""
        ...

    @property
    def categories(self) -> frozenset[DataCategory]:
        """Envelope categories this analyzer inspects."""
        ...

    def process(self, envelope: HarnessEnvelope[Any]) -> AnalyzerOutput:
        """Consume one envelope and return 0+ MetricRecordDTOs and 0+ descriptive findings."""
        ...

    def flush(self) -> AnalyzerOutput:
        """Emit any pending window-expiry metrics and descriptive findings."""
        ...

    def summary(self) -> dict[str, Any]:
        """Return structured tabular/descriptive summary data."""
        ...
