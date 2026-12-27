"""Root marker protocols for Hexagonal Architecture ports."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from ed_harness.core.domain.envelope import HarnessEnvelope, RawPayload


@runtime_checkable
class Port(Protocol):
    """Universal root marker protocol for all hexagonal boundary ports."""


@runtime_checkable
class DrivingPort(Port, Protocol):
    """Inbound / Primary port protocol implemented by use cases or core services."""


@runtime_checkable
class DrivenPort(Port, Protocol):
    """Outbound / Secondary port protocol implemented by external adapters."""


@runtime_checkable
class DataTransferObject(Protocol):
    """Universal marker protocol for immutable boundary Data Transfer Objects."""


@runtime_checkable
class HydratedModelDTO(Protocol):
    """Structural contract for hydrated ed-models / ed-event-client / ed-state-client payloads."""

    def model_dump(self) -> dict[str, Any]:
        """Serialize the hydrated model to a dictionary."""
        ...


@runtime_checkable
class DecisionDTO(Protocol):
    """Structural contract for ed-rules Decision outcome payloads."""

    @property
    def matched(self) -> bool:
        """Whether a rule matched."""
        ...


@runtime_checkable
class MetricRecordDTO(Protocol):
    """Structural contract for scalar-only ed-monitor / ed-probes MetricRecord payloads."""

    @property
    def timestamp_ns(self) -> int:
        """Monotonic or epoch nanosecond timestamp."""
        ...

    @property
    def source(self) -> str:
        """Originating component or probe."""
        ...

    @property
    def kind(self) -> str:
        """Metric kind."""
        ...

    @property
    def name(self) -> str:
        """Metric name."""
        ...

    @property
    def value(self) -> int | float | bool:
        """Scalar metric value."""
        ...


type RawTelemetryEnvelope = HarnessEnvelope[RawPayload]
type HydratedModelEnvelope = HarnessEnvelope[HydratedModelDTO]
type RuleOutcomeEnvelope = HarnessEnvelope[DecisionDTO]
type ObservabilityEnvelope = HarnessEnvelope[MetricRecordDTO]

type DomainEnvelope = RawTelemetryEnvelope | HydratedModelEnvelope | RuleOutcomeEnvelope
type AnyHarnessEnvelope = DomainEnvelope | ObservabilityEnvelope
