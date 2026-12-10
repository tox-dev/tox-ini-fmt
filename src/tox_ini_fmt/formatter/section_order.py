"""Order configuration sections."""

from __future__ import annotations

__lazy_modules__ = [
    "itertools",
    f"{__spec__.parent}.values",  # ty: ignore[missing-union-attribute]  # imported modules have a spec
]

import itertools
import re
from typing import TYPE_CHECKING, Final

from .values import order_env_list

if TYPE_CHECKING:
    from configparser import ConfigParser


def order_sections(parser: ConfigParser, pin_toxenvs: list[str]) -> None:
    """
    Order sections.

    :param parser: the INI parsers
    :param pin_toxenvs: envs to pin
    """
    # Start with tox, then testenv. The testenv elements follow the order within envlist. Then all other testenv
    # elements and end it with any other sections present in the file (e.g. pytest/mypy configuration).
    order = ["tox", "testenv"]
    order.extend(f"testenv:{env}" for env in _load_and_order_env_list(parser, pin_toxenvs))
    order.extend(s for s in parser.sections() if s not in order and s.startswith("testenv:"))
    order.extend(s for s in parser.sections() if s not in order and not s.startswith("testenv:"))
    sections: dict[str, dict[str, str]] = {}
    for section in order:
        if parser.has_section(section):
            sections[section] = dict(parser[section])
            parser.pop(section)
    for name, options in sections.items():
        parser[name] = options


def _load_and_order_env_list(parser: ConfigParser, pin_toxenvs: list[str]) -> list[str]:
    result: list[str] = next(
        (_explode_env_list(parser["tox"][i]) for i in ("envlist", "env_list") if i in parser["tox"]),
        [],
    )
    if missing := [e for e in pin_toxenvs if e not in result]:
        msg = f"missing tox environment(s) to pin {', '.join(missing)}"
        raise RuntimeError(msg)
    order_env_list(result, pin_toxenvs)
    return result


def _explode_env_list(env_list: str) -> list[str]:
    result: list[str] = []
    for raw_entry in env_list.split("\n"):
        for entry in _expand_brace_groups(raw_entry.strip()):
            if entry:
                parts = [[i.strip() for i in part.split(",")] for part in entry.split("-")]
                result.extend("-".join(i).strip("-") for i in itertools.product(*parts))
    return result


def _expand_brace_groups(entry: str) -> list[str]:
    # a generator can follow a prefix, such as ``py3{10,11}``, so expand every group before splitting the env name
    if (group := _BRACE_GROUP.search(entry)) is None:
        return [entry]
    before, after = entry[: group.start()], entry[group.end() :]
    return [
        f"{before}{option.strip()}{expanded_after}"
        for option in group.group(1).split(",")
        for expanded_after in _expand_brace_groups(after)
    ]


_BRACE_GROUP: Final[re.Pattern[str]] = re.compile(r"\{([^{}]*)\}")


__all__ = [
    "order_sections",
]
