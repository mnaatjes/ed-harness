"""Unit tests for HarnessEnvelope.__post_init__ guards and pytest11 plugin fixtures."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from ed_harness.adapters.driven.jsonl_sink import JsonlSinkAdapter
from ed_harness.adapters.driven.otlp_sink import OtlpSinkAdapter
from ed_harness.core.domain.envelope import HarnessEnvelope


@dataclass(frozen=True)
class _Metric:
    timestamp_ns: int
    source: str
    kind: str
    name: str
    value: float


def test_harness_envelope_rejects_invalid_category_and_bool_timestamp() -> None:
    """HarnessEnvelope.__post_init__ rejects bad category and bool timestamp_ns."""
    bad_cat: Any = "not_a_category"
    with pytest.raises(ValueError, match="category"):
        HarnessEnvelope(
            category=bad_cat,
            topic="Scan",
            timestamp_ns=10,
            source="test",
            payload={},
        )

    bad_ts: Any = True
    with pytest.raises(ValueError, match="timestamp_ns"):
        HarnessEnvelope(
            category="raw_telemetry",
            topic="Scan",
            timestamp_ns=bad_ts,
            source="test",
            payload={},
        )


def test_pytest11_fixtures_work_out_of_the_box(
    tmp_path: Path,
    make_envelope: Callable[..., HarnessEnvelope[Any]],
    make_replay_ingress: Callable[[Path], Any],
    load_replay_envelopes: Callable[[Path], list[HarnessEnvelope[Any]]],
    recording_sink: Any,
    make_bundle_exporter: Callable[..., Path],
    recording_otlp_emitter: Any,
) -> None:
    """Verify all 5 ADR 0006 pytest11 fixtures are registered and functional."""
    env = make_envelope(topic="FSDJump", payload={"StarSystem": "Sol"})
    recording_sink.write(env)
    recording_sink.flush()
    recording_sink.close()
    assert recording_sink.written == [env]
    assert recording_sink.flushed is True
    assert recording_sink.closed is True

    src_dir = tmp_path / "src"
    src_dir.mkdir()
    jsonl_path = src_dir / "capture.jsonl"
    sink = JsonlSinkAdapter(jsonl_path)
    sink.write(env)
    sink.close()

    assert make_replay_ingress(jsonl_path) is not None
    assert load_replay_envelopes(jsonl_path) == [env]

    bundle_dir = make_bundle_exporter(src_dir)
    assert (bundle_dir / "manifest.json").is_file()

    otlp_sink = OtlpSinkAdapter(emitter=recording_otlp_emitter)
    metric_env = make_envelope(
        category="observability_metric",
        topic="timing",
        payload=_Metric(timestamp_ns=10, source="probe", kind="timing", name="ms", value=1.5),
    )
    otlp_sink.write(metric_env)
    assert recording_otlp_emitter.emitted == [metric_env]
