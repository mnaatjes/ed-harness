# Context & Developer Guide: `ed-harness`

Hexagonal event-stream collector, multi-format sink router, portable corpus exporter, and offline replay harness for the Elite Dangerous software fleet

## Tooling & Verification Commands

```bash
.venv/bin/ruff check .
.venv/bin/mypy src/ scripts/ tests/
.venv/bin/lint-imports
.venv/bin/pytest -m "not smoke"
```

## Public Surfaces & Availability

* **Python Interpreter:** `.venv/bin/python` (`Python >=3.13`)
* **Facade (`__all__`):** 21 exports (`AnalyzerOutput, AnalyzerSinkAdapter, BundleCalculatorPort, BundleExportPort, DataCategory, DataSinkPort`, ...)
* **CLI:** `ed-harness`
* **MCP:** None

## Key Documentation Paths

* `docs/explanation/two_stage_pipeline_and_boundaries.md`
* `docs/how-to/consume_ed_harness_and_replay.md`
* `docs/how-to/run_live_smoke_tests.md`
* `docs/how-to/write_custom_bundle_calculator.md`
* `docs/how-to/write_custom_envelope_analyzer.md`
* `architecture/adr/0001_ed_harness_standalone_scaffold_and_invariants.md`
* `architecture/adr/0002_ed_harness_scaffold_hardening_and_template_cleanup.md`
* `architecture/adr/0003_ingress_adapters_and_canonical_jsonl_schema.md`
* `architecture/adr/0004_driven_sink_adapters_and_tooling.md`
* `architecture/adr/0005_corpus_bundle_exporter_and_calculator_protocol.md`
