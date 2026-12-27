"""Normalized data-flow envelope and pure domain types."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

type DataCategory = Literal[
    "raw_telemetry",
    "hydrated_model",
    "rule_outcome",
    "observability_metric",
]

type RawPayload = dict[str, Any]


@dataclass(frozen=True)
class HarnessEnvelope[T]:
    """Format-agnostic immutable carrier crossing IngressPort into DataSinkPort."""

    category: DataCategory
    topic: str
    timestamp_ns: int
    source: str
    payload: T

    def __post_init__(self) -> None:
        if not self.topic:
            raise ValueError("HarnessEnvelope.topic must be non-empty.")
        if not self.source:
            raise ValueError("HarnessEnvelope.source must be non-empty.")
        if self.timestamp_ns < 0:
            raise ValueError("HarnessEnvelope.timestamp_ns must be non-negative.")
