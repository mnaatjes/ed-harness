"""Composition root facade, factory helpers, and lifecycle supervisor (ADR 0008)."""

from __future__ import annotations

import asyncio
import contextlib
import signal
from collections.abc import Sequence
from pathlib import Path
from typing import Any, TypeVar

from ed_harness.adapters.driven.composite_sink import CompositeSinkAdapter
from ed_harness.adapters.driving.jsonl_replay_ingress import JsonlReplayIngressAdapter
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


class MultiHarnessSupervisor:
    """Concurrent fault-isolated multi-ingress supervisor sharing one DataSinkPort."""

    def __init__(
        self,
        ingresses: Sequence[IngressPort[Any]],
        sink: DataSinkPort[Any],
        *,
        max_events_per_ingress: int | None = None,
    ) -> None:
        self._ingresses = list(ingresses)
        self._sink = sink
        self._max_events_per_ingress = max_events_per_ingress

    async def _run_one(self, ingress: IngressPort[Any]) -> int:
        count = 0
        try:
            async for envelope in ingress.stream():
                self._sink.write(envelope)
                count += 1
                if (
                    self._max_events_per_ingress is not None
                    and count >= self._max_events_per_ingress
                ):
                    break
        finally:
            await ingress.close()
        return count

    async def run_async(self) -> int:
        """Run all ingresses concurrently, isolating per-ingress exceptions, then flush/close."""
        tasks = [asyncio.create_task(self._run_one(ing)) for ing in self._ingresses]
        try:
            results = await asyncio.gather(*tasks, return_exceptions=True)
        except asyncio.CancelledError:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            raise
        finally:
            self._sink.flush()
            self._sink.close()

        return sum(res for res in results if isinstance(res, int))

    def start(self) -> int:
        """Run the multi-ingress pipeline synchronously via asyncio.run()."""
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


def create_multi_capture_pipeline(
    ingresses: Sequence[IngressPort[Any]],
    sink: DataSinkPort[Any],
    *,
    max_events_per_ingress: int | None = None,
) -> MultiHarnessSupervisor:
    """Wire multiple IngressPorts to a shared DataSinkPort with fault isolation."""
    return MultiHarnessSupervisor(
        ingresses=ingresses,
        sink=sink,
        max_events_per_ingress=max_events_per_ingress,
    )


def create_composite_sink(
    sinks: Sequence[DataSinkPort[Any]] = (),
    *,
    domain_sinks: Sequence[DataSinkPort[Any]] = (),
    observability_sinks: Sequence[DataSinkPort[Any]] = (),
) -> CompositeSinkAdapter:
    """Create a category-aware, fault-isolated CompositeSinkAdapter."""
    return CompositeSinkAdapter(
        sinks=sinks,
        domain_sinks=domain_sinks,
        observability_sinks=observability_sinks,
    )


def open_replay(
    source_path: str | Path,
    *,
    speed: float | None = None,
    max_gap_s: float | None = None,
) -> JsonlReplayIngressAdapter:
    """Open a .jsonl or .jsonl.gz capture file as a read-only JsonlReplayIngressAdapter."""
    return JsonlReplayIngressAdapter(Path(source_path), speed=speed, max_gap_s=max_gap_s)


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
