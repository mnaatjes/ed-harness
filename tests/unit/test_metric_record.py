"""Unit tests for native ed_harness.MetricRecord value object."""

from __future__ import annotations

import pytest

from ed_harness import MetricRecord
from ed_harness.core.ports.base import MetricRecordDTO


def test_metric_record_satisfies_dto_protocol() -> None:
    """MetricRecord implements MetricRecordDTO and preserves optional detail."""
    rec = MetricRecord(
        timestamp_ns=1_000,
        source="analyzer.event-counts",
        kind="counter",
        name="analyzer_event_total",
        value=42,
        detail={"topic": "FSDJump"},
    )
    assert isinstance(rec, MetricRecordDTO)
    assert rec.value == 42
    assert rec.detail == {"topic": "FSDJump"}


def test_metric_record_accepts_float_and_bool_scalars() -> None:
    """Scalar bool and float values are accepted."""
    b_rec = MetricRecord(timestamp_ns=0, source="s", kind="gauge", name="ok", value=True)
    f_rec = MetricRecord(timestamp_ns=1, source="s", kind="gauge", name="score", value=0.75)
    assert b_rec.value is True
    assert f_rec.value == 0.75


@pytest.mark.parametrize(
    ("kwargs", "exc_type"),
    [
        (
            {"timestamp_ns": -1, "source": "s", "kind": "k", "name": "n", "value": 1},
            ValueError,
        ),
        (
            {"timestamp_ns": True, "source": "s", "kind": "k", "name": "n", "value": 1},
            TypeError,
        ),
        (
            {"timestamp_ns": 1, "source": "", "kind": "k", "name": "n", "value": 1},
            ValueError,
        ),
        (
            {"timestamp_ns": 1, "source": "s", "kind": "k", "name": "n", "value": "bad"},
            TypeError,
        ),
        (
            {"timestamp_ns": 1, "source": "s", "kind": "k", "name": "n", "value": None},
            TypeError,
        ),
    ],
)
def test_metric_record_validation(kwargs: dict[str, object], exc_type: type[Exception]) -> None:
    """MetricRecord rejects invalid timestamps, empty strings, and non-scalar values."""
    with pytest.raises(exc_type):
        MetricRecord(**kwargs)  # type: ignore[arg-type]
