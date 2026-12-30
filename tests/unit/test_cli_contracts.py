"""CLI behavioral contract tests for ed-harness (RFC 0031)."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from ed_harness.bootstrap.cli import main


def test_bare_and_verbose_print_orientation_help(capsys: pytest.CaptureFixture[str]) -> None:
    """Bare `ed-harness` and `ed-harness -v` must print orientation help and exit 0."""
    for argv in ([], ["-v"]):
        code = main(argv)
        out = capsys.readouterr().out
        assert code == 0
        assert "ed-harness" in out
        assert "Examples:" in out


def test_version_flag_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    """`-V` / `--version` must print `ed-harness <version>` and exit 0."""
    for flag in ("-V", "--version"):
        with pytest.raises(SystemExit) as exc:
            main([flag])
        assert exc.value.code == 0
        assert "ed-harness " in capsys.readouterr().out


def test_help_subcommand_topics(capsys: pytest.CaptureFixture[str]) -> None:
    """`help` and `help <topic>` must exit 0."""
    assert main(["help"]) == 0
    assert "usage: ed-harness" in capsys.readouterr().out

    for topic in ("capture", "export", "replay"):
        assert main(["help", topic]) == 0
        assert topic in capsys.readouterr().out


def test_keyboard_interrupt_exits_130_without_traceback(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """SIGINT / KeyboardInterrupt must exit 130 cleanly without a traceback."""
    with patch("ed_harness.bootstrap.cli._dispatch", side_effect=KeyboardInterrupt):
        code = main(["replay", "--file", "nonexistent.jsonl"])
    captured = capsys.readouterr()
    assert code == 130
    assert "Traceback" not in captured.err
