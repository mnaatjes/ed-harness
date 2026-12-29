"""Offline unit tests for ADR 0003 Driving Ingress Adapters."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from ed_harness.adapters.driving.ed_state_client_ingress import EdStateClientIngressAdapter
from ed_harness.adapters.driving.ed_telemetry_ingress import EdTelemetryHttpIngressAdapter
from ed_harness.adapters.driving.event_client_ingress import EdEventClientIngressAdapter
from ed_harness.adapters.driving.jsonl_replay_ingress import JsonlReplayIngressAdapter
from ed_harness.core.domain.envelope import HarnessEnvelope


@dataclass(frozen=True)
class _FakeHydratedModel:
    event: str
    timestamp_ns: int
    system: str

    def model_dump(self) -> dict[str, Any]:
        return {"event": self.event, "timestamp_ns": self.timestamp_ns, "system": self.system}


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


def test_jsonl_replay_ingress_variable_speed_and_validation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR 0013: JsonlReplayIngressAdapter scales sleeps by speed and clamps max_gap_s."""
    with pytest.raises(ValueError, match="speed must be > 0"):
        JsonlReplayIngressAdapter(tmp_path / "x.jsonl", speed=0.0)
    with pytest.raises(ValueError, match="max_gap_s must be >= 0"):
        JsonlReplayIngressAdapter(tmp_path / "x.jsonl", speed=1.0, max_gap_s=-0.1)

    capture = tmp_path / "paced.jsonl"
    lines = [
        '{"category":"raw_telemetry","topic":"A","timestamp_ns":1000000000,"source":"s","payload":{}}',
        '{"category":"raw_telemetry","topic":"B","timestamp_ns":3000000000,"source":"s","payload":{}}',
        '{"category":"raw_telemetry","topic":"C","timestamp_ns":2500000000,"source":"s","payload":{}}',
        '{"category":"raw_telemetry","topic":"D","timestamp_ns":12500000000,"source":"s","payload":{}}',
    ]
    capture.write_text("\n".join(lines) + "\n", encoding="utf-8")

    sleeps: list[float] = []

    async def _fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    monkeypatch.setattr(asyncio, "sleep", _fake_sleep)

    async def _run(speed: float | None, max_gap_s: float | None) -> int:
        adapter = JsonlReplayIngressAdapter(capture, speed=speed, max_gap_s=max_gap_s)
        items = [env async for env in adapter.stream()]
        await adapter.close()
        return len(items)

    # speed=None -> zero sleeps
    assert asyncio.run(_run(None, None)) == 4
    assert sleeps == []

    # speed=2.0, max_gap_s=1.5:
    # A->B: 2.0s / 2 = 1.0s
    # B->C: -0.5s clamped to 0.0 (no sleep)
    # C->D: 10.0s / 2 = 5.0s clamped to max_gap_s=1.5s
    assert asyncio.run(_run(2.0, 1.5)) == 4
    assert sleeps == [pytest.approx(1.0), pytest.approx(1.5)]
