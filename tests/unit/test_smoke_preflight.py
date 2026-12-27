"""Offline unit tests for ADR 0007 SmokeConfig and fail-fast preflight."""

from __future__ import annotations

import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from ed_harness.testing.smoke import SmokeConfig, check_telemetry_preflight


def _unused_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def test_smoke_config_reads_environment_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    """SmokeConfig.from_env() reads ED_TELEMETRY_URL and ED_TELEMETRY_API_KEY."""
    monkeypatch.setenv("ED_TELEMETRY_URL", "http://127.0.0.1:9999/")
    monkeypatch.setenv("ED_TELEMETRY_API_KEY", "test-key")
    cfg = SmokeConfig.from_env()
    assert cfg.base_url == "http://127.0.0.1:9999"
    assert cfg.api_key == "test-key"


def test_smoke_preflight_fails_fast_when_unreachable() -> None:
    """INV-SMK-FAILFAST-01: Unreachable server raises RuntimeError with actionable guidance."""
    port = _unused_port()
    cfg = SmokeConfig(base_url=f"http://127.0.0.1:{port}", timeout_s=1.0)
    with pytest.raises(RuntimeError, match="ed-telemetry unreachable"):
        check_telemetry_preflight(cfg)


def test_smoke_preflight_succeeds_against_local_health_endpoint() -> None:
    """check_telemetry_preflight() returns parsed JSON from /health."""

    class _Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok"}).encode("utf-8"))

        def log_message(self, format: str, *args: object) -> None:
            return None

    server = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        cfg = SmokeConfig(base_url=f"http://127.0.0.1:{server.server_port}", timeout_s=1.0)
        res = check_telemetry_preflight(cfg)
        assert res == {"status": "ok"}
    finally:
        server.shutdown()
        server.server_close()
