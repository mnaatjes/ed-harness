"""Driven composite sink adapter stub for fault-isolated fan-out."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from ed_harness.core.domain.envelope import HarnessEnvelope
from ed_harness.core.ports.driven.sink_port import DataSinkPort


class CompositeSinkAdapter:
    """Scaffold stub for fault-isolated fan-out across multiple DataSinkPort adapters."""

    def __init__(self, sinks: Sequence[DataSinkPort[Any]]) -> None:
        self._sinks = list(sinks)

    def write(self, envelope: HarnessEnvelope[Any]) -> None:
        raise NotImplementedError("CompositeSinkAdapter is scaffold-only.")

    def flush(self) -> None:
        return None

    def close(self) -> None:
        return None
