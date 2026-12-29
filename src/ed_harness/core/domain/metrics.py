"""Native scalar observability MetricRecord value object for ed-harness."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class MetricRecord:
    """Immutable scalar-only metric record emitted by analyzers and sinks."""

    timestamp_ns: int
    source: str
    kind: str
    name: str
    value: int | float | bool
    detail: dict[str, Any] | str | None = None

    def __post_init__(self) -> None:
        if isinstance(self.timestamp_ns, bool) or not isinstance(self.timestamp_ns, int):
            raise TypeError(f"timestamp_ns must be int, got {type(self.timestamp_ns).__name__}")
        if self.timestamp_ns < 0:
            raise ValueError(f"timestamp_ns must be non-negative, got {self.timestamp_ns}")
        for field_name, val in (
            ("source", self.source),
            ("kind", self.kind),
            ("name", self.name),
        ):
            if not isinstance(val, str) or not val.strip():
                raise ValueError(f"{field_name} must be a non-empty string")
        if not isinstance(self.value, int | float):
            raise TypeError(
                f"MetricRecord.value must be scalar (int | float | bool), "
                f"got {type(self.value).__name__}"
            )
