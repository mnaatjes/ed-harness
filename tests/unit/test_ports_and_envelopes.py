"""Offline unit tests for HarnessEnvelope, ports, and type-gate invariants."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from ed_harness.adapters.driven.otlp_sink import OtlpSinkAdapter
from ed_harness.adapters.driven.sqlite_sink import SqliteSinkAdapter
from ed_harness.core.domain.envelope import HarnessEnvelope
from ed_harness.core.use_cases.capture_stream import ExecuteStreamCaptureUseCase


@dataclass(frozen=True)
class _FakeMetric:
    timestamp_ns: int
    source: str
    kind: str
    name: str
    value: float


class _FakeIngress:
    def __init__(self, items: list[HarnessEnvelope[Any]]) -> None:
        self._items = items
        self.closed = False

    async def stream(self) -> AsyncIterator[HarnessEnvelope[Any]]:
        for item in self._items:
            yield item

    async def close(self) -> None:
        self.closed = True


class _FakeSink:
    def __init__(self) -> None:
        self.written: list[HarnessEnvelope[Any]] = []
        self.flushed = False
        self.closed = False

    def write(self, envelope: HarnessEnvelope[Any]) -> None:
        self.written.append(envelope)

    def flush(self) -> None:
        self.flushed = True

    def close(self) -> None:
        self.closed = True


def test_stream_capture_use_case_routes_envelopes_offline() -> None:
    """StreamCaptureUseCase routes envelopes from IngressPort to DataSinkPort."""
    env = HarnessEnvelope(
        category="raw_telemetry",
        topic="journal",
        timestamp_ns=1_000,
        source="fake",
        payload={"event": "FSDJump"},
    )
    ingress = _FakeIngress([env])
    sink = _FakeSink()
    use_case = ExecuteStreamCaptureUseCase(ingress=ingress, sink=sink)

    count = asyncio.run(use_case.run())
    assert count == 1
    assert sink.written == [env]
    assert sink.flushed is True
    assert sink.closed is True
    assert ingress.closed is True


def test_otlp_sink_rejects_domain_envelope_at_runtime() -> None:
    """INV-PORT-OTLP-SCOPE-01: OtlpSinkAdapter rejects non-MetricRecord envelopes."""
    sink = OtlpSinkAdapter(endpoint="http://localhost:4317")
    domain_env: Any = HarnessEnvelope(
        category="raw_telemetry",
        topic="journal",
        timestamp_ns=1_000,
        source="test",
        payload={"event": "Scan"},
    )
    with pytest.raises(TypeError, match="INV-PORT-OTLP-SCOPE-01"):
        sink.write(domain_env)


def test_sqlite_sink_rejects_observability_metric_at_runtime() -> None:
    """INV-SNK-SQLITE-01: SqliteSinkAdapter rejects observability_metric envelopes."""
    sink = SqliteSinkAdapter(db_path=Path(".local/test.db"))
    metric_env: Any = HarnessEnvelope(
        category="observability_metric",
        topic="latency",
        timestamp_ns=1_000,
        source="test",
        payload=_FakeMetric(
            timestamp_ns=1_000,
            source="test",
            kind="timing",
            name="apply_event_ms",
            value=1.25,
        ),
    )
    with pytest.raises(TypeError, match="INV-SNK-SQLITE-01"):
        sink.write(metric_env)
