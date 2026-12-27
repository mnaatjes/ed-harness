"""Stage 2 offline corpus bundle exporter implementing BundleExportPort."""

from __future__ import annotations

import gzip
import hashlib
import importlib.metadata
import json
import re
import sqlite3
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from ed_harness.core.calculators.builtin import (
    FrequencyCalculator,
    PropertyInventoryCalculator,
)
from ed_harness.core.domain.envelope import DataCategory, HarnessEnvelope
from ed_harness.core.ports.driven.calculator_port import BundleCalculatorPort

_SECRET_KEY_RE = re.compile(r"(api[_-]?key|token|secret|password)", re.IGNORECASE)
_LOCAL_URL_RE = re.compile(r"https?://[^/\s'\"]+")
_HOME_PATH_RE = re.compile(r"/home/[^/\s'\"]+")


def default_export_dir(base_dir: Path | None = None) -> Path:
    """Return the default gitignored .local/exports/corpus_bundle_<YYYYMMDD> path."""
    root = base_dir if base_dir is not None else Path(".local/exports")
    stamp = datetime.now(tz=UTC).strftime("%Y%m%d")
    return root / f"corpus_bundle_{stamp}"


def _redact_value(val: Any) -> Any:
    if isinstance(val, dict):
        cleaned: dict[str, Any] = {}
        for k, v in val.items():
            if _SECRET_KEY_RE.search(str(k)):
                cleaned[k] = "[REDACTED]"
            else:
                cleaned[k] = _redact_value(v)
        return cleaned
    if isinstance(val, list):
        return [_redact_value(item) for item in val]
    if isinstance(val, str):
        masked = _LOCAL_URL_RE.sub("http://[REDACTED_HOST]", val)
        masked = _HOME_PATH_RE.sub("/home/[REDACTED_USER]", masked)
        return masked
    return val


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


class CorpusBundleExporter:
    """Stage 2 read-only, deterministic, redacted portable corpus bundle exporter."""

    def __init__(
        self,
        source_dir: Path,
        *,
        calculators: Sequence[BundleCalculatorPort] | None = None,
        compress: bool = False,
    ) -> None:
        self._source_dir = source_dir
        self._calculators: list[BundleCalculatorPort] = (
            list(calculators)
            if calculators is not None
            else [FrequencyCalculator(), PropertyInventoryCalculator()]
        )
        self._compress = compress

    def _read_jsonl_file(self, path: Path) -> list[HarnessEnvelope[Any]]:
        items: list[HarnessEnvelope[Any]] = []
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rt", encoding="utf-8") as handle:
            for line in handle:
                stripped = line.strip()
                if not stripped:
                    continue
                rec = json.loads(stripped)
                items.append(
                    HarnessEnvelope(
                        category=cast(DataCategory, rec["category"]),
                        topic=str(rec["topic"]),
                        timestamp_ns=int(rec["timestamp_ns"]),
                        source=str(rec["source"]),
                        payload=_redact_value(rec["payload"]),
                    )
                )
        return items

    def _read_sqlite_file(self, path: Path) -> list[HarnessEnvelope[Any]]:
        items: list[HarnessEnvelope[Any]] = []
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            rows = conn.execute(
                "SELECT category, topic, timestamp_ns, source, payload_json "
                "FROM harness_envelopes ORDER BY id"
            ).fetchall()
        finally:
            conn.close()
        for category, topic, ts_ns, source, payload_json in rows:
            items.append(
                HarnessEnvelope(
                    category=cast(DataCategory, category),
                    topic=str(topic),
                    timestamp_ns=int(ts_ns),
                    source=str(source),
                    payload=_redact_value(json.loads(payload_json)),
                )
            )
        return items

    def _load_all_envelopes(self) -> list[HarnessEnvelope[Any]]:
        envelopes: list[HarnessEnvelope[Any]] = []
        for path in sorted(self._source_dir.rglob("*")):
            if not path.is_file():
                continue
            if path.suffix == ".jsonl" or path.name.endswith(".jsonl.gz"):
                envelopes.extend(self._read_jsonl_file(path))
            elif path.suffix == ".db":
                envelopes.extend(self._read_sqlite_file(path))
        envelopes.sort(key=lambda e: (e.timestamp_ns, e.category, e.topic, e.source))
        return envelopes

    def export(self, output_dir: str) -> str:
        """Build a deterministic, redacted portable corpus bundle under output_dir."""
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        facsimiles_dir = out_path / "facsimiles"
        facsimiles_dir.mkdir(parents=True, exist_ok=True)

        envelopes = self._load_all_envelopes()
        written_files: list[Path] = []

        # 1. Run pluggable calculators
        for calc in self._calculators:
            artifact_data = calc.compute(envelopes)
            artifact_path = out_path / calc.artifact_name
            artifact_path.write_text(
                json.dumps(artifact_data, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            written_files.append(artifact_path)

        # 2. Deduplicate and write facsimiles/<topic>.jsonl(.gz)
        deduped: dict[str, list[HarnessEnvelope[Any]]] = defaultdict(list)
        seen_hashes: dict[str, set[str]] = defaultdict(set)
        for env in envelopes:
            payload_hash = hashlib.sha256(
                json.dumps(env.payload, sort_keys=True).encode("utf-8")
            ).hexdigest()
            if payload_hash not in seen_hashes[env.topic]:
                seen_hashes[env.topic].add(payload_hash)
                deduped[env.topic].append(env)

        for topic in sorted(deduped):
            safe_topic = re.sub(r"[^A-Za-z0-9_.-]+", "_", topic)
            ext = ".jsonl.gz" if self._compress else ".jsonl"
            fac_path = facsimiles_dir / f"{safe_topic}{ext}"
            opener = gzip.open if self._compress else open
            with opener(fac_path, "wt", encoding="utf-8") as handle:
                for env in deduped[topic]:
                    line_obj = {
                        "category": env.category,
                        "topic": env.topic,
                        "timestamp_ns": env.timestamp_ns,
                        "source": env.source,
                        "payload": env.payload,
                    }
                    handle.write(json.dumps(line_obj, sort_keys=True) + "\n")
            written_files.append(fac_path)

        # 3. Write self-describing manifest.json with SHA-256 checksums
        try:
            pkg_version = importlib.metadata.version("ed-harness")
        except importlib.metadata.PackageNotFoundError:
            pkg_version = "0.1.0"

        checksums = {
            str(p.relative_to(out_path)): _sha256_file(p)
            for p in sorted(written_files, key=lambda item: str(item.relative_to(out_path)))
        }
        manifest = {
            "ed_harness_version": pkg_version,
            "total_input_envelopes": len(envelopes),
            "total_deduped_facsimiles": sum(len(v) for v in deduped.values()),
            "calculators": [c.artifact_name for c in self._calculators],
            "compressed": self._compress,
            "checksums": checksums,
        }
        manifest_path = out_path / "manifest.json"
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        return str(out_path)
