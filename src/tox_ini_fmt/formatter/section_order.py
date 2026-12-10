"""Order configuration sections."""

from __future__ import annotations

__lazy_modules__ = [
    f"{__spec__.parent}._environment",  # ty: ignore[missing-union-attribute]  # imported modules have a spec
    f"{__spec__.parent}.values",  # ty: ignore[missing-union-attribute]  # imported modules have a spec
]

from typing import TYPE_CHECKING

from ._environment import env_names, env_sections
from .values import order_env_list

if TYPE_CHECKING:
    from configparser import ConfigParser


def order_sections(parser: ConfigParser, pin_toxenvs: list[str]) -> None:
    """
    Order sections.

    :param parser: the INI parsers
    :param pin_toxenvs: envs to pin
    """
    env_order = _load_and_order_env_list(parser, pin_toxenvs)
    order = ["tox", "testenv"]
    if env_sections(parser) is not None:
        order.extend(f"testenv:{env}" for env in env_order)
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
    for entry in env_list.splitlines():
        result.extend(name.strip("-") for name in env_names(entry) or ())
    return result


__all__ = [
    "order_sections",
]
