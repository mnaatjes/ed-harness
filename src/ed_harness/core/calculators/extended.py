"""Extended zero-I/O BundleCalculatorPort implementations (RFC 0005)."""

from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from ed_harness.core.domain.envelope import HarnessEnvelope
from ed_harness.core.ports.driven.calculator_port import BundleCalculatorPort


def _as_dict(payload: Any) -> dict[str, Any] | None:
    if isinstance(payload, dict):
        return payload
    model_dump = getattr(payload, "model_dump", None)
    if callable(model_dump):
        dumped = model_dump()
        if isinstance(dumped, dict):
            return dumped
    if hasattr(payload, "__dict__"):
        return dict(vars(payload))
    return None


class CoOccurrenceCalculator:
    """Computes sliding-window topic co-occurrence counts and avg delta_ms."""

    artifact_name: str = "event_relationships.json"

    def __init__(self, *, window_ms: float = 2000.0) -> None:
        self._window_ms = window_ms

    def compute(self, envelopes: Iterable[HarnessEnvelope[Any]]) -> dict[str, Any]:
        ordered = sorted(envelopes, key=lambda e: (e.timestamp_ns, e.topic))
        pair_deltas: dict[tuple[str, str], list[float]] = defaultdict(list)

        for i, env_a in enumerate(ordered):
            for j in range(i + 1, len(ordered)):
                env_b = ordered[j]
                delta_ms = (env_b.timestamp_ns - env_a.timestamp_ns) / 1_000_000.0
                if delta_ms > self._window_ms:
                    break
                if env_a.topic == env_b.topic:
                    continue
                pair = (
                    (env_a.topic, env_b.topic)
                    if env_a.topic < env_b.topic
                    else (env_b.topic, env_a.topic)
                )
                pair_deltas[pair].append(delta_ms)

        pairs = [
            {
                "topic_a": a,
                "topic_b": b,
                "count": len(deltas),
                "avg_delta_ms": round(sum(deltas) / len(deltas), 3),
            }
            for (a, b), deltas in sorted(
                pair_deltas.items(), key=lambda item: (-len(item[1]), item[0])
            )
        ]
        return {"window_ms": self._window_ms, "pairs": pairs}


class HydrationCoverageCalculator:
    """Measures typed-model vs. generic-fallback rates and field counts per topic."""

    artifact_name: str = "hydration_coverage.json"

    def compute(self, envelopes: Iterable[HarnessEnvelope[Any]]) -> dict[str, Any]:
        by_topic: dict[str, dict[str, Any]] = {}
        total = 0

        for env in envelopes:
            if env.category != "hydrated_model":
                continue
            total += 1
            p_dict = _as_dict(env.payload)
            cls_name = (
                str(p_dict.get("hydrated_class"))
                if p_dict and p_dict.get("hydrated_class")
                else type(env.payload).__name__
            )
            is_fallback = bool(
                p_dict.get("is_generic_fallback", False)
                if p_dict is not None
                else getattr(env.payload, "is_generic_fallback", False)
            )
            field_count = len(p_dict) if p_dict is not None else 0

            entry = by_topic.setdefault(
                env.topic,
                {
                    "total": 0,
                    "typed_count": 0,
                    "generic_fallback_count": 0,
                    "field_counts": [],
                    "classes": set(),
                },
            )
            entry["total"] += 1
            if is_fallback:
                entry["generic_fallback_count"] += 1
            else:
                entry["typed_count"] += 1
            entry["field_counts"].append(field_count)
            entry["classes"].add(cls_name)

        topics_out = {
            topic: {
                "total": e["total"],
                "typed_count": e["typed_count"],
                "generic_fallback_count": e["generic_fallback_count"],
                "avg_field_count": round(sum(e["field_counts"]) / len(e["field_counts"]), 2),
                "classes": sorted(e["classes"]),
            }
            for topic, e in sorted(by_topic.items())
        }
        return {"total_hydrated": total, "by_topic": topics_out}


class StatusFlagCoOccurrenceCalculator:
    """Computes observed StatusFlags/StatusFlags2 bit frequencies and co-occurrence."""

    artifact_name: str = "status_flags.json"

    def compute(self, envelopes: Iterable[HarnessEnvelope[Any]]) -> dict[str, Any]:
        flags_counts: dict[str, int] = defaultdict(int)
        flags2_counts: dict[str, int] = defaultdict(int)
        flags_pairs: dict[str, int] = defaultdict(int)
        frames = 0

        for env in envelopes:
            p_dict = _as_dict(env.payload)
            if p_dict is None:
                continue
            f1 = p_dict.get("Flags")
            f2 = p_dict.get("Flags2")
            if not isinstance(f1, int) or isinstance(f1, bool):
                f1 = None
            if not isinstance(f2, int) or isinstance(f2, bool):
                f2 = None
            if f1 is None and f2 is None:
                continue
            frames += 1

            if f1 is not None:
                active_bits = [bit for bit in range(32) if (f1 >> bit) & 1]
                for bit in active_bits:
                    flags_counts[str(bit)] += 1
                for idx, b1 in enumerate(active_bits):
                    for b2 in active_bits[idx + 1 :]:
                        flags_pairs[f"{b1}:{b2}"] += 1

            if f2 is not None:
                for bit in range(32):
                    if (f2 >> bit) & 1:
                        flags2_counts[str(bit)] += 1

        return {
            "total_status_frames": frames,
            "flags_bit_counts": dict(sorted(flags_counts.items(), key=lambda x: int(x[0]))),
            "flags2_bit_counts": dict(sorted(flags2_counts.items(), key=lambda x: int(x[0]))),
            "flags_co_occurrence": dict(sorted(flags_pairs.items())),
        }


