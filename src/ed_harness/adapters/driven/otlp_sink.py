"""Driven sink adapter for OpenTelemetry (OTLP) observability metrics."""

from __future__ import annotations

import importlib
from typing import Any, Protocol

from ed_harness.core.domain.envelope import HarnessEnvelope
from ed_harness.core.ports.base import MetricRecordDTO


class _OtlpEmitterProtocol(Protocol):
    def emit_metric(self, envelope: HarnessEnvelope[MetricRecordDTO]) -> None: ...
    def record_capture(
        self,
        category: str,
        topic: str,
        latency_ms: float,
        error_type: str | None = None,
    ) -> None: ...
    def flush(self) -> None: ...
    def close(self) -> None: ...


class _DefaultOtlpEmitter:
    """Lazy-loading OTLP metric emitter backed by optional [otel] extra."""

    def __init__(self, endpoint: str) -> None:
        try:
            metrics_mod = importlib.import_module("opentelemetry.metrics")
            exporter_mod = importlib.import_module(
                "opentelemetry.exporter.otlp.proto.grpc.metric_exporter"
            )
            sdk_metrics_mod = importlib.import_module("opentelemetry.sdk.metrics")
            sdk_export_mod = importlib.import_module("opentelemetry.sdk.metrics.export")
        except ImportError as exc:
            raise ImportError(
                "OtlpSinkAdapter requires the optional [otel] extra "
                "(opentelemetry-api, opentelemetry-sdk, opentelemetry-exporter-otlp)."
            ) from exc

        exporter = exporter_mod.OTLPMetricExporter(endpoint=endpoint)
        reader = sdk_export_mod.PeriodicExportingMetricReader(exporter)
        self._provider = sdk_metrics_mod.MeterProvider(metric_readers=[reader])
        metrics_mod.set_meter_provider(self._provider)
        self._meter = metrics_mod.get_meter("ed_harness")
        self._gauges: dict[str, Any] = {}
        self._envelopes_counter = self._meter.create_counter("ed_harness_capture_envelopes")
        self._errors_counter = self._meter.create_counter("ed_harness_capture_errors")
        self._latency_hist = self._meter.create_histogram(
            "ed_harness_capture_latency_ms",
            unit="ms",
        )

    def emit_metric(self, envelope: HarnessEnvelope[MetricRecordDTO]) -> None:
        record = envelope.payload
        gauge = self._gauges.get(record.name)
        if gauge is None:
            gauge = self._meter.create_gauge(record.name)
            self._gauges[record.name] = gauge
        val = float(record.value) if isinstance(record.value, bool) else record.value
        gauge.set(
            val,
            attributes={
                "source": envelope.source,
                "topic": envelope.topic,
                "kind": record.kind,
            },
        )

    def record_capture(
        self,
        category: str,
        topic: str,
        latency_ms: float,
        error_type: str | None = None,
    ) -> None:
        attrs = {"category": category, "topic": topic}
        self._envelopes_counter.add(1, attributes=attrs)
        self._latency_hist.record(latency_ms, attributes=attrs)
        if error_type is not None:
            self._errors_counter.add(1, attributes={"error_type": error_type})

    def flush(self) -> None:
        self._provider.force_flush()

    def close(self) -> None:
        self._provider.shutdown()


class OtlpSinkAdapter:
    """Streams scalar MetricRecordDTO observability metrics via OTLP (MetricRecord only)."""

    def __init__(
        self,
        endpoint: str = "http://localhost:4317",
        *,
        emitter: _OtlpEmitterProtocol | None = None,
    ) -> None:
        self._endpoint = endpoint
        self._emitter = emitter

    def _ensure_emitter(self) -> _OtlpEmitterProtocol:
        if self._emitter is None:
            self._emitter = _DefaultOtlpEmitter(self._endpoint)
        return self._emitter

    def write(self, envelope: HarnessEnvelope[MetricRecordDTO]) -> None:
        """Emit an observability_metric envelope to OTLP (INV-PORT-OTLP-SCOPE-01)."""
        if envelope.category != "observability_metric" or not isinstance(
            envelope.payload, MetricRecordDTO
        ):
            raise TypeError(
                "INV-PORT-OTLP-SCOPE-01: OtlpSinkAdapter accepts observability_metric only."
            )
        self._ensure_emitter().emit_metric(envelope)

    def record_capture(
        self,
        category: str,
        topic: str,
        latency_ms: float,
        error_type: str | None = None,
    ) -> None:
        """Record capture throughput, latency, and error metrics to OTLP."""
        self._ensure_emitter().record_capture(category, topic, latency_ms, error_type=error_type)

    def flush(self) -> None:
        """Flush buffered OTLP metrics."""
        if self._emitter is not None:
            self._emitter.flush()

    def close(self) -> None:
        """Flush and shut down the OTLP emitter idempotently."""
        if self._emitter is not None:
            self._emitter.close()
            self._emitter = None
