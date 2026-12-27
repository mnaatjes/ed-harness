"""Built-in pure, zero-I/O BundleCalculatorPort implementations."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from ed_harness.core.domain.envelope import HarnessEnvelope


class FrequencyCalculator:
    """Computes counts by (category, topic) and inter-event timing distributions."""

    artifact_name: str = "frequencies.json"

    def compute(self, envelopes: Iterable[HarnessEnvelope[Any]]) -> dict[str, Any]:
        """Compute event counts and average inter-event delta_ms per topic."""
        total = 0
        by_category: dict[str, int] = defaultdict(int)
        by_topic_timestamps: dict[str, list[int]] = defaultdict(list)

        for env in envelopes:
            total += 1
            by_category[env.category] += 1
            by_topic_timestamps[env.topic].append(env.timestamp_ns)

        topics_summary: dict[str, dict[str, Any]] = {}
        for topic in sorted(by_topic_timestamps):
            ts_list = sorted(by_topic_timestamps[topic])
            avg_delta_ms: float | None = None
            if len(ts_list) >= 2:
                deltas = [
                    (ts_list[i] - ts_list[i - 1]) / 1_000_000.0 for i in range(1, len(ts_list))
                ]
                avg_delta_ms = round(sum(deltas) / len(deltas), 3)
            topics_summary[topic] = {
                "count": len(ts_list),
                "avg_delta_ms": avg_delta_ms,
            }

        return {
            "total_envelopes": total,
            "by_category": dict(sorted(by_category.items())),
            "by_topic": topics_summary,
        }


class PropertyInventoryCalculator:
    """Extracts observed JSON keys, types, numeric ranges, and capped enum sets (INV-EXP-CAP-01)."""

    artifact_name: str = "property_inventory.json"

    def __init__(self, *, max_examples: int = 50) -> None:
        self._max_examples = max_examples

    def compute(self, envelopes: Iterable[HarnessEnvelope[Any]]) -> dict[str, Any]:
        """Inspect dict payloads per topic and summarize observed properties."""
        # topic -> prop -> stats
        stats: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)

        for env in envelopes:
            if not isinstance(env.payload, dict):
                continue
            topic_props = stats[env.topic]
            for key, val in env.payload.items():
                entry = topic_props.setdefault(
                    key,
                    {
                        "types": set(),
                        "min": None,
                        "max": None,
                        "examples": [],
                        "_seen": set(),
                    },
                )
                type_name = type(val).__name__
                entry["types"].add(type_name)
                if isinstance(val, int | float) and not isinstance(val, bool):
                    entry["min"] = val if entry["min"] is None else min(entry["min"], val)
                    entry["max"] = val if entry["max"] is None else max(entry["max"], val)
                if isinstance(val, str | int | float | bool):
                    marker = repr(val)
                    if marker not in entry["_seen"] and len(entry["examples"]) < self._max_examples:
                        entry["_seen"].add(marker)
                        entry["examples"].append(val)

        serialized: dict[str, dict[str, Any]] = {}
        for topic in sorted(stats):
            serialized[topic] = {}
            for prop in sorted(stats[topic]):
                raw_entry = stats[topic][prop]
                serialized[topic][prop] = {
                    "types": sorted(raw_entry["types"]),
                    "min": raw_entry["min"],
                    "max": raw_entry["max"],
                    "examples": raw_entry["examples"],
                }

        return {"max_examples": self._max_examples, "topics": serialized}
