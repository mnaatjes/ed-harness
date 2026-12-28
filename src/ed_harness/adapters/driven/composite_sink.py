"""Driven composite sink adapter for category-aware, fault-isolated fan-out."""

from __future__ import annotations

import logging
import time
from collections.abc import Sequence
from typing import Any

from ed_harness.core.domain.envelope import HarnessEnvelope
from ed_harness.core.ports.driven.sink_port import DataSinkPort

_LOGGER = logging.getLogger(__name__)


class CompositeSinkAdapter:
    """Category-aware, fault-isolated fan-out router implementing DataSinkPort."""

    def __init__(
        self,
        sinks: Sequence[DataSinkPort[Any]] = (),
        *,
        domain_sinks: Sequence[DataSinkPort[Any]] = (),
        observability_sinks: Sequence[DataSinkPort[Any]] = (),
    ) -> None:
        self._shared_sinks = list(sinks)
        self._domain_sinks = list(domain_sinks)
        self._observability_sinks = list(observability_sinks)
        self.errors: list[Exception] = []

    def _targets_for(self, envelope: HarnessEnvelope[Any]) -> list[DataSinkPort[Any]]:
        if envelope.category == "observability_metric":
            return [*self._shared_sinks, *self._observability_sinks]
        return [*self._shared_sinks, *self._domain_sinks]

    def _all_sinks(self) -> list[DataSinkPort[Any]]:
        seen: list[DataSinkPort[Any]] = []
        for sink in [*self._shared_sinks, *self._domain_sinks, *self._observability_sinks]:
            if sink not in seen:
                seen.append(sink)
        return seen

    def write(self, envelope: HarnessEnvelope[Any]) -> None:
        """Fan out envelope to matching sinks, isolating per-sink errors (INV-PORT-FAILSAFE-01)."""
        t0 = time.perf_counter()
        last_error: str | None = None
        for sink in self._targets_for(envelope):
            try:
                sink.write(envelope)
            except Exception as exc:  # noqa: BLE001
                last_error = type(exc).__name__
                self.errors.append(exc)
                _LOGGER.warning("Sink %s failed on write: %s", type(sink).__name__, exc)

        if envelope.category != "observability_metric":
            latency_ms = (time.perf_counter() - t0) * 1000.0
            for obs_sink in self._observability_sinks:
                recorder = getattr(obs_sink, "record_capture", None)
                if callable(recorder):
                    try:
                        recorder(
                            envelope.category,
                            envelope.topic,
                            latency_ms,
                            error_type=last_error,
                        )
                    except Exception as exc:  # noqa: BLE001
                        self.errors.append(exc)
                        _LOGGER.warning(
                            "Sink %s failed on record_capture: %s",
                            type(obs_sink).__name__,
                            exc,
                        )

    def flush(self) -> None:
        """Flush all configured sinks with fault isolation."""
        for sink in self._all_sinks():
            try:
                sink.flush()
            except Exception as exc:  # noqa: BLE001
                self.errors.append(exc)
                _LOGGER.warning("Sink %s failed on flush: %s", type(sink).__name__, exc)

    def close(self) -> None:
        """Close all configured sinks with fault isolation."""
        for sink in self._all_sinks():
            try:
                sink.close()
            except Exception as exc:  # noqa: BLE001
                self.errors.append(exc)
                _LOGGER.warning("Sink %s failed on close: %s", type(sink).__name__, exc)
