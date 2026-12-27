---
title: "ADR 0002: ed-harness Scaffold Hardening and Template Demo Cleanup"
tags: ["adr", "scaffolding", "ed-harness", "invariants", "cleanup", "ci"]
created_at: "2026-12-27"
last_updated_at: "2026-12-27"
status: "accepted"
---

# ADR 0002: `ed-harness` Scaffold Hardening and Template Demo Cleanup

* **Status:** Accepted
* **Date:** 2026-12-27
* **Deciders:** `@mnaatjes`
* **Amends:** `architecture/adr/0001_ed_harness_standalone_scaffold_and_invariants.md`
* **References:**
  * `architecture/designs/SDD-001_ed_harness_scaffold_and_invariant_enforcement.md`
  * `architecture/rfcs/0001_harness_ports_and_sink_adapters_architecture.md`
  * `architecture/rfcs/0002_ed_harness_standalone_package_architecture.md`
  * `architecture/rfcs/0003_ed_harness_architectural_invariants_catalog.md`

## 1. Context and Problem Statement

An initial audit of the `ed-harness` scaffold (generated from `python-hexagonal-template` `v0.1.6`) identified seven scaffold-level defects and omissions:

1. Starter template demo files (`health`, `system_probe`, `container.py`, `fake_system_probe.py`) remain in `src/ed_harness/` and `tests/doubles/`, causing `uv run mypy tests/` to fail with 3 type errors.
2. `src/ed_harness/__init__.py` still contains an unrendered `{{ project_name }}` docstring and lacks public exports.
3. `src/ed_harness/bootstrap/` lacks the `cli.py` and `supervisor.py` stubs specified in `SDD-001`.
4. `tests/replay/` and `tests/smoke/` are empty and untracked by Git.
5. Migrated documents in `architecture/` still contain internal cross-links referencing `ed-integration-smoke` numbering (`0016`, `0017`, `0018`, `0035`, `SDD-014`).
6. Three scaffold-level invariant gates are not yet wired: `INV-EGR-STAGE2-01` (`.importlinter` forbidding `core` → `adapters.export_bundle`), `INV-TST-OFFLINE-01` (`-m "not smoke"` in `scripts/verify.py` / CI), and `INV-HAR-WHEEL-01` (TOML check ensuring heavy optional packages stay out of base dependencies).
7. `uv.lock` has not been re-locked since adding `[otel]` and `[parquet]` extras to `pyproject.toml`.

## 2. Decision

We will resolve all seven scaffold-level issues immediately on `chore/fix-scaffolding-issues` before any adapter implementation begins:

1. **Remove Template Demo Leftovers:** Delete `health.py`, `health_port.py`, `probe_port.py`, `check_health.py`, `cli_health.py`, `system_probe.py`, `container.py`, and `fake_system_probe.py`. Retain `tests/architecture/test_boundaries.py`, `core/ports/base.py`, `core/domain/exceptions.py`, `scripts/verify.py`, `.importlinter`, and `.github/workflows/ci.yml`.
2. **Codify Public Package Exports:** Update `src/ed_harness/__init__.py` to export `HarnessEnvelope`, `DataCategory`, `RawPayload`, `IngressPort`, `DataSinkPort`, `BundleExportPort`, and `ExecuteStreamCaptureUseCase`.
3. **Complete Scaffold Layout:** Add `bootstrap/cli.py`, `bootstrap/supervisor.py`, and `.gitkeep` (or baseline marker tests) in `tests/replay/` and `tests/smoke/`.
4. **Normalize Migrated Documentation Links:** Update internal links in `architecture/` to reference `0001`–`0003` and `SDD-001` paths.
5. **Wire Missing Scaffold Invariant Gates:**
   * Add `stage2_export_isolation` (`INV-EGR-STAGE2-01`) to `.importlinter`.
   * Add `test_inv_har_wheel_01_minimal_core_dependencies()` to `tests/architecture/test_harness_invariants.py`.
   * Update `scripts/verify.py` to run `pytest -m "not smoke"` (`INV-TST-OFFLINE-01`).
6. **Sync Lockfile:** Run `uv lock` (and `uv sync --extra dev` / `--all-extras` as appropriate) so `uv.lock` matches `pyproject.toml`.

## 3. Consequences

* **Positive:** `uv run ruff check .`, `uv run mypy src/ tests/`, `uv run lint-imports`, `uv run python scripts/verify.py`, and `uv run pytest -m "not smoke"` all pass with zero template noise and full scaffold-level invariant coverage.
* **Negative:** None; adapter implementations remain cleanly deferred to subsequent PRs.
