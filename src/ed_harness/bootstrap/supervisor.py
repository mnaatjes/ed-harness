"""Composition root facade, factory helpers, and lifecycle supervisor (ADR 0008)."""

from __future__ import annotations

import asyncio
import contextlib
import signal
from collections.abc import Sequence
from pathlib import Path
from typing import TypeVar

from ed_harness.adapters.export_bundle import CorpusBundleExporter, default_export_dir
from ed_harness.core.ports.driven.calculator_port import BundleCalculatorPort
from ed_harness.core.ports.driven.sink_port import DataSinkPort
from ed_harness.core.ports.driving.ingress_port import IngressPort
from ed_harness.core.use_cases.capture_stream import ExecuteStreamCaptureUseCase

T = TypeVar("T")


class HarnessSupervisor[T]:
    """Thin async lifecycle wrapper for ExecuteStreamCaptureUseCase (no subprocesses)."""

    def __init__(
        self,
        ingress: IngressPort[T],
        sink: DataSinkPort[T],
        *,
        max_events: int | None = None,
        install_signal_handlers: bool = False,
    ) -> None:
        self._ingress = ingress
        self._sink = sink
        self._max_events = max_events
        self._install_signal_handlers = install_signal_handlers
        self._use_case = ExecuteStreamCaptureUseCase(ingress=ingress, sink=sink)

    async def run_async(self) -> int:
        """Run the capture pipeline asynchronously with optional SIGINT/SIGTERM handling."""
        task = asyncio.current_task()
        loop = asyncio.get_running_loop()
        registered: list[signal.Signals] = []

        if self._install_signal_handlers and task is not None:
            for sig in (signal.SIGINT, signal.SIGTERM):
                with contextlib.suppress(NotImplementedError, ValueError):
                    loop.add_signal_handler(sig, task.cancel)
                    registered.append(sig)
        try:
            return await self._use_case.run(max_events=self._max_events)
        except asyncio.CancelledError:
            return 0
        finally:
            for sig in registered:
                with contextlib.suppress(NotImplementedError, ValueError):
                    loop.remove_signal_handler(sig)

    def start(self) -> int:
        """Run the capture pipeline synchronously via asyncio.run()."""
        return asyncio.run(self.run_async())


def create_capture_pipeline[U](
    ingress: IngressPort[U],
    sink: DataSinkPort[U],
    *,
    max_events: int | None = None,
    install_signal_handlers: bool = False,
) -> HarnessSupervisor[U]:
    """Wire an IngressPort to a DataSinkPort and return a runnable HarnessSupervisor."""
    return HarnessSupervisor(
        ingress=ingress,
        sink=sink,
        max_events=max_events,
        install_signal_handlers=install_signal_handlers,
    )


def export_corpus_bundle(
    source_dir: str | Path,
    output_dir: str | Path | None = None,
    *,
    compress: bool = False,
    calculators: Sequence[BundleCalculatorPort] | None = None,
) -> Path:
    """Run Stage 2 CorpusBundleExporter against source_dir and return the bundle Path."""
    target = Path(output_dir) if output_dir is not None else default_export_dir()
    exporter = CorpusBundleExporter(
        Path(source_dir),
        calculators=calculators,
        compress=compress,
    )
    return Path(exporter.export(str(target)))
