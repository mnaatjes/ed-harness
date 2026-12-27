"""Offline round-trip parity tests for JsonlSinkAdapter -> JsonlReplayIngressAdapter."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ed_harness.adapters.driven.jsonl_sink import JsonlSinkAdapter
from ed_harness.adapters.driving.jsonl_replay_ingress import JsonlReplayIngressAdapter
from ed_harness.core.domain.envelope import HarnessEnvelope
from ed_harness.core.use_cases.capture_stream import ExecuteStreamCaptureUseCase
from tests.doubles.fake_harness_ports import FakeDataSinkAdapter


@dataclass(frozen=True)
class _SampleModel:
    system: str

    def model_dump(self) -> dict[str, Any]:
        return {"system": self.system}


@dataclass(frozen=True)
class _SampleDecision:
    rule_id: str
    matched: bool


@dataclass(frozen=True)
class _SampleMetric:
    timestamp_ns: int
    source: str
    kind: str
    name: str
    value: float


class _MemoryIngress:
    def __init__(self, items: list[HarnessEnvelope[Any]]) -> None:
        self._items = items

    async def stream(self) -> AsyncIterator[HarnessEnvelope[Any]]:
        for item in self._items:
            yield item

    async def close(self) -> None:
        return None


def test_jsonl_sink_and_replay_roundtrip_parity(tmp_path: Path) -> None:
    """INV-ING-PARITY-01 & INV-SNK-APPEND-01: JSONL sink -> replay preserves all 4 categories."""
    jsonl_path = tmp_path / "capture.jsonl"
    envelopes = [
        HarnessEnvelope(
            category="raw_telemetry",
            topic="FSDJump",
            timestamp_ns=10,
            source="ed-telemetry",
            payload={"StarSystem": "Sol"},
        ),
        HarnessEnvelope(
            category="hydrated_model",
            topic="Scan",
            timestamp_ns=20,
            source="ed-event-client",
            payload=_SampleModel(system="Achenar"),
        ),
        HarnessEnvelope(
            category="rule_outcome",
            topic="R-01",
            timestamp_ns=30,
            source="ed-rules",
            payload=_SampleDecision(rule_id="R-01", matched=True),
        ),
        HarnessEnvelope(
            category="observability_metric",
            topic="timing",
            timestamp_ns=40,
            source="ed-monitor",
            payload=_SampleMetric(
                timestamp_ns=40, source="ed-monitor", kind="timing", name="ms", value=0.5
            ),
        ),
    ]

    # Write in two separate sessions to verify append-only behavior (INV-SNK-APPEND-01)
    asyncio.run(
        ExecuteStreamCaptureUseCase(
            ingress=_MemoryIngress(envelopes[:2]),
            sink=JsonlSinkAdapter(jsonl_path),
        ).run()
    )
    asyncio.run(
        ExecuteStreamCaptureUseCase(
            ingress=_MemoryIngress(envelopes[2:]),
            sink=JsonlSinkAdapter(jsonl_path),
        ).run()
    )

    # Replay back through ExecuteStreamCaptureUseCase into FakeDataSinkAdapter
    fake_sink = FakeDataSinkAdapter()
    replayed_count = asyncio.run(
        ExecuteStreamCaptureUseCase(
            ingress=JsonlReplayIngressAdapter(jsonl_path),
            sink=fake_sink,
        ).run()
    )

    assert replayed_count == 4
    assert [e.category for e in fake_sink.written] == [e.category for e in envelopes]
    assert [e.topic for e in fake_sink.written] == [e.topic for e in envelopes]
    assert [e.timestamp_ns for e in fake_sink.written] == [e.timestamp_ns for e in envelopes]
    assert [e.source for e in fake_sink.written] == [e.source for e in envelopes]
    assert fake_sink.written[0].payload == {"StarSystem": "Sol"}
    assert fake_sink.written[1].payload == {"system": "Achenar"}
    assert fake_sink.written[2].payload == {"rule_id": "R-01", "matched": True}
    assert fake_sink.written[3].payload["value"] == 0.5


def test_jsonl_gz_sink_and_replay_roundtrip_parity(tmp_path: Path) -> None:
    """INV-ING-PARITY-01: gzipped .jsonl.gz sink -> replay preserves HarnessEnvelope."""
    gz_path = tmp_path / "capture.jsonl.gz"
    env = HarnessEnvelope(
        category="raw_telemetry",
        topic="Status",
        timestamp_ns=99,
        source="ed-telemetry",
        payload={"Fuel": {"FuelMain": 16.0}},
    )

    asyncio.run(
        ExecuteStreamCaptureUseCase(
            ingress=_MemoryIngress([env]),
            sink=JsonlSinkAdapter(gz_path),
        ).run()
    )

    fake_sink = FakeDataSinkAdapter()
    replayed_count = asyncio.run(
        ExecuteStreamCaptureUseCase(
            ingress=JsonlReplayIngressAdapter(gz_path),
            sink=fake_sink,
        ).run()
    )

    assert replayed_count == 1
    assert fake_sink.written == [env]
