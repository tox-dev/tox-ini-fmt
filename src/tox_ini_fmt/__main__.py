"""Main entry point."""

from __future__ import annotations

__lazy_modules__ = [
    "difflib",
    "pathlib",
    "tox_ini_fmt.cli",
    "tox_ini_fmt.formatter",
]

import difflib
import sys
from pathlib import Path

from tox_ini_fmt.cli import cli_args
from tox_ini_fmt.formatter import format_tox_ini

TYPE_CHECKING = False
if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence
    from typing import Final

GREEN: Final[str] = "\u001b[32m"
RED: Final[str] = "\u001b[31m"
RESET: Final[str] = "\u001b[0m"


def color_diff(diff: Iterable[str]) -> Iterable[str]:
    for line in diff:
        if line.startswith("+"):
            yield GREEN + line + RESET
        elif line.startswith("-\ufeff"):
            yield rf"{RED}-\ufeff{line[2:]}{RESET}"
        elif line.startswith("-"):
            yield RED + line + RESET
        else:
            yield line


def run(args: Sequence[str] | None = None) -> int:
    opts = cli_args(sys.argv[1:] if args is None else args)
    changed = False
    for tox_ini in opts.tox_ini:
        with tox_ini.open("rt", encoding="utf-8") as file:
            before = file.read()
            original_newlines = file.newlines
        if isinstance(original_newlines, tuple):
            original_newlines = original_newlines[0]
        formatted = format_tox_ini(before, opts)
        changed |= before != formatted
        if opts.stdout:
            print(formatted, end="")  # ruff:ignore[print] # the file is the output
        else:
            if before != formatted and not opts.check:
                with tox_ini.open("wt", encoding="utf-8", newline=original_newlines) as file:
                    file.write(formatted)
            try:
                name = str(tox_ini.relative_to(Path.cwd()))
            except ValueError:
                name = str(tox_ini)
            if before != formatted:
                diff = difflib.unified_diff(before.splitlines(), formatted.splitlines(), fromfile=name, tofile=name)
                print("\n".join(color_diff(diff)))  # ruff:ignore[print] # the diff is the output
            else:
                print(f"no change for {name}")  # ruff:ignore[print] # the status is the output
    return 1 if changed else 0


if __name__ == "__main__":
    raise SystemExit(run())


__all__ = [
    "GREEN",
    "RED",
    "RESET",
    "color_diff",
    "run",
]
