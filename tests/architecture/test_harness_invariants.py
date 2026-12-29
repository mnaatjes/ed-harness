"""ed-harness architectural invariant tests (RFC 0018 / ADR 0001)."""

from __future__ import annotations

import ast
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
PKG_ROOT = REPO_ROOT / "src" / "ed_harness"


def test_inv_har_core_01_zero_io_in_core() -> None:
    """INV-HAR-CORE-01: ed_harness.core must not import I/O or network libraries."""
    forbidden = {
        "httpx",
        "sqlite3",
        "pyarrow",
        "opentelemetry",
        "ed_event_client",
        "ed_telemetry",
        "subprocess",
    }
    core_dir = PKG_ROOT / "core"
    for py_file in core_dir.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    assert top not in forbidden, f"{py_file.name} imports forbidden {alias.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                assert top not in forbidden, f"{py_file.name} imports forbidden {node.module}"


def test_inv_har_pkg_01_flat_adapter_modules() -> None:
    """INV-HAR-PKG-01: adapters/driving and adapters/driven remain flat modules."""
    for sub in ("driving", "driven"):
        sub_dir = PKG_ROOT / "adapters" / sub
        nested_dirs = [p for p in sub_dir.iterdir() if p.is_dir() and p.name != "__pycache__"]
        assert not nested_dirs, f"Nested subpackages not allowed in {sub_dir}: {nested_dirs}"


def test_inv_har_proto_01_no_prototypes_or_incubator_in_ed_harness() -> None:
    """INV-HAR-PROTO-01: prototypes/ and incubator/ must reside outside ed-harness."""
    assert not (REPO_ROOT / "prototypes").exists()
    assert not (REPO_ROOT / "incubator").exists()
    assert not (PKG_ROOT / "prototypes").exists()


def test_inv_har_wheel_01_minimal_core_dependencies() -> None:
    """INV-HAR-WHEEL-01: heavy/optional packages must not be in base dependencies."""
    import tomllib

    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    base_deps: list[str] = pyproject.get("project", {}).get("dependencies", [])
    forbidden_prefixes = ("opentelemetry", "pyarrow", "duckdb", "rich", "textual")
    for dep in base_deps:
        dep_name = dep.split(">=")[0].split("==")[0].split("[")[0].strip().lower()
        assert not dep_name.startswith(
            forbidden_prefixes
        ), f"INV-HAR-WHEEL-01 violation: {dep} must not be in base dependencies."


def test_inv_har_core_01_no_fleet_packages_in_base_dependencies() -> None:
    """INV-HAR-CORE-01: ed-harness base dependencies must not include ed-* fleet packages."""
    import tomllib

    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    base_deps: list[str] = pyproject.get("project", {}).get("dependencies", [])
    for dep in base_deps:
        dep_name = dep.split(">=")[0].split("==")[0].split("[")[0].strip().lower()
        assert not dep_name.startswith(
            ("ed-", "ed_")
        ), f"INV-HAR-CORE-01 violation: fleet package {dep} in base dependencies."


def test_inv_ing_norm_01_all_driving_adapters_expose_ingress_port_methods() -> None:
    """INV-ING-NORM-01: every driving adapter class must define stream() and close()."""
    driving_dir = PKG_ROOT / "adapters" / "driving"
    adapter_classes = 0
    for py_file in driving_dir.glob("*.py"):
        if py_file.name == "__init__.py":
            continue
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name.endswith("IngressAdapter"):
                adapter_classes += 1
                methods = {
                    item.name
                    for item in node.body
                    if isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef)
                }
                assert {"stream", "close"}.issubset(
                    methods
                ), f"INV-ING-NORM-01: {node.name} in {py_file.name} missing stream/close."
    assert adapter_classes == 6


def test_inv_rpl_01_replay_tests_are_offline_and_have_no_ad_hoc_libs() -> None:
    """INV-RPL-OFFLINE-01 & INV-RPL-NO-AD-HOC-01: tests/replay/ forbids live/ad-hoc libs."""
    forbidden_top = {
        "httpx",
        "requests",
        "duckdb",
        "matplotlib",
        "polars",
        "pandas",
        "rich",
        "textual",
    }
    forbidden_substrings = (
        "urllib.request",
        "ed_telemetry_ingress",
        "event_client_ingress",
        "monitor_bus_ingress",
        "ed_state_client_ingress",
        "otlp_sink",
    )
    replay_dir = REPO_ROOT / "tests" / "replay"
    for py_file in replay_dir.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    assert top not in forbidden_top, f"{py_file.name} imports {alias.name}"
                    assert not any(
                        sub in alias.name for sub in forbidden_substrings
                    ), f"{py_file.name} imports forbidden {alias.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                assert top not in forbidden_top, f"{py_file.name} imports {node.module}"
                assert not any(
                    sub in node.module for sub in forbidden_substrings
                ), f"{py_file.name} imports forbidden {node.module}"


def test_inv_rpl_assert_01_every_replay_test_has_assertion() -> None:
    """INV-RPL-ASSERT-01: every test_* in tests/replay/ contains assert or pytest.raises."""
    replay_dir = REPO_ROOT / "tests" / "replay"
    for py_file in replay_dir.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in tree.body:
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith(
                "test_"
            ):
                has_assert = any(isinstance(n, ast.Assert) for n in ast.walk(node))
                has_raises = "raises" in ast.unparse(node)
                assert (
                    has_assert or has_raises
                ), f"INV-RPL-ASSERT-01: {node.name} in {py_file.name} lacks assert/pytest.raises."


def test_inv_smk_mark_01_all_smoke_tests_have_smoke_marker() -> None:
    """INV-SMK-MARK-01: every test_* in tests/smoke/ carries @pytest.mark.smoke."""
    smoke_dir = REPO_ROOT / "tests" / "smoke"
    for py_file in smoke_dir.rglob("*.py"):
        if py_file.name in ("__init__.py", "conftest.py"):
            continue
        source = py_file.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(py_file))
        has_module_pytestmark = "pytestmark" in source and "mark.smoke" in source
        if has_module_pytestmark:
            continue
        for node in tree.body:
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith(
                "test_"
            ):
                decs = [ast.unparse(d) for d in node.decorator_list]
                assert any(
                    "mark.smoke" in d for d in decs
                ), f"INV-SMK-MARK-01: {node.name} in {py_file.name} missing @pytest.mark.smoke."


def test_inv_smk_no_secrets_01_no_hardcoded_hosts_or_keys_in_smoke() -> None:
    """INV-SMK-NO-SECRETS-01: tests/smoke/ forbids hardcoded LAN IPs, hostnames, or API keys."""
    forbidden_literals = ("192.168.", "10.0.", "michael-desktop")
    smoke_dir = REPO_ROOT / "tests" / "smoke"
    for py_file in smoke_dir.rglob("*.py"):
        text = py_file.read_text(encoding="utf-8")
        for literal in forbidden_literals:
            assert literal not in text, f"INV-SMK-NO-SECRETS-01: {py_file.name} contains {literal}"
        tree = ast.parse(text, filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if (
                        isinstance(target, ast.Name)
                        and "api_key" in target.id.lower()
                        and isinstance(node.value, ast.Constant)
                        and isinstance(node.value.value, str)
                        and len(node.value.value) > 0
                    ):
                        raise AssertionError(
                            f"INV-SMK-NO-SECRETS-01: hardcoded {target.id} in {py_file.name}"
                        )
