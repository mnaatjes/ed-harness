"""Unit tests for EnvelopeAnalyzerPort, AnalyzerSinkAdapter, and facade helpers (ADR 0012)."""

from __future__ import annotations

import asyncio
import gzip
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ed_harness import (
    AnalyzerOutput,
    AnalyzerSinkAdapter,
    DataCategory,
    HarnessEnvelope,
    create_composite_sink,
    create_multi_capture_pipeline,
    iter_envelopes,
    open_replay,
)
from ed_harness.adapters.driven.jsonl_sink import JsonlSinkAdapter
from ed_harness.adapters.driven.otlp_sink import OtlpSinkAdapter


@dataclass(frozen=True)
class _FakeMetric:
    timestamp_ns: int
    source: str
    kind: str
    name: str
    value: float


class _FakeOtlpEmitter:
    def __init__(self) -> None:
        self.emitted: list[HarnessEnvelope[Any]] = []
        self.captures: list[tuple[str, str, float, str | None]] = []

    def emit_metric(self, envelope: HarnessEnvelope[Any]) -> None:
        self.emitted.append(envelope)

    def record_capture(
        self,
        category: str,
        topic: str,
        latency_ms: float,
        error_type: str | None = None,
    ) -> None:
        self.captures.append((category, topic, latency_ms, error_type))

    def flush(self) -> None:
        pass

    def shutdown(self) -> None:
        pass

    def close(self) -> None:
        pass


class _RecordingAnalyzer:
    def __init__(
        self,
        *,
        name: str = "skew",
        categories: frozenset[DataCategory] = frozenset({"raw_telemetry"}),
    ) -> None:
        self._name = name
        self._categories = categories
        self.seen: list[HarnessEnvelope[Any]] = []
        self.flushed = 0

    @property
    def name(self) -> str:
        return self._name

    @property
    def categories(self) -> frozenset[DataCategory]:
        return self._categories

    def process(self, envelope: HarnessEnvelope[Any]) -> AnalyzerOutput:
        self.seen.append(envelope)
        metric = _FakeMetric(
            timestamp_ns=envelope.timestamp_ns,
            source=f"analyzer.{self._name}",
            kind="timing",
            name="property_confluence_delta_ms",
            value=12.5,
        )
        return AnalyzerOutput(
            metrics=[metric],
            findings=[{"topic": envelope.topic, "delta_ms": 12.5}],
        )

    def flush(self) -> AnalyzerOutput:
        self.flushed += 1
        return AnalyzerOutput()

    def summary(self) -> dict[str, Any]:
        return {"processed": len(self.seen), "flushes": self.flushed}


def test_harness_envelope_now_and_analyzer_output_defaults() -> None:
    """HarnessEnvelope.now stamps non-negative timestamp_ns; AnalyzerOutput defaults empty."""
    env = HarnessEnvelope.now("raw_telemetry", "Scan", "ed-telemetry", {"BodyName": "Sol"})
    assert env.timestamp_ns > 0
    out = AnalyzerOutput()
    assert out.metrics == ()
    assert out.findings == ()


def test_analyzer_sink_routes_metrics_findings_and_periodic_snapshots(tmp_path: Path) -> None:
    """AnalyzerSinkAdapter filters categories, streams findings, and writes flush() snapshots."""
    emitter = _FakeOtlpEmitter()
    otlp = OtlpSinkAdapter(emitter=emitter)
    analyzer = _RecordingAnalyzer(categories=frozenset({"raw_telemetry", "observability_metric"}))
    report_dir = tmp_path / "reports"

    sink = AnalyzerSinkAdapter(
        [analyzer],
        observability_sink=otlp,
        report_dir=report_dir,
        regime="replay",
        session_id="20261229_040000",
        flush_interval_events=1,
    )

    # Ignored category
    sink.write(HarnessEnvelope.now("rule_outcome", "RuleHit", "ed-rules", {"rule": "r1"}))
    assert len(analyzer.seen) == 0

    # Matching raw_telemetry -> emits metric + finding + triggers flush() snapshot
    sink.write(
        HarnessEnvelope.now("raw_telemetry", "FSDJump", "ed-telemetry", {"StarSystem": "Sol"})
    )
    # Matching observability_metric -> does NOT loop on its own emitted metric
    sink.write(
        HarnessEnvelope.now(
            "observability_metric",
            "lag",
            "ed-probes",
            _FakeMetric(10, "ed-probes", "timing", "lag", 1.0),
        )
    )

    assert len(analyzer.seen) == 2
    assert len(emitter.emitted) == 2
    assert emitter.emitted[0].source == "analyzer.skew"

    findings_file = report_dir / "replay_20261229_040000_skew_findings.jsonl"
    snapshot_file = report_dir / "replay_20261229_040000_skew.json"
    assert len(findings_file.read_text(encoding="utf-8").splitlines()) == 2
    snap = json.loads(snapshot_file.read_text(encoding="utf-8"))
    assert snap["processed"] == 2

    sink.close()
    sink.close()  # idempotent


