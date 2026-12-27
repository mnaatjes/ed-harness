---
title: "ADR 0007: Live Smoke Suite (tests/smoke/) Architecture, UX, and Invariants"
tags: ["adr", "ed-harness", "smoke-tests", "invariants", "pytest", "observability"]
created_at: "2026-12-27"
last_updated_at: "2026-12-27"
status: "accepted"
---

# ADR 0007: Live Smoke Suite (`tests/smoke/`) Architecture, UX, and Invariants

* **Status:** Accepted
* **Date:** 2026-12-27
* **Deciders:** `@mnaatjes`
* **References:**
  * `architecture/adr/0001_ed_harness_standalone_scaffold_and_invariants.md`
  * `architecture/adr/0003_ingress_adapters_and_canonical_jsonl_schema.md`
  * `architecture/adr/0006_prototype_and_incubator_consumption_boundaries.md`
  * `architecture/rfcs/0003_ed_harness_architectural_invariants_catalog.md`

## 1. Context and Problem Statement

Offline tests (`tests/unit/`, `tests/replay/`) verify `ed-harness` logic and `.jsonl` pipeline integrity without a running server (`INV-TST-OFFLINE-01`). However, `ed-harness` also requires an opt-in live smoke suite (`tests/smoke/`, `INV-TST-SMOKE-01`) to verify that live HTTP/SSE connectivity, authentication, and end-to-end wire ingestion against a running `ed-telemetry` server work without hanging or leaking local configuration.

## 2. Decision

### 2.1 Architecture & Developer UX

1. **Opt-In Execution (`@pytest.mark.smoke`):**
   * Default CI and local offline runs execute `uv run pytest -m "not smoke"`.
   * Live smoke runs are invoked explicitly:

     ```bash
     ED_TELEMETRY_URL=http://localhost:8080 uv run pytest -m smoke -v
     ```

2. **Environment & CLI Configuration:**
   * Target server URL and credentials are injected via `ED_TELEMETRY_URL` (default `http://localhost:8080`) and optional `ED_TELEMETRY_API_KEY`, or `--telemetry-url` pytest option.
3. **Fail-Fast Preflight:**
   * A smoke preflight check verifies `/health` (or `/api/v1/state`) with a short timeout (`<= 3s`). If unreachable or unauthorized when `-m smoke` is explicitly requested, it fails fast with an actionable remediation message instead of hanging or silently skipping.
4. **Minimal Bounded Pipeline:**
   * Live tests read a bounded number of events (`max_events=1..5`) through `EdTelemetryHttpIngressAdapter` → `ExecuteStreamCaptureUseCase` → `JsonlSinkAdapter(tmp_path)` (or `RecordingSink`), closing async streams cleanly.
5. **Standard `pytest -v` Output:**
   * No custom Rich/Textual TUI inside `pytest`; standard `pytest -v` output keeps terminal and CI logs clean.

### 2.2 Scope Rules (Inclusion vs. Exclusion)

| SHOULD Go in `tests/smoke/` | SHOULD NOT Go in `tests/smoke/` |
| :--- | :--- |
| Live HTTP/SSE connectivity & auth preflight check | Hardcoded local IPs, hostnames, or API keys |
| Bounded (`max_events=1..5`) live read via `EdTelemetryHttpIngressAdapter` | Exhaustive schema/enum/reducer assertions (belongs in `tests/replay/` & `ed-models`) |
| Minimal E2E pipe into `tmp_path` (`JsonlSinkAdapter` / `RecordingSink`) | Multi-minute captures, bulk benchmarking, or ad-hoc gameplay queries |
| Clean async teardown (`await ingress.close()`, `sink.close()`) | Writes to `.local/` or custom TUI dashboards |

### 2.3 Enforced Invariants (`INV-SMK-*`)

| ID | Rule | Enforcement Mechanism |
| :--- | :--- | :--- |
| **`INV-SMK-MARK-01`** | **Explicit Smoke Marker:** Every `test_*` function in `tests/smoke/` MUST be decorated with `@pytest.mark.smoke` (module-level `pytestmark = pytest.mark.smoke` or per-function decorator) so `-m "not smoke"` always excludes it. | AST check in `tests/architecture/test_harness_invariants.py` |
| **`INV-SMK-NO-SECRETS-01`** | **Zero Hardcoded Hosts or Secrets:** `tests/smoke/**/*.py` MUST NOT contain hardcoded local/LAN IPs (`192.168.`, `10.0.`), personal hostnames, or API keys; configuration comes strictly from env/CLI fixtures. | AST/regex check in `tests/architecture/test_harness_invariants.py` |
| **`INV-SMK-BOUNDED-01`** | **Bounded & Isolated Execution:** Live smoke tests MUST bound event counts (`max_events`) and timeouts, and write temporary artifacts only to `tmp_path` (never `.local/`). | Code review + Diátaxis `docs/how-to/` + smoke fixture design |
| **`INV-SMK-FAILFAST-01`** | **Fail-Fast Preflight:** When `-m smoke` is invoked, an unreachable server or auth error MUST fail fast (`<= 3s` timeout) with an actionable error message rather than hanging or silently skipping. | Smoke preflight helper + unit test with unreachable local port |

## 3. Consequences

* **Positive:** Live `ed-telemetry` wiring can be verified in 5–30 seconds on demand without slowing down offline CI or risking secret/host leakage.
* **Negative:** Requires a running `ed-telemetry` instance whenever `-m smoke` is executed.
