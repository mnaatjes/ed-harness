"""Shared CLI presentation primitives for ed-harness (RFC 0031 / CLI-04..CLI-08)."""

from __future__ import annotations

import os
from collections.abc import Sequence
from enum import StrEnum
from typing import Literal, TextIO

from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TaskProgressColumn, TextColumn
from rich.rule import Rule
from rich.table import Table
from rich.theme import Theme

WORKBENCH_THEME = Theme(
    {
        "ok": "bold green",
        "pass": "bold green",
        "warn": "yellow",
        "err": "bold red",
        "info": "cyan",
        "accent": "cyan",
        "muted": "dim",
        "ts": "dim",
        "label": "bold white",
    }
)

STATUS_TOKENS: dict[str, str] = {
    "ok": "[OK]",
    "warn": "[WARN]",
    "err": "[ERR]",
    "info": "[INFO]",
}


class OutputMode(StrEnum):
    """Supported CLI output modes."""

    RICH = "rich"
    PLAIN = "plain"
    JSON = "json"
    QUIET = "quiet"


def resolve_output_mode(
    *,
    json_flag: bool = False,
    plain_flag: bool = False,
    quiet_flag: bool = False,
) -> OutputMode:
    """Resolve mutually exclusive output mode flags with deterministic precedence."""
    if json_flag:
        return OutputMode.JSON
    if plain_flag:
        return OutputMode.PLAIN
    if quiet_flag:
        return OutputMode.QUIET
    return OutputMode.RICH


def create_console(
    *,
    no_color: bool = False,
    stderr: bool = False,
    file: TextIO | None = None,
) -> Console:
    """Create a Rich Console honoring NO_COLOR, TERM=dumb, --no-color, and TTY state."""
    term_dumb = os.environ.get("TERM", "").lower() == "dumb"
    effective_no_color: bool | None = True if (no_color or term_dumb) else None
    return Console(
        theme=WORKBENCH_THEME,
        no_color=effective_no_color,
        stderr=stderr,
        file=file,
    )


def kv_table(rows: Sequence[tuple[str, str]], *, title: str | None = None) -> Table:
    """Build a borderless key-value table for clean SSH copy-paste."""
    table = Table(title=title, box=None, pad_edge=False, show_header=False, padding=(0, 2, 0, 0))
    table.add_column("Key", style="bold white", no_wrap=True)
    table.add_column("Value")
    for key, value in rows:
        table.add_row(key, value)
    return table


def section_rule(title: str) -> Rule:
    """Build a semantic section divider."""
    return Rule(title, style="accent")


def status_badge(level: Literal["ok", "warn", "err", "info"], text: str) -> str:
    """Format an ASCII status token with semantic Rich markup."""
    token = STATUS_TOKENS[level]
    return f"[{level}]{token}[/{level}] {text}"


def create_progress(console: Console, *, enabled: bool) -> Progress:
    """Create a single overall Progress bar disabled cleanly on non-TTY/plain/json."""
    return Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        TextColumn("[muted]{task.completed}/{task.total}[/muted]"),
        console=console,
        transient=True,
        disable=not enabled,
    )
