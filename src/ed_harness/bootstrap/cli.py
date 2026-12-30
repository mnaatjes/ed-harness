"""CLI entrypoint for ed-harness (capture, export, replay) compliant with RFC 0031."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import traceback
from collections.abc import Sequence
from datetime import UTC, datetime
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
from ed_harness.bootstrap.cli_ui import (
    OutputMode,
    create_console,
    kv_table,
    resolve_output_mode,
    section_rule,
    status_badge,
)
from ed_harness.bootstrap.supervisor import create_capture_pipeline, export_corpus_bundle
from ed_harness.core.ports.driven.sink_port import DataSinkPort

_ROOT_EPILOG = """Examples:
  ed-harness capture --out .local/live.jsonl --max-events 100
  ed-harness replay --file .local/live.jsonl --sqlite .local/replay.db
  ed-harness export --source-dir .local/captures --compress

Docs & Support:
  Reference: docs/reference/cli_and_facade_api.md
  Issues:    https://github.com/mnaatjes/ed-harness/issues"""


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


def _build_parser() -> tuple[argparse.ArgumentParser, dict[str, argparse.ArgumentParser]]:
    global_parent = argparse.ArgumentParser(add_help=False)
    global_parent.add_argument(
        "--json", action="store_true", help="Emit machine-readable JSON output"
    )
    global_parent.add_argument(
        "--plain", action="store_true", help="Emit unstyled line-oriented text"
    )
    global_parent.add_argument(
        "-q", "--quiet", action="store_true", help="Suppress non-essential output"
    )
    global_parent.add_argument(
        "-v", "--verbose", action="store_true", help="Show developer diagnostics"
    )
    global_parent.add_argument("--no-color", action="store_true", help="Disable ANSI color output")

    parser = argparse.ArgumentParser(
        prog="ed-harness",
        parents=[global_parent],
        description="Hexagonal telemetry capture, export, and offline replay CLI.",
        epilog=_ROOT_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    try:
        pkg_version = importlib.metadata.version("ed-harness")
    except importlib.metadata.PackageNotFoundError:
        pkg_version = "unknown"
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"ed-harness {pkg_version}",
        help="Show package version and exit",
    )
    sub = parser.add_subparsers(dest="command", required=False)

    # 1. capture
    cap = sub.add_parser(
        "capture",
        parents=[global_parent],
        help="Capture live ed-telemetry events into configured sinks.",
        epilog="Examples:\n  ed-harness capture --out .local/live.jsonl --max-events 100",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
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
    exp = sub.add_parser(
        "export",
        parents=[global_parent],
        help="Export a Stage 2 portable corpus bundle.",
        epilog="Examples:\n  ed-harness export --source-dir .local/captures --compress",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    exp.add_argument("--source-dir", required=True, help="Directory with .jsonl/.db captures.")
    exp.add_argument("--out", help="Target bundle directory (default: .local/exports/...).")
    exp.add_argument(
        "--compress", action="store_true", help="Write gzipped facsimiles (.jsonl.gz)."
    )

    # 3. replay
    rpl = sub.add_parser(
        "replay",
        parents=[global_parent],
        help="Replay a saved .jsonl/.jsonl.gz file into sinks.",
        epilog="Examples:\n  ed-harness replay --file .local/live.jsonl --sqlite .local/replay.db",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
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

    # 4. help
    hlp = sub.add_parser(
        "help",
        parents=[global_parent],
        help="Show help for ed-harness or a specific subcommand.",
        epilog="Examples:\n  ed-harness help\n  ed-harness help replay",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    hlp.add_argument("topic", nargs="?", help="Subcommand name to show help for.")

    subparsers: dict[str, argparse.ArgumentParser] = {
        "capture": cap,
        "export": exp,
        "replay": rpl,
        "help": hlp,
    }
    return parser, subparsers


def _write_error_log(exc: Exception) -> Path:
    """Persist unexpected traceback to .local/logs/ and return path."""
    log_dir = Path(".local/logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    log_path = log_dir / f"ed_harness_error_{ts}.log"
    log_path.write_text(traceback.format_exc(), encoding="utf-8")
    return log_path


def _emit_result(
    mode: OutputMode,
    console: Any,
    payload: dict[str, Any],
    plain_line: str,
    title: str,
    rows: list[tuple[str, str]],
) -> None:
    if mode == OutputMode.JSON:
        print(json.dumps(payload, indent=2))
    elif mode == OutputMode.PLAIN:
        print(plain_line)
    elif mode != OutputMode.QUIET:
        console.print(section_rule(title))
        console.print(kv_table(rows))
        console.print(status_badge("ok", plain_line))


def _dispatch(
    args: argparse.Namespace,
    parser: argparse.ArgumentParser,
    subparsers: dict[str, argparse.ArgumentParser],
    mode: OutputMode,
    console: Any,
) -> int:
    if args.command is None:
        if mode == OutputMode.JSON:
            print(json.dumps({"command": None, "status": "ok", "subcommands": list(subparsers)}))
        elif mode != OutputMode.QUIET:
            console.print(
                "ed-harness: Hexagonal telemetry capture, export, and offline replay CLI."
            )
            console.print(_ROOT_EPILOG)
            console.print("Run 'ed-harness --help' for all options.")
        return 0

    if args.command == "help":
        topic = args.topic
        if topic is None:
            parser.print_help()
            return 0
        target = subparsers.get(topic)
        if target is None:
            parser.error(f"Unknown help topic: {topic}")
        target.print_help()
        return 0

    if args.command == "export":
        bundle_path = export_corpus_bundle(
            args.source_dir,
            args.out,
            compress=bool(args.compress),
        )
        _emit_result(
            mode,
            console,
            {"command": "export", "bundle_path": str(bundle_path)},
            str(bundle_path),
            "Export Complete",
            [("Bundle", str(bundle_path))],
        )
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
    _emit_result(
        mode,
        console,
        {"command": args.command, "processed": count},
        f"processed={count}",
        f"{args.command.capitalize()} Complete",
        [("Processed", str(count))],
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for capture, export, and replay."""
    parser, subparsers = _build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    mode = resolve_output_mode(
        json_flag=bool(args.json),
        plain_flag=bool(args.plain),
        quiet_flag=bool(args.quiet),
    )
    console = create_console(no_color=bool(args.no_color))
    err_console = create_console(no_color=bool(args.no_color), stderr=True)

    try:
        return _dispatch(args, parser, subparsers, mode, console)
    except KeyboardInterrupt:
        err_console.print(status_badge("warn", "Interrupted."))
        return 130
    except (FileNotFoundError, RuntimeError, OSError, ValueError) as exc:
        err_console.print(status_badge("err", str(exc)))
        if args.verbose:
            err_console.print_exception()
        return 1
    except Exception as exc:
        log_path = _write_error_log(exc)
        err_console.print(status_badge("err", f"Unexpected failure ({type(exc).__name__}: {exc})."))
        err_console.print(f"Debug traceback saved to: {log_path}")
        err_console.print("Report issues at: https://github.com/mnaatjes/ed-harness/issues")
        if args.verbose:
            err_console.print_exception()
        return 1


def main_mcp() -> None:
    """Run the ed-harness read-only MCP server over stdio."""
    from ed_harness.adapters.driving.mcp_server import create_mcp_server

    server = create_mcp_server()
    server.run(transport="stdio")


if __name__ == "__main__":
    raise SystemExit(main())
