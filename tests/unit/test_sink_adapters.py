"""Offline unit tests for ADR 0004 Driven Sink Adapters."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from ed_harness.adapters.driven.composite_sink import CompositeSinkAdapter
from ed_harness.adapters.driven.otlp_sink import OtlpSinkAdapter
from ed_harness.adapters.driven.parquet_sink import ParquetSinkAdapter
from ed_harness.adapters.driven.sqlite_sink import SqliteSinkAdapter
from ed_harness.core.domain.envelope import HarnessEnvelope
from ed_harness.core.ports.base import MetricRecordDTO
from tests.doubles.fake_harness_ports import FakeDataSinkAdapter


@dataclass(frozen=True)
class _FakeMetric:
    timestamp_ns: int
    source: str
    kind: str
    name: str
    value: float


@dataclass(frozen=True)
class _FakeModel:
    system: str

    def model_dump(self) -> dict[str, Any]:
        return {"system": self.system}


class _FailingSink:
    def write(self, envelope: HarnessEnvelope[Any]) -> None:
        raise RuntimeError("boom on write")

    def flush(self) -> None:
        raise RuntimeError("boom on flush")

    def close(self) -> None:
        raise RuntimeError("boom on close")


class _FakeOtlpEmitter:
    def __init__(self) -> None:
        self.emitted: list[HarnessEnvelope[MetricRecordDTO]] = []
        self.captures: list[tuple[str, str, float, str | None]] = []
        self.flushed = False
        self.closed = False

    def emit_metric(self, envelope: HarnessEnvelope[MetricRecordDTO]) -> None:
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
        self.flushed = True

    def close(self) -> None:
        self.closed = True


class _FakeParquetWriter:
    def __init__(self) -> None:
        self.writes: list[tuple[Path, list[dict[str, Any]]]] = []

    def write_batch(self, target_file: Path, rows: list[dict[str, Any]]) -> None:
        target_file.parent.mkdir(parents=True, exist_ok=True)
        target_file.write_text("PARQUET_TEST", encoding="utf-8")
        self.writes.append((target_file, rows))


def test_composite_sink_routes_by_category_and_isolates_failures() -> None:
    """INV-PORT-FAILSAFE-01: routes observability vs domain and isolates sink errors."""
    domain_sink = FakeDataSinkAdapter()
    obs_sink = FakeDataSinkAdapter()
    shared_sink = FakeDataSinkAdapter()
    failing = _FailingSink()

    composite = CompositeSinkAdapter(
        sinks=[failing, shared_sink],
        domain_sinks=[domain_sink],
        observability_sinks=[obs_sink],
    )

    domain_env = HarnessEnvelope(
        category="raw_telemetry",
        topic="FSDJump",
        timestamp_ns=10,
        source="ed-telemetry",
        payload={"StarSystem": "Sol"},
    )
    metric_env = HarnessEnvelope(
        category="observability_metric",
        topic="timing",
        timestamp_ns=20,
        source="ed-monitor",
        payload=_FakeMetric(
            timestamp_ns=20, source="ed-monitor", kind="timing", name="ms", value=1.0
        ),
    )

    composite.write(domain_env)
    composite.write(metric_env)
    composite.flush()
    composite.close()

    assert domain_sink.written == [domain_env]
    assert obs_sink.written == [metric_env]
    assert shared_sink.written == [domain_env, metric_env]
    assert shared_sink.flushed is True
    assert shared_sink.closed is True
    assert len(composite.errors) == 4  # 2 writes + 1 flush + 1 close on failing sink


def test_sqlite_sink_appends_domain_envelopes_across_sessions(tmp_path: Path) -> None:
    """INV-SNK-APPEND-01: SqliteSinkAdapter accumulates rows without overwriting."""
    db_path = tmp_path / "harness.db"
    env1 = HarnessEnvelope(
        category="raw_telemetry",
        topic="Scan",
        timestamp_ns=100,
        source="ed-telemetry",
        payload={"BodyName": "Earth"},
    )
    env2 = HarnessEnvelope(
        category="hydrated_model",
        topic="Location",
        timestamp_ns=200,
        source="ed-event-client",
        payload=_FakeModel(system="Sol"),
    )

    s1 = SqliteSinkAdapter(db_path)
    s1.write(env1)
    s1.close()

    s2 = SqliteSinkAdapter(db_path)
    s2.write(env2)
    s2.flush()
    s2.close()

    conn = sqlite3.connect(db_path)
    rows = conn.execute(
        "SELECT category, topic, timestamp_ns, source, payload_json "
        "FROM harness_envelopes ORDER BY id"
    ).fetchall()
    conn.close()

    assert len(rows) == 2
    assert rows[0][:4] == ("raw_telemetry", "Scan", 100, "ed-telemetry")
    assert json.loads(rows[0][4]) == {"BodyName": "Earth"}
    assert rows[1][:4] == ("hydrated_model", "Location", 200, "ed-event-client")
    assert json.loads(rows[1][4]) == {"system": "Sol"}


def test_otlp_sink_streams_metrics_via_injected_emitter() -> None:
    """INV-PORT-OTLP-SCOPE-01: OtlpSinkAdapter forwards MetricRecordDTO to emitter."""
    emitter = _FakeOtlpEmitter()
    sink = OtlpSinkAdapter(emitter=emitter)
    env = HarnessEnvelope(
        category="observability_metric",
        topic="timing",
        timestamp_ns=300,
        source="ed-probes",
        payload=_FakeMetric(
            timestamp_ns=300, source="ed-probes", kind="timing", name="lag", value=0.4
        ),
    )

    sink.write(env)
    sink.flush()
    sink.close()

    assert emitter.emitted == [env]
    assert emitter.flushed is True
    assert emitter.closed is True


def test_otlp_sink_raises_clear_import_error_without_otel_extra(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """OtlpSinkAdapter reports missing [otel] extra cleanly if no emitter injected."""
    import importlib

    def _fail_import(name: str, package: str | None = None) -> Any:
        raise ImportError(f"Simulated missing {name}")

    monkeypatch.setattr(importlib, "import_module", _fail_import)
    sink = OtlpSinkAdapter()
    env = HarnessEnvelope(
        category="observability_metric",
        topic="timing",
        timestamp_ns=300,
        source="ed-probes",
        payload=_FakeMetric(
            timestamp_ns=300, source="ed-probes", kind="timing", name="lag", value=0.4
        ),
    )
    with pytest.raises(ImportError, match="\\[otel\\]"):
        sink.write(env)


def test_parquet_sink_buffers_and_appends_non_overwriting_parts(tmp_path: Path) -> None:
    """INV-SNK-APPEND-01: ParquetSinkAdapter writes incrementing part files per partition."""
    writer = _FakeParquetWriter()
    sink = ParquetSinkAdapter(tmp_path / "parquet", batch_size=2, writer=writer)

    for idx in range(3):
        sink.write(
            HarnessEnvelope(
                category="raw_telemetry",
                topic="FSDJump",
                timestamp_ns=100 + idx,
                source="ed-telemetry",
                payload={"idx": idx},
            )
        )
    sink.close()

    assert len(writer.writes) == 2
    assert writer.writes[0][0].name == "part_000000.parquet"
    assert len(writer.writes[0][1]) == 2
    assert writer.writes[1][0].name == "part_000001.parquet"
    assert len(writer.writes[1][1]) == 1


def test_parquet_sink_raises_clear_import_error_without_pyarrow(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ParquetSinkAdapter reports missing [parquet] extra cleanly if pyarrow absent."""
    import importlib

    def _fail_import(name: str, package: str | None = None) -> Any:
        raise ImportError(f"Simulated missing {name}")

    monkeypatch.setattr(importlib, "import_module", _fail_import)
    sink = ParquetSinkAdapter(tmp_path / "parquet")
    sink.write(
        HarnessEnvelope(
            category="raw_telemetry",
            topic="Scan",
            timestamp_ns=1,
            source="ed-telemetry",
            payload={"x": 1},
        )
    )
    with pytest.raises(ImportError, match="\\[parquet\\]"):
        sink.flush()


