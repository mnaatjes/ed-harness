"""Driving ingress adapter stub for offline JSONL Test & Replay."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from ed_harness.core.domain.envelope import HarnessEnvelope


class JsonlReplayIngressAdapter:
    """Scaffold stub for offline JSONL replay implementing IngressPort."""

    def __init__(self, source_path: Path) -> None:
        self._source_path = source_path

    def stream(self) -> AsyncIterator[HarnessEnvelope[Any]]:
        raise NotImplementedError("JsonlReplayIngressAdapter is scaffold-only.")

    async def close(self) -> None:
        return None
