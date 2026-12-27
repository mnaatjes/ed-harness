"""Driven sink adapter stub for append-only JSONL persistence."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ed_harness.core.domain.envelope import HarnessEnvelope


class JsonlSinkAdapter:
    """Scaffold stub for append-only JSONL persistence implementing DataSinkPort."""

    def __init__(self, target_path: Path) -> None:
        self._target_path = target_path

    def write(self, envelope: HarnessEnvelope[Any]) -> None:
        raise NotImplementedError("JsonlSinkAdapter is scaffold-only.")

    def flush(self) -> None:
        return None

    def close(self) -> None:
        return None
