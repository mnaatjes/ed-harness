"""Offline unit tests for ADR 0008 bootstrap Python facade and 3-command CLI."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any

import pytest

from ed_harness import create_capture_pipeline, export_corpus_bundle
from ed_harness.adapters.driven.jsonl_sink import JsonlSinkAdapter
from ed_harness.bootstrap.cli import main
from ed_harness.core.domain.envelope import HarnessEnvelope


class _FakeIngress:
    def __init__(self, items: list[HarnessEnvelope[Any]]) -> None:
        self._items = items

    async def stream(self) -> AsyncIterator[HarnessEnvelope[Any]]:
        for item in self._items:
            yield item

    async def close(self) -> None:
        return None


def test_create_capture_pipeline_and_export_bundle_facade(
    tmp_path: Path,
    make_envelope: Callable[..., HarnessEnvelope[Any]],
    recording_sink: Any,
) -> None:
    """create_capture_pipeline() and export_corpus_bundle() work cleanly via root facade."""
    env = make_envelope(topic="Scan", payload={"BodyName": "Earth"})
    supervisor = create_capture_pipeline(
        ingress=_FakeIngress([env]),
        sink=recording_sink,
        install_signal_handlers=True,
    )
    assert supervisor.start() == 1
    assert recording_sink.written == [env]

    src_dir = tmp_path / "src"
    jsonl_sink = JsonlSinkAdapter(src_dir / "capture.jsonl")
    jsonl_sink.write(env)
    jsonl_sink.close()

    bundle_dir = export_corpus_bundle(src_dir, tmp_path / "bundle")
    assert (bundle_dir / "manifest.json").is_file()
    assert (bundle_dir / "frequencies.json").is_file()


def test_cli_replay_and_export_commands(
    tmp_path: Path,
    make_envelope: Callable[..., HarnessEnvelope[Any]],
) -> None:
    """CLI `replay` and `export` commands execute end-to-end offline."""
    src_dir = tmp_path / "captures"
    raw_file = src_dir / "raw.jsonl"
    sink = JsonlSinkAdapter(raw_file)
    sink.write(make_envelope(topic="FSDJump", payload={"StarSystem": "Sol"}))
    sink.close()

    replayed_jsonl = tmp_path / "replayed.jsonl"
    replayed_db = tmp_path / "replayed.db"
    rc_replay = main(
        [
            "replay",
            "--file",
            str(raw_file),
            "--out",
            str(replayed_jsonl),
            "--sqlite",
            str(replayed_db),
        ]
    )
    assert rc_replay == 0
    assert replayed_jsonl.is_file()
    assert replayed_db.is_file()

    bundle_out = tmp_path / "exported"
    rc_export = main(
        [
            "export",
            "--source-dir",
            str(src_dir),
            "--out",
            str(bundle_out),
            "--compress",
        ]
    )
    assert rc_export == 0
    manifest = json.loads((bundle_out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["compressed"] is True
    assert manifest["total_input_envelopes"] == 1


def test_cli_replay_requires_at_least_one_sink(tmp_path: Path) -> None:
    """CLI `replay` exits with SystemExit(2) if no sink flag is provided."""
    dummy = tmp_path / "empty.jsonl"
    dummy.write_text("", encoding="utf-8")
    with pytest.raises(SystemExit) as exc_info:
        main(["replay", "--file", str(dummy)])
    assert exc_info.value.code == 2


def test_cli_bare_orientation_and_help_subcommand(capsys: pytest.CaptureFixture[str]) -> None:
    """Bare `ed-harness` and `ed-harness help` exit 0 with orientation output."""
    assert main([]) == 0
    out = capsys.readouterr().out
    assert "Examples:" in out

    assert main(["help"]) == 0
    help_out = capsys.readouterr().out
    assert "capture" in help_out
    assert "replay" in help_out


def test_cli_version_flag(capsys: pytest.CaptureFixture[str]) -> None:
    """-V and --version exit 0 with package version."""
    for flag in ("-V", "--version"):
        with pytest.raises(SystemExit) as exc_info:
            main([flag])
        assert exc_info.value.code == 0
        assert "ed-harness" in capsys.readouterr().out


def test_cli_json_export_output(
    tmp_path: Path,
    make_envelope: Callable[..., HarnessEnvelope[Any]],
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`ed-harness export --json` emits valid JSON."""
    src_dir = tmp_path / "captures"
    sink = JsonlSinkAdapter(src_dir / "raw.jsonl")
    sink.write(make_envelope(topic="FSDJump", payload={"StarSystem": "Sol"}))
    sink.close()

    rc = main(["export", "--source-dir", str(src_dir), "--out", str(tmp_path / "b"), "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["command"] == "export"
