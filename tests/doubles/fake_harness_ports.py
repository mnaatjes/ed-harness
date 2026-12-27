"""In-memory test doubles for ed-harness driven ports (HEXA-TRUTH-27)."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ed_harness.core.domain.envelope import HarnessEnvelope
from ed_harness.core.ports.driven.calculator_port import BundleCalculatorPort
from ed_harness.core.ports.driven.export_port import BundleExportPort
from ed_harness.core.ports.driven.sink_port import DataSinkPort


class FakeDataSinkAdapter(DataSinkPort[Any]):
    """In-memory test double for DataSinkPort."""

    def __init__(self) -> None:
        self.written: list[HarnessEnvelope[Any]] = []
        self.flushed = False
        self.closed = False

    def write(self, envelope: HarnessEnvelope[Any]) -> None:
        self.written.append(envelope)

    def flush(self) -> None:
        self.flushed = True

    def close(self) -> None:
        self.closed = True


class FakeBundleExportAdapter(BundleExportPort):
    """In-memory test double for BundleExportPort."""

    def __init__(self) -> None:
        self.exported_dirs: list[str] = []

    def export(self, output_dir: str) -> str:
        self.exported_dirs.append(output_dir)
        return output_dir


class FakeBundleCalculatorAdapter(BundleCalculatorPort):
    """In-memory test double for BundleCalculatorPort."""

    artifact_name: str = "fake_artifact.json"

    def compute(self, envelopes: Iterable[HarnessEnvelope[Any]]) -> dict[str, Any]:
        return {"count": sum(1 for _ in envelopes)}
