"""Read-only MCP driving adapter for ed-harness (RFC 0033 / MCP-01..MCP-11)."""

from __future__ import annotations

import importlib.metadata
import logging
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any, cast

from mcp.server import MCPServer

from ed_harness.adapters.driving.jsonl_replay_ingress import iter_envelopes
from ed_harness.core.domain.envelope import DataCategory

DEFAULT_LIMIT = 20
MAX_LIMIT = 100
MAX_FIELD_CHARS = 2000

CAPABILITY_MANIFEST = {
    "IngressPort": "exposed:inspect_replay_corpus",
    "cli:replay": "exposed:inspect_replay_corpus",
    "cli:capture": "excluded:mutating_lifecycle",
    "cli:export": "excluded:mutating_lifecycle",
    "skill:run-live-smoke-tests": "excluded:mutating_lifecycle",
}


def _configure_stderr_logging() -> None:
    """Route all MCP adapter logging strictly to stderr (MCP-03)."""
    handler = logging.StreamHandler(sys.stderr)
    logging.getLogger("ed_harness.mcp").handlers = [handler]


def _clamp_limit(limit: int) -> int:
    if limit < 1:
        return 1
    return min(limit, MAX_LIMIT)


def _truncate_value(val: Any) -> tuple[Any, bool]:
    if isinstance(val, str) and len(val) > MAX_FIELD_CHARS:
        return val[:MAX_FIELD_CHARS] + "...[truncated]", True
    if isinstance(val, dict):
        truncated = False
        out: dict[str, Any] = {}
        for k, v in val.items():
            tv, was_t = _truncate_value(v)
            out[str(k)] = tv
            truncated = truncated or was_t
        return out, truncated
    if isinstance(val, list | tuple):
        truncated = False
        items: list[Any] = []
        for item in val:
            tv, was_t = _truncate_value(item)
            items.append(tv)
            truncated = truncated or was_t
        return items, truncated
    return val, False


def create_mcp_server(*, workspace_root: Path | None = None) -> MCPServer:
    """Build the read-only MCPServer for ed-harness."""
    _configure_stderr_logging()
    root = (workspace_root or Path.cwd()).resolve()
    mcp = MCPServer("ed-harness")

    @mcp.tool()
    def get_harness_info() -> dict[str, Any]:
        """Return ed-harness version, read-only capabilities, and supported formats."""
        try:
            version = importlib.metadata.version("ed-harness")
        except importlib.metadata.PackageNotFoundError:
            version = "unknown"
        return {
            "package": "ed-harness",
            "version": version,
            "workspace_root": str(root),
            "tools": ["get_harness_info", "list_capture_files", "inspect_replay_corpus"],
        }

    @mcp.tool()
    def list_capture_files(
        captures_dir: str = ".local",
        limit: int = DEFAULT_LIMIT,
    ) -> dict[str, Any]:
        """List capture/replay files (.jsonl, .jsonl.gz, .db) under captures_dir."""
        clamped = _clamp_limit(limit)
        target_dir = (root / captures_dir).resolve()
        if target_dir != root and root not in target_dir.parents:
            raise ValueError("captures_dir must resolve inside workspace_root.")
        if not target_dir.exists() or not target_dir.is_dir():
            return {"captures_dir": str(target_dir), "count": 0, "limit": clamped, "files": []}

        matched: list[dict[str, Any]] = []
        suffixes = (".jsonl", ".jsonl.gz", ".db")
        for path in sorted(target_dir.rglob("*")):
            if not path.is_file():
                continue
            if not path.name.endswith(suffixes):
                continue
            stat = path.stat()
            matched.append(
                {
                    "path": str(path.relative_to(root)),
                    "size_bytes": stat.st_size,
                    "mtime": stat.st_mtime,
                }
            )
            if len(matched) >= clamped:
                break

        return {
            "captures_dir": str(target_dir.relative_to(root)) if target_dir != root else ".",
            "count": len(matched),
            "limit": clamped,
            "files": matched,
        }

    @mcp.tool()
    def inspect_replay_corpus(
        file_path: str,
        category: str | None = None,
        source: str | None = None,
        limit: int = DEFAULT_LIMIT,
    ) -> dict[str, Any]:
        """Read-only inspection of HarnessEnvelope records in a .jsonl or .jsonl.gz file."""
        clamped = _clamp_limit(limit)
        target = (root / file_path).resolve()
        if target != root and root not in target.parents:
            raise ValueError("file_path must resolve inside workspace_root.")
        if not target.is_file():
            raise ValueError(f"Replay file not found: {file_path}")

        categories: frozenset[DataCategory] | None = None
        if category is not None:
            valid = {"raw_telemetry", "hydrated_model", "rule_outcome", "observability_metric"}
            if category not in valid:
                raise ValueError(f"Invalid category {category!r}; expected one of {sorted(valid)}")
            categories = frozenset({cast(DataCategory, category)})

        sources = frozenset({source}) if source is not None else None
        records: list[dict[str, Any]] = []
        any_truncated = False
        for env in iter_envelopes(target, categories=categories, sources=sources):
            item, was_t = _truncate_value(asdict(env))
            any_truncated = any_truncated or was_t
            records.append(item)
            if len(records) >= clamped:
                break

        return {
            "file": str(target.relative_to(root)),
            "count": len(records),
            "limit": clamped,
            "truncated": any_truncated,
            "envelopes": records,
        }

    return mcp
