"""In-memory test double for EnvelopeAnalyzerPort (HEXA-TRUTH-27)."""

from __future__ import annotations

from typing import Any

from ed_harness.core.domain.envelope import AnalyzerOutput, DataCategory, HarnessEnvelope


class FakeEnvelopeAnalyzerAdapter:
    """In-memory test double implementing EnvelopeAnalyzerPort."""

    def __init__(
        self,
        *,
        name: str = "fake",
        categories: frozenset[DataCategory] = frozenset({"raw_telemetry"}),
    ) -> None:
        self._name = name
        self._categories = categories
        self.processed: list[HarnessEnvelope[Any]] = []
        self.flushed = 0

    @property
    def name(self) -> str:
        return self._name

    @property
    def categories(self) -> frozenset[DataCategory]:
        return self._categories

    def process(self, envelope: HarnessEnvelope[Any]) -> AnalyzerOutput:
        self.processed.append(envelope)
        return AnalyzerOutput(findings=[{"topic": envelope.topic}])

    def flush(self) -> AnalyzerOutput:
        self.flushed += 1
        return AnalyzerOutput()

    def summary(self) -> dict[str, Any]:
        return {"processed": len(self.processed), "flushed": self.flushed}