def test_composite_sink_records_capture_metrics_and_errors(tmp_path: Path) -> None:
    """CompositeSinkAdapter forwards capture throughput, latency, and errors to OtlpSinkAdapter."""
    from ed_harness.adapters.driven.jsonl_sink import JsonlSinkAdapter

    emitter = _FakeOtlpEmitter()
    otlp = OtlpSinkAdapter(emitter=emitter)
    jsonl = JsonlSinkAdapter(tmp_path / "out.jsonl")

    composite = CompositeSinkAdapter(
        domain_sinks=[jsonl],
        observability_sinks=[otlp],
    )
    composite.write(
        HarnessEnvelope(
            category="raw_telemetry",
            topic="FSDJump",
            timestamp_ns=100,
            source="ed-telemetry",
            payload={"StarSystem": "Sol"},
        )
    )
    assert len(emitter.captures) == 1
    cat, topic, latency_ms, err = emitter.captures[0]
    assert cat == "raw_telemetry"
    assert topic == "FSDJump"
    assert latency_ms >= 0.0
    assert err is None

    failing_composite = CompositeSinkAdapter(
        domain_sinks=[_FailingSink()],
        observability_sinks=[otlp],
    )
    failing_composite.write(
        HarnessEnvelope(
            category="raw_telemetry",
            topic="Scan",
            timestamp_ns=200,
            source="ed-telemetry",
            payload={"BodyName": "Earth"},
        )
    )
    assert emitter.captures[1][3] == "RuntimeError"
    composite.close()


@pytest.mark.parametrize("category", ["raw_telemetry", "hydrated_model", "rule_outcome"])
def test_otlp_sink_rejects_all_domain_categories(category: str) -> None:
    """INV-PORT-OTLP-SCOPE-01: OtlpSinkAdapter rejects every domain DataCategory at runtime."""
    otlp = OtlpSinkAdapter(emitter=_FakeOtlpEmitter())
    env = HarnessEnvelope(
        category=category,  # type: ignore[arg-type]
        topic="TestTopic",
        timestamp_ns=100,
        source="ed-telemetry",
        payload={"k": "v"},
    )
    with pytest.raises(TypeError, match="INV-PORT-OTLP-SCOPE-01"):
        otlp.write(env)  # type: ignore[arg-type]


def test_sqlite_sink_rejects_observability_metric(tmp_path: Path) -> None:
    """INV-SNK-SQLITE-01: SqliteSinkAdapter rejects observability_metric at runtime."""
    from ed_harness.adapters.driven.sqlite_sink import SqliteSinkAdapter

    sink = SqliteSinkAdapter(tmp_path / "metrics_rejected.db")
    env = HarnessEnvelope(
        category="observability_metric",
        topic="latency",
        timestamp_ns=100,
        source="ed-monitor",
        payload=_FakeMetric(
            timestamp_ns=100, source="ed-monitor", kind="timing", name="ms", value=1.0
        ),
    )
    with pytest.raises(TypeError, match="INV-SNK-SQLITE-01"):
        sink.write(env)  # type: ignore[arg-type]
    sink.close()
