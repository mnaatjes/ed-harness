"""Pure, zero-I/O stream capture and routing use case."""

from __future__ import annotations

from ed_harness.core.ports.driven.sink_port import DataSinkPort
from ed_harness.core.ports.driving.ingress_port import IngressPort


class ExecuteStreamCaptureUseCase[T]:
    """Routes normalized envelopes from an IngressPort to a DataSinkPort."""

    def __init__(self, ingress: IngressPort[T], sink: DataSinkPort[T]) -> None:
        self._ingress = ingress
        self._sink = sink

    async def run(self, *, max_events: int | None = None) -> int:
        """Stream envelopes from ingress into sink, returning count written."""
        count = 0
        try:
            async for envelope in self._ingress.stream():
                self._sink.write(envelope)
                count += 1
                if max_events is not None and count >= max_events:
                    break
        finally:
            self._sink.flush()
            self._sink.close()
            await self._ingress.close()
        return count
