"""Format a whole tox ini file."""

from __future__ import annotations

__lazy_modules__ = [
    "configparser",
    "io",
    "pathlib",
    "tox_ini_fmt.cli",
    f"{__spec__.parent}._environment",  # ty: ignore[missing-union-attribute]  # imported modules have a spec
    f"{__spec__.parent}.section_order",  # ty: ignore[missing-union-attribute]  # imported modules have a spec
    f"{__spec__.parent}.tox_section",  # ty: ignore[missing-union-attribute]  # imported modules have a spec
]

from configparser import ConfigParser
from io import StringIO
from pathlib import Path

from tox_ini_fmt.cli import ToxIniFmtNamespace

from ._environment import fold_use_develop, format_test_env
from .section_order import order_sections
from .tox_section import format_tox_section


def format_tox_ini(tox_ini: str | Path, opts: ToxIniFmtNamespace | None = None) -> str:
    """
    Format a tox ini file.

    :param tox_ini: the raw text, or the path of the file to read it from
    :param opts: the options, whose pinned tox environments steer the ordering; defaults to none
    :returns: the formatted text
    """
    if opts is None:
        opts = ToxIniFmtNamespace(pin_toxenvs=[])
    parser = ConfigParser(interpolation=None)
    content = (tox_ini.read_text(encoding="utf-8") if isinstance(tox_ini, Path) else tox_ini).removeprefix("\ufeff")
    parser.read_string(content)

    format_tox_section(parser, opts.pin_toxenvs)
    fold_use_develop(parser)
    for section_name in parser.sections():
        if section_name == "testenv" or section_name.startswith("testenv:"):
            format_test_env(parser, section_name)
    order_sections(parser, opts.pin_toxenvs)
    _restore_key_case(parser, content)

    return _generate_tox_ini(parser)


def _restore_key_case(parser: ConfigParser, content: str) -> None:
    # the parser lowercases keys, but the readers of other sections may not: pytest looks up DJANGO_SETTINGS_MODULE as
    # written. Without a default section, each section lists only the keys written in it; non-strict, because the main
    # parser merges repeated [DEFAULT] headers, which are plain sections here.
    written = ConfigParser(interpolation=None, default_section="", strict=False)
    written.optionxform = str  # ty: ignore[invalid-assignment]  # documented configparser hook
    written.read_string(content)
    parser.optionxform = str  # ty: ignore[invalid-assignment]  # documented configparser hook
    for name in parser.sections():
        if name in {"tox", "testenv"} or name.startswith("testenv:"):
            continue
        keys = {key.lower(): key for key in written[name]}
        parser[name] = {keys.get(key, key): value for key, value in parser[name].items()}


def _generate_tox_ini(parser: ConfigParser) -> str:
    output = StringIO()
    parser.write(output)
    result = f"{output.getvalue().strip()}\n"
    result = result.replace("\t", "    ")
    return result.replace(" \n", "\n")


__all__ = [
    "format_tox_ini",
]
