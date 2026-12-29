"""Minimal stdlib 3-command CLI for ed-harness (capture, export, replay)."""

from __future__ import annotations

import argparse
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from ed_harness.adapters.driven.composite_sink import CompositeSinkAdapter
from ed_harness.adapters.driven.jsonl_sink import JsonlSinkAdapter
from ed_harness.adapters.driven.otlp_sink import OtlpSinkAdapter
from ed_harness.adapters.driven.sqlite_sink import SqliteSinkAdapter
from ed_harness.adapters.driving.ed_telemetry_ingress import (
    EdTelemetryHttpIngressAdapter,
    stream_telemetry_sse,
)
from ed_harness.adapters.driving.jsonl_replay_ingress import JsonlReplayIngressAdapter
from ed_harness.bootstrap.supervisor import create_capture_pipeline, export_corpus_bundle
from ed_harness.core.ports.driven.sink_port import DataSinkPort


def _build_composite_sink(
    *,
    jsonl_out: str | None,
    sqlite_out: str | None,
    otlp_endpoint: str | None,
) -> CompositeSinkAdapter:
    domain_sinks: list[DataSinkPort[Any]] = []
    obs_sinks: list[DataSinkPort[Any]] = []

    if jsonl_out:
        j_sink = JsonlSinkAdapter(Path(jsonl_out))
        domain_sinks.append(j_sink)
        obs_sinks.append(j_sink)
    if sqlite_out:
        domain_sinks.append(SqliteSinkAdapter(Path(sqlite_out)))
    if otlp_endpoint:
        obs_sinks.append(OtlpSinkAdapter(endpoint=otlp_endpoint))

    if not domain_sinks and not obs_sinks:
        raise ValueError("At least one sink (--out, --sqlite, or --otlp) is required.")

    return CompositeSinkAdapter(domain_sinks=domain_sinks, observability_sinks=obs_sinks)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ed-harness",
        description="Hexagonal telemetry capture, export, and offline replay CLI.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # 1. capture
    cap = sub.add_parser("capture", help="Capture live ed-telemetry events into configured sinks.")
    cap.add_argument(
        "--url",
        default=os.environ.get("ED_TELEMETRY_URL", "http://localhost:8080"),
        help="ed-telemetry base URL (default: ED_TELEMETRY_URL or http://localhost:8080).",
    )
    cap.add_argument(
        "--api-key",
        default=os.environ.get("ED_TELEMETRY_API_KEY"),
        help="Optional API key (default: ED_TELEMETRY_API_KEY).",
    )
    cap.add_argument("--out", help="Append-only JSONL output path.")
    cap.add_argument("--sqlite", help="SQLite domain staging .db path.")
    cap.add_argument("--otlp", help="OTLP gRPC endpoint for observability metrics.")
    cap.add_argument("--max-events", type=int, default=100, help="Maximum events to capture.")

    # 2. export
    exp = sub.add_parser("export", help="Export a Stage 2 portable corpus bundle.")
    exp.add_argument("--source-dir", required=True, help="Directory with .jsonl/.db captures.")
    exp.add_argument("--out", help="Target bundle directory (default: .local/exports/...).")
    exp.add_argument(
        "--compress", action="store_true", help="Write gzipped facsimiles (.jsonl.gz)."
    )

    # 3. replay
    rpl = sub.add_parser("replay", help="Replay a saved .jsonl/.jsonl.gz file into sinks.")
    rpl.add_argument("--file", required=True, help="Input .jsonl or .jsonl.gz capture file.")
    rpl.add_argument("--out", help="Append-only JSONL output path.")
    rpl.add_argument("--sqlite", help="SQLite domain staging .db path.")
    rpl.add_argument("--otlp", help="OTLP gRPC endpoint for observability metrics.")
    rpl.add_argument("--max-events", type=int, default=None, help="Optional event cap.")
    rpl.add_argument(
        "--speed",
        type=float,
        default=None,
        help="Playback speed multiplier (1.0=real-time, >0=scaled, omitted=max speed).",
    )
    rpl.add_argument(
        "--max-gap",
        type=float,
        default=None,
        help="Optional max sleep gap in seconds when --speed is set.",
    )

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for capture, export, and replay."""
    parser = _build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.command == "export":
        bundle_path = export_corpus_bundle(
            args.source_dir,
            args.out,
            compress=bool(args.compress),
        )
        print(str(bundle_path))
        return 0

    try:
        sink = _build_composite_sink(
            jsonl_out=args.out,
            sqlite_out=args.sqlite,
            otlp_endpoint=args.otlp,
        )
    except ValueError as exc:
        parser.error(str(exc))

    if args.command == "capture":
        base_url = str(args.url).rstrip("/")
        api_key = args.api_key
        ingress: Any = EdTelemetryHttpIngressAdapter(
            lambda: stream_telemetry_sse(base_url, api_key=api_key)
        )
    else:
        try:
            ingress = JsonlReplayIngressAdapter(
                Path(args.file),
                speed=args.speed,
                max_gap_s=args.max_gap,
            )
        except ValueError as exc:
            parser.error(str(exc))

    count = create_capture_pipeline(
        ingress=ingress,
        sink=sink,
        max_events=args.max_events,
        install_signal_handlers=True,
    ).start()
    print(f"processed={count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
