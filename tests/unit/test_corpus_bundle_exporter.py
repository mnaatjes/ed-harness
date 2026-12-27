"""Offline unit tests for ADR 0005 CorpusBundleExporter and BundleCalculatorPort."""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from ed_harness.adapters.driven.jsonl_sink import JsonlSinkAdapter
from ed_harness.adapters.driven.sqlite_sink import SqliteSinkAdapter
from ed_harness.adapters.driving.jsonl_replay_ingress import JsonlReplayIngressAdapter
from ed_harness.adapters.export_bundle import CorpusBundleExporter, default_export_dir
from ed_harness.core.domain.envelope import HarnessEnvelope


class _CustomCalculator:
    artifact_name: str = "custom_summary.json"

    def compute(self, envelopes: Iterable[HarnessEnvelope[Any]]) -> dict[str, Any]:
        return {"custom_total": sum(1 for _ in envelopes)}


def _seed_jsonl(path: Path, envelopes: list[HarnessEnvelope[Any]]) -> None:
    sink = JsonlSinkAdapter(path)
    for env in envelopes:
        sink.write(env)
    sink.close()


def test_exporter_read_only_on_jsonl_and_sqlite(tmp_path: Path) -> None:
    """INV-EGR-RO-01: Exporting from JSONL and SQLite leaves source files untouched."""
    src_dir = tmp_path / "source"
    src_dir.mkdir()
    jsonl_file = src_dir / "events.jsonl"
    db_file = src_dir / "events.db"

    e1 = HarnessEnvelope(
        "raw_telemetry", "FSDJump", 1_000_000, "ed-telemetry", {"StarSystem": "Sol"}
    )
    e2 = HarnessEnvelope("raw_telemetry", "Scan", 2_000_000, "ed-telemetry", {"BodyName": "Earth"})
    _seed_jsonl(jsonl_file, [e1])

    sql_sink = SqliteSinkAdapter(db_file)
    sql_sink.write(e2)
    sql_sink.close()

    jsonl_before = jsonl_file.read_bytes()
    db_before = db_file.read_bytes()

    bundle_dir = Path(CorpusBundleExporter(src_dir).export(str(tmp_path / "bundle")))
    assert jsonl_file.read_bytes() == jsonl_before
    assert db_file.read_bytes() == db_before
    manifest = json.loads((bundle_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["total_input_envelopes"] == 2


def test_exporter_deduplicates_identical_payloads(tmp_path: Path) -> None:
    """Duplicate payloads collapse to one representative facsimile per unique hash."""
    src_dir = tmp_path / "source"
    dup = HarnessEnvelope("raw_telemetry", "Status", 10, "ed-telemetry", {"Fuel": 16.0})
    dup2 = HarnessEnvelope("raw_telemetry", "Status", 20, "ed-telemetry", {"Fuel": 16.0})
    unique = HarnessEnvelope("raw_telemetry", "Status", 30, "ed-telemetry", {"Fuel": 15.5})
    _seed_jsonl(src_dir / "status.jsonl", [dup, dup2, unique])

    bundle_dir = Path(CorpusBundleExporter(src_dir).export(str(tmp_path / "bundle")))
    lines = (bundle_dir / "facsimiles" / "Status.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2


def test_exporter_redacts_secrets_hosts_and_home_paths(tmp_path: Path) -> None:
    """INV-EGR-REDACT-01: Secrets, local URLs, and /home/ paths are scrubbed."""
    src_dir = tmp_path / "source"
    env = HarnessEnvelope(
        category="raw_telemetry",
        topic="Config",
        timestamp_ns=10,
        source="ed-telemetry",
        payload={
            "api_key": "super-secret-123",
            "auth_token": "tok-xyz",
            "target_url": "http://michael-desktop:8080/api/v1/stream",
            "log_path": "/home/michael/logs/ed.log",
        },
    )
    _seed_jsonl(src_dir / "cfg.jsonl", [env])

    bundle_dir = Path(CorpusBundleExporter(src_dir).export(str(tmp_path / "bundle")))
    fac_text = (bundle_dir / "facsimiles" / "Config.jsonl").read_text(encoding="utf-8")
    inv_text = (bundle_dir / "property_inventory.json").read_text(encoding="utf-8")

    for forbidden in ("super-secret-123", "tok-xyz", "michael-desktop", "/home/michael"):
        assert forbidden not in fac_text
        assert forbidden not in inv_text


def test_property_inventory_caps_distinct_examples_and_computes_ranges(tmp_path: Path) -> None:
    """INV-EXP-CAP-01: Caps distinct examples at <= 50 while preserving numeric min/max."""
    src_dir = tmp_path / "source"
    envelopes = [
        HarnessEnvelope("raw_telemetry", "Scan", 100 + i, "ed-telemetry", {"BodyID": i})
        for i in range(120)
    ]
    _seed_jsonl(src_dir / "scan.jsonl", envelopes)

    bundle_dir = Path(CorpusBundleExporter(src_dir).export(str(tmp_path / "bundle")))
    inv = json.loads((bundle_dir / "property_inventory.json").read_text(encoding="utf-8"))
    body_id_info = inv["topics"]["Scan"]["BodyID"]
    assert body_id_info["min"] == 0
    assert body_id_info["max"] == 119
    assert len(body_id_info["examples"]) == 50


def test_exporter_determinism_and_manifest_sha256_checksums(tmp_path: Path) -> None:
    """INV-EGR-DET-01: Identical inputs produce identical bundles and valid SHA-256 checksums."""
    src_dir = tmp_path / "source"
    envelopes = [
        HarnessEnvelope(
            "raw_telemetry", "FSDJump", 1_000_000, "ed-telemetry", {"StarSystem": "Sol"}
        ),
        HarnessEnvelope(
            "raw_telemetry", "FSDJump", 3_000_000, "ed-telemetry", {"StarSystem": "Achenar"}
        ),
    ]
    _seed_jsonl(src_dir / "jump.jsonl", envelopes)

    b1 = Path(CorpusBundleExporter(src_dir).export(str(tmp_path / "b1")))
    b2 = Path(CorpusBundleExporter(src_dir).export(str(tmp_path / "b2")))

    m1 = json.loads((b1 / "manifest.json").read_text(encoding="utf-8"))
    m2 = json.loads((b2 / "manifest.json").read_text(encoding="utf-8"))
    assert m1 == m2

    for rel_path, expected_sha in m1["checksums"].items():
        actual_sha = hashlib.sha256((b1 / rel_path).read_bytes()).hexdigest()
        assert actual_sha == expected_sha


def test_exporter_compressed_facsimiles_are_replayable(tmp_path: Path) -> None:
    """compress=True emits .jsonl.gz readable by JsonlReplayIngressAdapter."""
    src_dir = tmp_path / "source"
    env = HarnessEnvelope(
        "raw_telemetry", "Docking", 500, "ed-telemetry", {"StationName": "Jameson"}
    )
    _seed_jsonl(src_dir / "dock.jsonl", [env])

    bundle_dir = Path(
        CorpusBundleExporter(src_dir, compress=True).export(str(tmp_path / "bundle_gz"))
    )
    gz_file = bundle_dir / "facsimiles" / "Docking.jsonl.gz"
    assert gz_file.is_file()

    async def _replay() -> list[HarnessEnvelope[Any]]:
        adapter = JsonlReplayIngressAdapter(gz_file)
        return [item async for item in adapter.stream()]

    replayed = asyncio.run(_replay())
    assert replayed == [env]


def test_exporter_supports_pluggable_calculator_injection(tmp_path: Path) -> None:
    """Injecting a custom BundleCalculatorPort emits its artifact and logs it in manifest."""
    src_dir = tmp_path / "source"
    _seed_jsonl(
        src_dir / "a.jsonl",
        [HarnessEnvelope("raw_telemetry", "Ping", 1, "ed-telemetry", {"ok": True})],
    )

    bundle_dir = Path(
        CorpusBundleExporter(src_dir, calculators=[_CustomCalculator()]).export(
            str(tmp_path / "custom")
        )
    )
    custom_data = json.loads((bundle_dir / "custom_summary.json").read_text(encoding="utf-8"))
    manifest = json.loads((bundle_dir / "manifest.json").read_text(encoding="utf-8"))
    assert custom_data == {"custom_total": 1}
    assert manifest["calculators"] == ["custom_summary.json"]


def test_default_export_dir_uses_gitignored_local_exports() -> None:
    """Default export directory resides under .local/exports/corpus_bundle_<YYYYMMDD>."""
    path = default_export_dir()
    assert path.parts[:2] == (".local", "exports")
    assert path.name.startswith("corpus_bundle_")
