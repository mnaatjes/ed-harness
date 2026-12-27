"""Driven port contract for Stage 2 offline portable corpus bundle export."""

from __future__ import annotations

from typing import Protocol

from ed_harness.core.ports.base import DrivenPort


class BundleExportPort(DrivenPort, Protocol):
    """Exports redacted, deduplicated portable bundles from persisted stores."""

    def export(self, output_dir: str) -> str:
        """Build a portable corpus bundle under output_dir and return the bundle path."""
        ...
