"""Composition root exports for ed-harness."""

from __future__ import annotations

from ed_harness.bootstrap.cli import main
from ed_harness.bootstrap.supervisor import (
    HarnessSupervisor,
    create_capture_pipeline,
    export_corpus_bundle,
)

__all__ = [
    "HarnessSupervisor",
    "create_capture_pipeline",
    "export_corpus_bundle",
    "main",
]