class PayloadSizeAndDedupCalculator:
    """Computes byte-size distributions and deduplication ratios per topic."""

    artifact_name: str = "payload_stats.json"

    def compute(self, envelopes: Iterable[HarnessEnvelope[Any]]) -> dict[str, Any]:
        sizes: dict[str, list[int]] = defaultdict(list)
        hashes: dict[str, set[str]] = defaultdict(set)

        for env in envelopes:
            p_data = _as_dict(env.payload)
            raw_obj: Any = p_data if p_data is not None else env.payload
            raw_bytes = json.dumps(raw_obj, sort_keys=True, default=str).encode("utf-8")
            sizes[env.topic].append(len(raw_bytes))
            hashes[env.topic].add(hashlib.sha256(raw_bytes).hexdigest())

        by_topic: dict[str, dict[str, Any]] = {}
        for topic in sorted(sizes):
            s_list = sorted(sizes[topic])
            total = len(s_list)
            unique = len(hashes[topic])
            p95_idx = max(0, math.ceil(0.95 * total) - 1)
            by_topic[topic] = {
                "total": total,
                "unique": unique,
                "dedup_ratio": round(unique / total, 4),
                "min_bytes": s_list[0],
                "avg_bytes": round(sum(s_list) / total, 2),
                "p95_bytes": s_list[p95_idx],
                "max_bytes": s_list[-1],
            }

        return {"by_topic": by_topic}


class RuleOutcomeSummaryCalculator:
    """Aggregates rule-outcome Decision match/miss counts and hit rates."""

    artifact_name: str = "rule_outcomes.json"

    def compute(self, envelopes: Iterable[HarnessEnvelope[Any]]) -> dict[str, Any]:
        total = 0
        matched_total = 0
        by_rule: dict[str, dict[str, int]] = {}

        for env in envelopes:
            if env.category != "rule_outcome":
                continue
            total += 1
            p_dict = _as_dict(env.payload)
            matched = bool(
                p_dict.get("matched", False)
                if p_dict is not None
                else getattr(env.payload, "matched", False)
            )
            rule_id = str(
                (p_dict.get("rule_id") if p_dict else getattr(env.payload, "rule_id", None))
                or env.topic
            )
            if matched:
                matched_total += 1
            entry = by_rule.setdefault(rule_id, {"total": 0, "matched": 0, "missed": 0})
            entry["total"] += 1
            if matched:
                entry["matched"] += 1
            else:
                entry["missed"] += 1

        rules_out = {
            rid: {
                **counts,
                "hit_rate": round(counts["matched"] / counts["total"], 4),
            }
            for rid, counts in sorted(by_rule.items())
        }
        return {
            "total_decisions": total,
            "matched": matched_total,
            "missed": total - matched_total,
            "by_rule": rules_out,
        }


class SessionProgressionCalculator:
    """Summarizes travel (JumpDist), loadout/suit transitions, and market events."""

    artifact_name: str = "session_progression.json"

    def compute(self, envelopes: Iterable[HarnessEnvelope[Any]]) -> dict[str, Any]:
        jump_count = 0
        total_jump_dist = 0.0
        loadout_events = 0
        suit_switch_events = 0
        market_events = 0

        for env in envelopes:
            p_dict = _as_dict(env.payload) or {}
            if env.topic == "FSDJump":
                jump_count += 1
                dist = p_dict.get("JumpDist")
                if isinstance(dist, int | float) and not isinstance(dist, bool):
                    total_jump_dist += float(dist)
            elif env.topic == "Loadout":
                loadout_events += 1
            elif env.topic in ("SwitchSuitLoadout", "SuitLoadout"):
                suit_switch_events += 1
            elif env.topic in ("Market", "MarketBuy", "MarketSell", "Cargo"):
                market_events += 1

        return {
            "jump_count": jump_count,
            "total_jump_dist_ly": round(total_jump_dist, 2),
            "loadout_events": loadout_events,
            "suit_switch_events": suit_switch_events,
            "market_events": market_events,
        }


def extended_calculators() -> list[BundleCalculatorPort]:
    """Return instances of all six RFC 0005 extended BundleCalculatorPort calculators."""
    return [
        CoOccurrenceCalculator(),
        HydrationCoverageCalculator(),
        StatusFlagCoOccurrenceCalculator(),
        PayloadSizeAndDedupCalculator(),
        RuleOutcomeSummaryCalculator(),
        SessionProgressionCalculator(),
    ]
