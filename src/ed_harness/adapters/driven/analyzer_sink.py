"""Driven sink adapter bridging EnvelopeAnalyzerPort into CompositeSinkAdapter (ADR 0012)."""

from __future__ import annotations

import json
import os
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TextIO

from ed_harness.core.domain.envelope import AnalyzerOutput, HarnessEnvelope
from ed_harness.core.ports.driven.analyzer_port import EnvelopeAnalyzerPort
from ed_harness.core.ports.driven.sink_port import DataSinkPort


class AnalyzerSinkAdapter:
    """Routes matching HarnessEnvelopes to EnvelopeAnalyzerPort instances (ROUTE_B)."""

    def __init__(
        self,
        analyzers: Sequence[EnvelopeAnalyzerPort],
        *,
        observability_sink: DataSinkPort[Any] | None = None,
        report_dir: Path | None = None,
        regime: str = "live",
        session_id: str | None = None,
        flush_interval_events: int = 100,
    ) -> None:
        self._analyzers = list(analyzers)
        self._observability_sink = observability_sink
        self._report_dir = report_dir
        self._regime = regime
        self._session_id = session_id or datetime.now(tz=UTC).strftime("%Y%m%d_%H%M%S")
        self._flush_interval_events = flush_interval_events
        self._events_since_flush = 0
        self._findings_handles: dict[str, TextIO] = {}
        self._closed = False

    def _findings_path(self, analyzer_name: str) -> Path:
        assert self._report_dir is not None
        return (
            self._report_dir / f"{self._regime}_{self._session_id}_{analyzer_name}_findings.jsonl"
        )

    def _snapshot_path(self, analyzer_name: str) -> Path:
        assert self._report_dir is not None
        return self._report_dir / f"{self._regime}_{self._session_id}_{analyzer_name}.json"

    def _get_findings_handle(self, analyzer_name: str) -> TextIO:
        handle = self._findings_handles.get(analyzer_name)
        if handle is None:
            path = self._findings_path(analyzer_name)
            path.parent.mkdir(parents=True, exist_ok=True)
            handle = path.open("a", encoding="utf-8")
            self._findings_handles[analyzer_name] = handle
        return handle

    def _emit_output(
        self,
        analyzer: EnvelopeAnalyzerPort,
        output: AnalyzerOutput,
        *,
        timestamp_ns: int,
    ) -> None:
        if self._observability_sink is not None:
            for metric in output.metrics:
                metric_env = HarnessEnvelope(
                    category="observability_metric",
                    topic=f"analyzer.{analyzer.name}",
                    timestamp_ns=timestamp_ns,
                    source=f"analyzer.{analyzer.name}",
                    payload=metric,
                )
                self._observability_sink.write(metric_env)

        if self._report_dir is not None and output.findings:
            handle = self._get_findings_handle(analyzer.name)
            for finding in output.findings:
                handle.write(json.dumps(finding, sort_keys=True) + "\n")

    def write(self, envelope: HarnessEnvelope[Any]) -> None:
        """Process envelope through matching analyzers and emit real-time metrics/findings."""
        if self._closed:
            return
        for analyzer in self._analyzers:
            if envelope.category not in analyzer.categories:
                continue
            output = analyzer.process(envelope)
            self._emit_output(analyzer, output, timestamp_ns=envelope.timestamp_ns)

        self._events_since_flush += 1
        if (
            self._flush_interval_events > 0
            and self._events_since_flush >= self._flush_interval_events
        ):
            self.flush()

    def flush(self) -> None:
        """Drain pending outputs, flush findings streams, and write atomic summary snapshots."""
        if self._closed:
            return
        self._events_since_flush = 0
        for analyzer in self._analyzers:
            output = analyzer.flush()
            self._emit_output(analyzer, output, timestamp_ns=0)

        for handle in self._findings_handles.values():
            handle.flush()

        if self._report_dir is not None:
            self._report_dir.mkdir(parents=True, exist_ok=True)
            for analyzer in self._analyzers:
                snap_path = self._snapshot_path(analyzer.name)
                tmp_path = snap_path.with_suffix(".json.tmp")
                tmp_path.write_text(
                    json.dumps(analyzer.summary(), indent=2, sort_keys=True) + "\n",
                    encoding="utf-8",
                )
                os.replace(tmp_path, snap_path)

        if self._observability_sink is not None:
            self._observability_sink.flush()

    def close(self) -> None:
        """Flush final state and close findings file handles idempotently."""
        if self._closed:
            return
        self.flush()
        self._closed = True
        for handle in self._findings_handles.values():
            handle.close()
        self._findings_handles.clear()
