"""Offline unit tests for RFC 0005 extended BundleCalculatorPort implementations."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ed_harness import export_corpus_bundle
from ed_harness.adapters.driven.jsonl_sink import JsonlSinkAdapter
from ed_harness.core.calculators import (
    CoOccurrenceCalculator,
    HydrationCoverageCalculator,
    PayloadSizeAndDedupCalculator,
    RuleOutcomeSummaryCalculator,
    SessionProgressionCalculator,
    StatusFlagCoOccurrenceCalculator,
    extended_calculators,
)
from ed_harness.core.domain.envelope import HarnessEnvelope


def test_co_occurrence_calculator_computes_windowed_pairs(
    make_envelope: Callable[..., HarnessEnvelope[Any]],
) -> None:
    """CoOccurrenceCalculator counts topic pairs within window_ms."""
    envelopes = [
        make_envelope(topic="FSDJump", timestamp_ns=1_000_000_000),
        make_envelope(topic="FSSDiscoveryScan", timestamp_ns=1_500_000_000),
        make_envelope(topic="Scan", timestamp_ns=10_000_000_000),
    ]
    res = CoOccurrenceCalculator(window_ms=1000.0).compute(envelopes)
    assert len(res["pairs"]) == 1
    assert res["pairs"][0]["topic_a"] == "FSDJump"
    assert res["pairs"][0]["topic_b"] == "FSSDiscoveryScan"
    assert res["pairs"][0]["count"] == 1
    assert res["pairs"][0]["avg_delta_ms"] == 500.0


def test_hydration_coverage_calculator_tracks_fallbacks_and_fields(
    make_envelope: Callable[..., HarnessEnvelope[Any]],
) -> None:
    """HydrationCoverageCalculator summarizes typed vs fallback models."""
    envelopes = [
        make_envelope(
            category="hydrated_model",
            topic="Scan",
            payload={"hydrated_class": "ScanEvent", "is_generic_fallback": False, "a": 1},
        ),
        make_envelope(
            category="hydrated_model",
            topic="UnknownEvent",
            payload={"hydrated_class": "GenericJournal", "is_generic_fallback": True},
        ),
    ]
    res = HydrationCoverageCalculator().compute(envelopes)
    assert res["total_hydrated"] == 2
    assert res["by_topic"]["Scan"]["typed_count"] == 1
    assert res["by_topic"]["UnknownEvent"]["generic_fallback_count"] == 1


def test_status_flag_co_occurrence_calculator_counts_bits_and_pairs(
    make_envelope: Callable[..., HarnessEnvelope[Any]],
) -> None:
    """StatusFlagCoOccurrenceCalculator counts StatusFlags/Flags2 bits and pairs."""
    # Bits 0 and 2 set -> 0b101 = 5; Flags2 bit 1 set -> 0b10 = 2
    envelopes = [
        make_envelope(topic="Status", payload={"Flags": 5, "Flags2": 2}),
        make_envelope(topic="Status", payload={"Flags": 1, "Flags2": 0}),
    ]
    res = StatusFlagCoOccurrenceCalculator().compute(envelopes)
    assert res["total_status_frames"] == 2
    assert res["flags_bit_counts"] == {"0": 2, "2": 1}
    assert res["flags2_bit_counts"] == {"1": 1}
    assert res["flags_co_occurrence"] == {"0:2": 1}


def test_payload_size_and_dedup_calculator(
    make_envelope: Callable[..., HarnessEnvelope[Any]],
) -> None:
    """PayloadSizeAndDedupCalculator computes byte stats and dedup ratio."""
    envelopes = [
        make_envelope(topic="Status", payload={"Fuel": 16.0}),
        make_envelope(topic="Status", payload={"Fuel": 16.0}),
        make_envelope(topic="Status", payload={"Fuel": 15.0}),
    ]
    res = PayloadSizeAndDedupCalculator().compute(envelopes)
    stat = res["by_topic"]["Status"]
    assert stat["total"] == 3
    assert stat["unique"] == 2
    assert stat["dedup_ratio"] == round(2 / 3, 4)
    assert stat["min_bytes"] <= stat["p95_bytes"] <= stat["max_bytes"]


def test_rule_outcome_summary_and_session_progression_calculators(
    make_envelope: Callable[..., HarnessEnvelope[Any]],
) -> None:
    """RuleOutcomeSummaryCalculator and SessionProgressionCalculator handle empty/populated data."""
    envelopes = [
        make_envelope(
            category="rule_outcome",
            topic="R-01",
            payload={"rule_id": "R-01", "matched": True},
        ),
        make_envelope(
            category="rule_outcome",
            topic="R-01",
            payload={"rule_id": "R-01", "matched": False},
        ),
        make_envelope(topic="FSDJump", payload={"JumpDist": 42.5}),
        make_envelope(topic="Loadout", payload={"Ship": "Asp"}),
        make_envelope(topic="SwitchSuitLoadout", payload={"Suit": "Artemis"}),
        make_envelope(topic="MarketBuy", payload={"Count": 5}),
    ]
    rule_res = RuleOutcomeSummaryCalculator().compute(envelopes)
    assert rule_res["total_decisions"] == 2
    assert rule_res["matched"] == 1
    assert rule_res["by_rule"]["R-01"]["hit_rate"] == 0.5

    prog_res = SessionProgressionCalculator().compute(envelopes)
    assert prog_res == {
        "jump_count": 1,
        "total_jump_dist_ly": 42.5,
        "loadout_events": 1,
        "suit_switch_events": 1,
        "market_events": 1,
    }


def test_extended_calculators_integrate_with_export_corpus_bundle(
    tmp_path: Path,
    make_envelope: Callable[..., HarnessEnvelope[Any]],
) -> None:
    """extended_calculators() plug cleanly into export_corpus_bundle()."""
    src_dir = tmp_path / "src"
    sink = JsonlSinkAdapter(src_dir / "capture.jsonl")
    sink.write(make_envelope(topic="FSDJump", payload={"JumpDist": 12.0}))
    sink.close()

    bundle_dir = export_corpus_bundle(
        src_dir,
        tmp_path / "bundle",
        calculators=extended_calculators(),
    )
    manifest = json.loads((bundle_dir / "manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["calculators"]) == 6
    for artifact in manifest["calculators"]:
        assert (bundle_dir / artifact).is_file()
