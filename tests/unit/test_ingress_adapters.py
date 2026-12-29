"""Offline unit tests for all 6 ADR 0003 Driving Ingress Adapters."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from ed_harness.adapters.driving.ed_rules_ingress import EdRulesIngressAdapter
from ed_harness.adapters.driving.ed_state_client_ingress import EdStateClientIngressAdapter
from ed_harness.adapters.driving.ed_telemetry_ingress import EdTelemetryHttpIngressAdapter
from ed_harness.adapters.driving.event_client_ingress import EdEventClientIngressAdapter
from ed_harness.adapters.driving.jsonl_replay_ingress import JsonlReplayIngressAdapter
from ed_harness.adapters.driving.monitor_bus_ingress import MonitorBusIngressAdapter
from ed_harness.core.domain.envelope import HarnessEnvelope


@dataclass(frozen=True)
class _FakeHydratedModel:
    event: str
    timestamp_ns: int
    system: str

    def model_dump(self) -> dict[str, Any]:
        return {"event": self.event, "timestamp_ns": self.timestamp_ns, "system": self.system}


@dataclass(frozen=True)
class _FakeDecision:
    rule_id: str
    matched: bool
    timestamp_ns: int


@dataclass(frozen=True)
class _FakeMetric:
    timestamp_ns: int
    source: str
    kind: str
    name: str
    value: float


class _FakeMonitorBus:
    def __init__(self) -> None:
        self.callbacks: list[Callable[[Any], None]] = []

    def subscribe(self, callback: Callable[[Any], None]) -> None:
        self.callbacks.append(callback)

    def unsubscribe(self, callback: Callable[[Any], None]) -> None:
        if callback in self.callbacks:
            self.callbacks.remove(callback)

    def emit(self, record: Any) -> None:
        for cb in list(self.callbacks):
            cb(record)


def test_ed_telemetry_http_ingress_normalizes_raw_dicts() -> None:
    """EdTelemetryHttpIngressAdapter yields RawTelemetryEnvelope records."""

    async def _gen() -> AsyncIterator[dict[str, Any]]:
        yield {"event": "FSDJump", "timestamp_ns": 100, "StarSystem": "Sol"}

    async def _run() -> list[HarnessEnvelope[Any]]:
        adapter = EdTelemetryHttpIngressAdapter(_gen)
        items = [env async for env in adapter.stream()]
        await adapter.close()
        return items

    results = asyncio.run(_run())
    assert len(results) == 1
    assert results[0].category == "raw_telemetry"
    assert results[0].topic == "FSDJump"
    assert results[0].timestamp_ns == 100
    assert results[0].source == "ed-telemetry"
    assert results[0].payload["StarSystem"] == "Sol"


def test_ed_event_client_ingress_normalizes_hydrated_models() -> None:
    """EdEventClientIngressAdapter yields HydratedModelEnvelope records."""

    async def _gen() -> AsyncIterator[_FakeHydratedModel]:
        yield _FakeHydratedModel(event="Scan", timestamp_ns=200, system="Achenar")

    async def _run() -> list[HarnessEnvelope[Any]]:
        adapter = EdEventClientIngressAdapter(_gen)
        items = [env async for env in adapter.stream()]
        await adapter.close()
        return items

    results = asyncio.run(_run())
    assert len(results) == 1
    assert results[0].category == "hydrated_model"
    assert results[0].topic == "Scan"
    assert results[0].source == "ed-event-client"


def test_ed_state_client_ingress_normalizes_game_state() -> None:
    """EdStateClientIngressAdapter yields HydratedModelEnvelope with topic='game_state'."""

    async def _gen() -> AsyncIterator[_FakeHydratedModel]:
        yield _FakeHydratedModel(event="GameState", timestamp_ns=300, system="Shinrarta")

    async def _run() -> list[HarnessEnvelope[Any]]:
        adapter = EdStateClientIngressAdapter(_gen)
        items = [env async for env in adapter.stream()]
        await adapter.close()
        return items

    results = asyncio.run(_run())
    assert len(results) == 1
    assert results[0].category == "hydrated_model"
    assert results[0].topic == "game_state"
    assert results[0].source == "ed-state-client"


def test_monitor_bus_ingress_subscribes_and_drops_oldest_when_full() -> None:
    """MonitorBusIngressAdapter bridges MonitorBus and enforces bounded queue."""

    async def _run() -> tuple[list[HarnessEnvelope[Any]], int]:
        bus = _FakeMonitorBus()
        adapter = MonitorBusIngressAdapter(bus, maxsize=1)
        stream_iter = adapter.stream()

        async def _pull_first() -> HarnessEnvelope[Any]:
            return await anext(stream_iter)

        task: asyncio.Task[HarnessEnvelope[Any]] = asyncio.create_task(_pull_first())
        await asyncio.sleep(0)

        bus.emit(_FakeMetric(timestamp_ns=1, source="probe", kind="timing", name="a", value=1.0))
        first = await task

        # Emit 2 items into maxsize=1 queue without reading: oldest should be dropped
        bus.emit(_FakeMetric(timestamp_ns=2, source="probe", kind="timing", name="b", value=2.0))
        bus.emit(_FakeMetric(timestamp_ns=3, source="probe", kind="timing", name="c", value=3.0))
        second = await anext(stream_iter)
        await adapter.close()
        return [first, second], len(bus.callbacks)

    items, remaining_subs = asyncio.run(_run())
    assert items[0].payload.name == "a"
    assert items[1].payload.name == "c"
    assert items[1].category == "observability_metric"
    assert remaining_subs == 0


def test_ed_rules_ingress_bridges_decision_callbacks() -> None:
    """EdRulesIngressAdapter normalizes DecisionDTO callbacks into RuleOutcomeEnvelope."""

    async def _run() -> list[HarnessEnvelope[Any]]:
        adapter = EdRulesIngressAdapter()
        adapter.on_decision(_FakeDecision(rule_id="R-01", matched=True, timestamp_ns=400))
        await adapter.close()
        return [env async for env in adapter.stream()]

    results = asyncio.run(_run())
    assert len(results) == 1
    assert results[0].category == "rule_outcome"
    assert results[0].topic == "R-01"
    assert results[0].payload.matched is True


def test_jsonl_replay_ingress_validates_malformed_lines(tmp_path: Path) -> None:
    """JsonlReplayIngressAdapter raises ValueError on missing required keys or bad category."""
    bad_file = tmp_path / "bad.jsonl"
    bad_file.write_text('{"category": "unknown", "topic": "x"}\n', encoding="utf-8")

    async def _run() -> None:
        adapter = JsonlReplayIngressAdapter(bad_file)
        async for _ in adapter.stream():
            pass

    with pytest.raises(ValueError, match="missing required HarnessEnvelope keys"):
        asyncio.run(_run())


def test_jsonl_replay_ingress_is_read_only(tmp_path: Path) -> None:
    """INV-EGR-RO-01: JsonlReplayIngressAdapter never mutates source capture files."""
    capture = tmp_path / "capture.jsonl"
    capture.write_text(
        '{"category": "raw_telemetry", "topic": "LoadGame", '
        '"timestamp_ns": 100, "source": "ed-telemetry", "payload": {"Commander": " Jameson"}}\n',
        encoding="utf-8",
    )
    before_bytes = capture.read_bytes()
    before_mtime = capture.stat().st_mtime_ns

    async def _run() -> int:
        adapter = JsonlReplayIngressAdapter(capture)
        items = [env async for env in adapter.stream()]
        await adapter.close()
        return len(items)

    assert asyncio.run(_run()) == 1
    assert capture.read_bytes() == before_bytes
    assert capture.stat().st_mtime_ns == before_mtime
