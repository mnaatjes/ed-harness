---
title: "ed-harness MCP Server Reference"
tags: ["mcp", "reference", "ed-harness", "rfc-0033"]
created_at: "2026-12-30"
last_updated_at: "2026-12-30"
---

# ed-harness MCP Server Reference

Read-only Model Context Protocol (MCP) driving adapter for `ed-harness`, compliant with `RFC 0033` (`MCP-01`–`MCP-11`).

## Installation

Install the optional `[mcp]` extra:

```bash
uv sync --extra mcp
```

## Entrypoint

```bash
ed-harness-mcp
```

Runs over `stdio` transport. All diagnostic logging is routed strictly to `stderr` (`stdout` carries JSON-RPC frames only).

## Exposed Read-Only Tools

| Tool | Parameters | Description |
| :--- | :--- | :--- |
| `get_harness_info` | None | Returns package version, workspace root, and available tool names. |
| `list_capture_files` | `captures_dir: str = ".local"`, `limit: int = 20` | Lists `.jsonl`, `.jsonl.gz`, and `.db` capture/replay files inside the workspace. |
| `inspect_replay_corpus` | `file_path: str`, `category: str \| None = None`, `source: str \| None = None`, `limit: int = 20` | Inspects `HarnessEnvelope` records from a JSONL/JSONL.GZ replay file read-only. |

## Safety & Token-Budget Guards

- **Path Traversal Guard:** `captures_dir` and `file_path` must resolve inside `workspace_root`.
- **Limit Clamping:** `limit` is clamped to `[1, 100]` (`DEFAULT_LIMIT = 20`, `MAX_LIMIT = 100`).
- **Field Truncation:** String fields exceeding `2000` characters are truncated with `...[truncated]` and `truncated: true`.
- **Excluded Capabilities:** Mutating lifecycle commands (`cli:capture`, `cli:export`, `skill:run-live-smoke-tests`) are excluded in `CAPABILITY_MANIFEST`.
