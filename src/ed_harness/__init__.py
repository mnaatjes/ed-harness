"""Hexagonal event-stream collector, sink router, corpus exporter, and replay harness."""

from __future__ import annotations

from ed_harness.adapters.driven.analyzer_sink import AnalyzerSinkAdapter
from ed_harness.adapters.driving.jsonl_replay_ingress import iter_envelopes
from ed_harness.bootstrap.supervisor import (
    HarnessSupervisor,
    MultiHarnessSupervisor,
    create_capture_pipeline,
    create_composite_sink,
    create_multi_capture_pipeline,
    export_corpus_bundle,
    open_replay,
)
from ed_harness.core.domain.envelope import (
    AnalyzerOutput,
    DataCategory,
    HarnessEnvelope,
    RawPayload,
)
from ed_harness.core.domain.metrics import MetricRecord
from ed_harness.core.ports.driven.analyzer_port import EnvelopeAnalyzerPort
from ed_harness.core.ports.driven.calculator_port import BundleCalculatorPort
from ed_harness.core.ports.driven.export_port import BundleExportPort
from ed_harness.core.ports.driven.sink_port import DataSinkPort
from ed_harness.core.ports.driving.ingress_port import IngressPort
from ed_harness.core.use_cases.capture_stream import ExecuteStreamCaptureUseCase

__version__ = "0.8.0"

__all__ = [
    "AnalyzerOutput",
    "AnalyzerSinkAdapter",
    "BundleCalculatorPort",
    "BundleExportPort",
    "DataCategory",
    "DataSinkPort",
    "EnvelopeAnalyzerPort",
    "ExecuteStreamCaptureUseCase",
    "HarnessEnvelope",
    "HarnessSupervisor",
    "IngressPort",
    "MetricRecord",
    "MultiHarnessSupervisor",
    "RawPayload",
    "__version__",
    "create_capture_pipeline",
    "create_composite_sink",
    "create_multi_capture_pipeline",
    "export_corpus_bundle",
    "iter_envelopes",
    "open_replay",
]
