"""Driven port contract for pluggable Stage 2 bundle calculators."""

from __future__ import annotations

from typing import Any, Iterable, Protocol  # noqa: UP035

from ed_harness.core.domain.envelope import HarnessEnvelope
from ed_harness.core.ports.base import DrivenPort


class BundleCalculatorPort(DrivenPort, Protocol):
    """Pure, zero-I/O calculator producing a JSON artifact for a corpus bundle."""

    @property
    def artifact_name(self) -> str:
        """Filename of the JSON artifact (e.g., 'frequencies.json')."""
        ...

    def compute(self, envelopes: Iterable[HarnessEnvelope[Any]]) -> dict[str, Any]:
        """Compute summary metrics over normalized envelopes."""
        ...
