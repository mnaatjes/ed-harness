"""Driven sink adapter stub for OpenTelemetry (OTLP) observability metrics."""

from __future__ import annotations

from ed_harness.core.domain.envelope import HarnessEnvelope
from ed_harness.core.ports.base import MetricRecordDTO


class OtlpSinkAdapter:
    """Scaffold stub for OTLP observability streaming (MetricRecord only)."""

    def __init__(self, endpoint: str) -> None:
        self._endpoint = endpoint

    def write(self, envelope: HarnessEnvelope[MetricRecordDTO]) -> None:
        if envelope.category != "observability_metric" or not isinstance(
            envelope.payload, MetricRecordDTO
        ):
            raise TypeError(
                "INV-PORT-OTLP-SCOPE-01: OtlpSinkAdapter accepts observability_metric only."
            )
        raise NotImplementedError("OtlpSinkAdapter is scaffold-only.")

    def flush(self) -> None:
        return None

    def close(self) -> None:
        return None
