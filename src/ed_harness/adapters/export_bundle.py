"""Stage 2 offline bundle exporter stub implementing BundleExportPort."""

from __future__ import annotations

from pathlib import Path


class CorpusBundleExporter:
    """Scaffold stub for RFC 0015 portable corpus bundle export."""

    def __init__(self, source_dir: Path) -> None:
        self._source_dir = source_dir

    def export(self, output_dir: str) -> str:
        raise NotImplementedError("CorpusBundleExporter is scaffold-only.")
