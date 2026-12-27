"""Zero-boilerplate pytest11 fixtures for ed-harness consumers (ADR 0006)."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

from ed_harness.adapters.driving.jsonl_replay_ingress import JsonlReplayIngressAdapter
from ed_harness.adapters.export_bundle import CorpusBundleExporter
from ed_harness.core.domain.envelope import DataCategory, HarnessEnvelope
from ed_harness.core.ports.base import MetricRecordDTO
from ed_harness.core.ports.driven.calculator_port import BundleCalculatorPort


class RecordingSink:
    """In-memory DataSinkPort recording all written envelopes."""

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


class RecordingOtlpEmitter:
    """In-memory OTLP emitter double for offline OtlpSinkAdapter tests."""

    def __init__(self) -> None:
        self.emitted: list[HarnessEnvelope[MetricRecordDTO]] = []
        self.flushed = False
        self.closed = False

    def emit_metric(self, envelope: HarnessEnvelope[MetricRecordDTO]) -> None:
        self.emitted.append(envelope)

    def flush(self) -> None:
        self.flushed = True

    def close(self) -> None:
        self.closed = True


@pytest.fixture
def make_replay_ingress() -> Callable[[Path], JsonlReplayIngressAdapter]:
    """Return a factory creating JsonlReplayIngressAdapter for a .jsonl/.jsonl.gz path."""

    def _factory(source_path: Path) -> JsonlReplayIngressAdapter:
        return JsonlReplayIngressAdapter(source_path)

    return _factory


@pytest.fixture
def load_replay_envelopes() -> Callable[[Path], list[HarnessEnvelope[Any]]]:
    """Return a helper loading all HarnessEnvelopes from a .jsonl/.jsonl.gz file."""

    def _loader(source_path: Path) -> list[HarnessEnvelope[Any]]:
        async def _read() -> list[HarnessEnvelope[Any]]:
            adapter = JsonlReplayIngressAdapter(source_path)
            try:
                return [env async for env in adapter.stream()]
            finally:
                await adapter.close()

        return asyncio.run(_read())

    return _loader


@pytest.fixture
def recording_sink() -> RecordingSink:
    """Return a fresh in-memory RecordingSink implementing DataSinkPort."""
    return RecordingSink()


@pytest.fixture
def make_envelope() -> Callable[..., HarnessEnvelope[Any]]:
    """Return a factory creating valid HarnessEnvelope instances with defaults."""

    def _factory(
        *,
        category: DataCategory = "raw_telemetry",
        topic: str = "TestEvent",
        timestamp_ns: int = 1_000,
        source: str = "test",
        payload: Any = None,
    ) -> HarnessEnvelope[Any]:
        return HarnessEnvelope(
            category=category,
            topic=topic,
            timestamp_ns=timestamp_ns,
            source=source,
            payload={} if payload is None else payload,
        )

    return _factory


@pytest.fixture
def make_bundle_exporter(tmp_path: Path) -> Callable[..., Path]:
    """Return a helper running CorpusBundleExporter into a temp directory."""

    def _exporter(
        source_dir: Path,
        *,
        compress: bool = False,
        calculators: Sequence[BundleCalculatorPort] | None = None,
    ) -> Path:
        out_dir = tmp_path / "exported_bundle"
        exporter = CorpusBundleExporter(
            source_dir,
            calculators=calculators,
            compress=compress,
        )
        return Path(exporter.export(str(out_dir)))

    return _exporter


@pytest.fixture
def recording_otlp_emitter() -> RecordingOtlpEmitter:
    """Return a fresh in-memory RecordingOtlpEmitter for OtlpSinkAdapter."""
    return RecordingOtlpEmitter()
