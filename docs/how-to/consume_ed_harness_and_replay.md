---
title: "How to Consume ed-harness, Use Replay Fixtures, and Scope tests/replay/"
tags: ["how-to", "diataxis", "ed-harness", "replay", "pytest", "boundaries"]
created_at: "2026-12-27"
last_updated_at: "2026-12-27"
---

# How to Consume `ed-harness`, Use Replay Fixtures, and Scope `tests/replay/`

## 1. Consuming `ed-harness` in Apps vs. Libraries

* **Experimental Applications (Prototypes):** Program your domain logic against `IngressPort` and `HarnessEnvelope[T]`. Toggle between live adapters (`EdTelemetryHttpIngressAdapter`, `EdEventClientIngressAdapter`) and offline `JsonlReplayIngressAdapter` at your application's CLI/entrypoint—never inside domain logic.
* **Graduating Libraries (Incubators):** Never import `ed_harness.adapters.*` or `ed_harness.bootstrap.*` inside library `src/` code. Use `ed-harness` replay fixtures and exported bundles strictly inside `tests/`.

## 2. Using Built-In `pytest11` Replay Fixtures

When `ed-harness` is installed, five fixtures are automatically available in `pytest` without `conftest.py` boilerplate:

```python
def test_consumer_pipeline(make_envelope, load_replay_envelopes, recording_sink):
    env = make_envelope(topic="FSDJump", payload={"StarSystem": "Sol"})
    recording_sink.write(env)
    assert recording_sink.written == [env]
```

* `make_replay_ingress(path)` / `load_replay_envelopes(path)` — Stream or load `.jsonl` / `.jsonl.gz` / `facsimiles/*.jsonl` offline.
* `recording_sink` — In-memory `DataSinkPort` for assertions without disk I/O.
* `make_envelope(**overrides)` — Valid `HarnessEnvelope` factory with defaults.
* `make_bundle_exporter(source_dir, ...)` — Exports a Stage 2 bundle into `tmp_path`.
* `recording_otlp_emitter` — In-memory emitter double for `OtlpSinkAdapter(emitter=...)`.

## 3. What Belongs in `tests/replay/`

* **Does belong:** End-to-end pipeline regression tests (`JsonlReplayIngressAdapter → UseCase → Sink(s)`), ordering/serialization parity checks, and deterministic software-contract audits with explicit `assert` / `pytest.raises` statements.
* **Does NOT belong:** Ad-hoc gameplay queries (e.g., filtering star systems by time range), exploratory statistics or plotting (`duckdb`, `matplotlib`), live `ed-telemetry` calls (`tests/smoke/`), or repeatable bundle metrics (`BundleCalculatorPort`).