def test_composite_sink_keeps_route_a_isolated_from_route_b(tmp_path: Path) -> None:
    """CompositeSinkAdapter keeps ROUTE_A captures isolated from ROUTE_B analyzer outputs."""
    capture_jsonl = tmp_path / "captures" / "session.jsonl"
    report_dir = tmp_path / "reports"
    emitter = _FakeOtlpEmitter()
    otlp = OtlpSinkAdapter(emitter=emitter)
    analyzer = _RecordingAnalyzer()
    analyzer_sink = AnalyzerSinkAdapter(
        [analyzer],
        observability_sink=otlp,
        report_dir=report_dir,
        regime="live",
        session_id="test",
    )
    composite = create_composite_sink(
        domain_sinks=[JsonlSinkAdapter(capture_jsonl), analyzer_sink],
        observability_sinks=[otlp],
    )
    composite.write(
        HarnessEnvelope.now("raw_telemetry", "Scan", "ed-telemetry", {"BodyName": "Earth"})
    )
    composite.close()

    assert len(capture_jsonl.read_text(encoding="utf-8").splitlines()) == 1
    assert (report_dir / "live_test_skew_findings.jsonl").exists()
    assert (report_dir / "live_test_skew.json").exists()


def test_iter_envelopes_filters_and_open_replay(tmp_path: Path) -> None:
    """iter_envelopes filters categories/sources across .jsonl and .jsonl.gz read-only."""
    gz_path = tmp_path / "cap.jsonl.gz"
    lines = [
        json.dumps(
            {
                "category": "raw_telemetry",
                "topic": "FSDJump",
                "timestamp_ns": 100,
                "source": "ed-telemetry",
                "payload": {},
            }
        ),
        json.dumps(
            {
                "category": "hydrated_model",
                "topic": "Ship",
                "timestamp_ns": 200,
                "source": "ed-event-client",
                "payload": {},
            }
        ),
    ]
    with gzip.open(gz_path, "wt", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")

    filtered = list(iter_envelopes(gz_path, categories=frozenset({"hydrated_model"})))
    assert len(filtered) == 1
    assert filtered[0].source == "ed-event-client"

    async def _drain() -> int:
        adapter = open_replay(gz_path)
        items = [e async for e in adapter.stream()]
        await adapter.close()
        return len(items)

    assert asyncio.run(_drain()) == 2


class _OkIngress:
    async def stream(self) -> AsyncIterator[HarnessEnvelope[Any]]:
        yield HarnessEnvelope.now("raw_telemetry", "LoadGame", "ed-telemetry", {})

    async def close(self) -> None:
        pass


class _FailingIngress:
    async def stream(self) -> AsyncIterator[HarnessEnvelope[Any]]:
        raise RuntimeError("boom")
        yield  # pragma: no cover

    async def close(self) -> None:
        pass


def test_create_multi_capture_pipeline_isolates_faults(tmp_path: Path) -> None:
    """create_multi_capture_pipeline isolates failing ingresses and flushes/closes sink."""
    out = tmp_path / "multi.jsonl"
    sink = JsonlSinkAdapter(out)
    pipeline = create_multi_capture_pipeline([_OkIngress(), _FailingIngress()], sink)
    count = pipeline.start()
    assert count == 1
    assert len(out.read_text(encoding="utf-8").splitlines()) == 1
