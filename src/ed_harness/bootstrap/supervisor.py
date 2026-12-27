"""Composition root lifecycle supervisor stub for ed-harness."""

from __future__ import annotations


class HarnessSupervisor:
    """Lifecycle supervisor stub wiring IngressPort and DataSinkPort (deferred)."""

    def start(self) -> None:
        raise NotImplementedError("HarnessSupervisor is scaffold-only.")
