"""Opt-in live smoke tests against a running ed-telemetry server (ADR 0007)."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from ed_harness.adapters.driven.jsonl_sink import JsonlSinkAdapter
from ed_harness.adapters.driving.ed_telemetry_ingress import EdTelemetryHttpIngressAdapter
from ed_harness.core.use_cases.capture_stream import ExecuteStreamCaptureUseCase
from ed_harness.testing.smoke import (
    SmokeConfig,
    check_telemetry_preflight,
    fetch_bounded_events,
)

pytestmark = pytest.mark.smoke


def test_live_telemetry_preflight_passes() -> None:
    """INV-SMK-FAILFAST-01: Live ed-telemetry /health responds within timeout."""
    config = SmokeConfig.from_env()
    result = check_telemetry_preflight(config)
    assert isinstance(result, dict)


def test_live_telemetry_bounded_capture_to_jsonl(tmp_path: Path) -> None:
    """INV-SMK-BOUNDED-01: Bounded live read routes cleanly to JsonlSinkAdapter in tmp_path."""
    config = SmokeConfig.from_env()
    check_telemetry_preflight(config)

    out_file = tmp_path / "smoke_capture.jsonl"
    ingress = EdTelemetryHttpIngressAdapter(lambda: fetch_bounded_events(config))
    sink = JsonlSinkAdapter(out_file)
    count = asyncio.run(
        ExecuteStreamCaptureUseCase(ingress=ingress, sink=sink).run(max_events=config.max_events)
    )
    assert count <= config.max_events
