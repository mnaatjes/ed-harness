"""Live smoke test configuration and fail-fast preflight helpers (ADR 0007)."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SmokeConfig:
    """Configuration for opt-in live ed-telemetry smoke tests."""

    base_url: str = "http://localhost:8080"
    api_key: str | None = None
    timeout_s: float = 3.0
    max_events: int = 2

    @classmethod
    def from_env(cls) -> SmokeConfig:
        """Load smoke config from ED_TELEMETRY_URL and ED_TELEMETRY_API_KEY."""
        base_url = os.environ.get("ED_TELEMETRY_URL", "http://localhost:8080").rstrip("/")
        api_key = os.environ.get("ED_TELEMETRY_API_KEY") or None
        return cls(base_url=base_url, api_key=api_key)


def _build_headers(api_key: str | None) -> dict[str, str]:
    headers = {"Accept": "application/json"}
    if api_key:
        headers["X-API-Key"] = api_key
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def check_telemetry_preflight(config: SmokeConfig) -> dict[str, Any]:
    """Verify ed-telemetry is reachable within config.timeout_s (INV-SMK-FAILFAST-01)."""
    url = f"{config.base_url}/health"
    req = urllib.request.Request(url, headers=_build_headers(config.api_key), method="GET")
    try:
        with urllib.request.urlopen(req, timeout=config.timeout_s) as resp:
            status = getattr(resp, "status", 200)
            body = resp.read().decode("utf-8", errors="replace")
            if status >= 400:
                raise RuntimeError(
                    f"ed-telemetry preflight failed at {url} (HTTP {status}). "
                    "Verify ED_TELEMETRY_URL and ED_TELEMETRY_API_KEY."
                )
            return json.loads(body) if body.strip() else {"status": "ok"}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(
            f"ed-telemetry unreachable at {url}: {exc}. "
            "Start ed-telemetry or set ED_TELEMETRY_URL."
        ) from exc


async def fetch_bounded_events(config: SmokeConfig) -> AsyncIterator[dict[str, Any]]:
    """Fetch up to config.max_events from /api/v1/events/query for smoke verification."""
    url = f"{config.base_url}/api/v1/events/query?limit={config.max_events}"
    req = urllib.request.Request(url, headers=_build_headers(config.api_key), method="GET")
    try:
        with urllib.request.urlopen(req, timeout=config.timeout_s) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"Failed fetching smoke events from {url}: {exc}") from exc

    events = payload if isinstance(payload, list) else payload.get("events", [])
    for item in events[: config.max_events]:
        if isinstance(item, dict):
            yield item
