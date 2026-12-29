"""Normalized data-flow envelope and pure domain types."""

from __future__ import annotations

import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

type DataCategory = Literal[
    "raw_telemetry",
    "hydrated_model",
    "rule_outcome",
    "observability_metric",
]

type RawPayload = dict[str, Any]


_VALID_CATEGORIES: frozenset[str] = frozenset(
    {"raw_telemetry", "hydrated_model", "rule_outcome", "observability_metric"}
)


@dataclass(frozen=True)
class HarnessEnvelope[T]:
    """Format-agnostic immutable carrier crossing IngressPort into DataSinkPort."""

    category: DataCategory
    topic: str
    timestamp_ns: int
    source: str
    payload: T

    def __post_init__(self) -> None:
        if self.category not in _VALID_CATEGORIES:
            raise ValueError(f"HarnessEnvelope.category invalid: {self.category!r}")
        if not self.topic:
            raise ValueError("HarnessEnvelope.topic must be non-empty.")
        if not self.source:
            raise ValueError("HarnessEnvelope.source must be non-empty.")
        if isinstance(self.timestamp_ns, bool) or self.timestamp_ns < 0:
            raise ValueError("HarnessEnvelope.timestamp_ns must be a non-negative int.")

    @classmethod
    def now(
        cls,
        category: DataCategory,
        topic: str,
        source: str,
        payload: T,
    ) -> HarnessEnvelope[T]:
        """Construct a HarnessEnvelope stamped with time.time_ns()."""
        return cls(
            category=category,
            topic=topic,
            timestamp_ns=time.time_ns(),
            source=source,
            payload=payload,
        )


@dataclass(frozen=True)
class AnalyzerOutput:
    """Real-time quantitative metrics and descriptive findings emitted by an analyzer."""

    metrics: Sequence[Any] = field(default_factory=tuple)
    findings: Sequence[dict[str, Any]] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if isinstance(self.metrics, str | bytes):
            raise TypeError("AnalyzerOutput.metrics must be a sequence of MetricRecordDTOs.")
        for item in self.findings:
            if not isinstance(item, dict):
                raise TypeError("AnalyzerOutput.findings items must be dicts.")
