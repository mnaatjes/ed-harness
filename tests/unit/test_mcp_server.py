"""Offline unit tests for ed-harness MCP driving adapter (RFC 0033)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from ed_harness.adapters.driving.mcp_server import (
    CAPABILITY_MANIFEST,
    MAX_LIMIT,
    create_mcp_server,
)


def test_mcp_server_tools_and_guards(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify tool discovery, replay inspection, clamping, truncation, and zero stdout."""
    captures_dir = tmp_path / ".local"
    captures_dir.mkdir()
    sample_file = captures_dir / "sample.jsonl"
    lines = []
    for idx in range(5):
        payload = {"msg": "x" * 2500 if idx == 0 else f"ok-{idx}"}
        lines.append(
            json.dumps(
                {
                    "category": "raw_telemetry",
                    "topic": "FSDJump",
                    "timestamp_ns": 1_000_000 + idx,
                    "source": "ed-telemetry",
                    "payload": payload,
                }
            )
        )
    sample_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    server = create_mcp_server(workspace_root=tmp_path)

    tools = asyncio.run(server.list_tools())
    tool_names = {t.name for t in tools}
    assert {"get_harness_info", "list_capture_files", "inspect_replay_corpus"} <= tool_names

    info_call = asyncio.run(server.call_tool("get_harness_info", {}))
    assert not info_call.is_error
    info_res = info_call.structured_content or json.loads(info_call.content[0].text)
    assert info_res["package"] == "ed-harness"

    list_call = asyncio.run(server.call_tool("list_capture_files", {"limit": 999}))
    assert not list_call.is_error
    list_res = list_call.structured_content or json.loads(list_call.content[0].text)
    assert list_res["limit"] == MAX_LIMIT
    assert list_res["count"] == 1
    assert list_res["files"][0]["path"] == ".local/sample.jsonl"

    replay_call = asyncio.run(
        server.call_tool(
            "inspect_replay_corpus",
            {"file_path": ".local/sample.jsonl", "limit": 999},
        )
    )
    assert not replay_call.is_error
    replay_res = replay_call.structured_content or json.loads(replay_call.content[0].text)
    assert replay_res["limit"] == MAX_LIMIT
    assert replay_res["count"] == 5
    assert replay_res["truncated"] is True

    # Verify CAPABILITY_MANIFEST covers expected capabilities
    assert "IngressPort" in CAPABILITY_MANIFEST

    # MCP-03: Zero stdout writes during tool execution
    assert capsys.readouterr().out == ""
