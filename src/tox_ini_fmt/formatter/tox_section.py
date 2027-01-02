"""Formatting the core tox section."""

from __future__ import annotations

__lazy_modules__ = [
    "functools",
    "packaging.requirements",
    "packaging.specifiers",
    "packaging.version",
    f"{__spec__.parent}.requires",  # ty: ignore[missing-union-attribute]  # imported modules have a spec
    f"{__spec__.parent}.values",  # ty: ignore[missing-union-attribute]  # imported modules have a spec
]

from functools import partial
from typing import TYPE_CHECKING

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.version import Version

from .requires import requires
from .values import collect_multi_line, fix_and_reorder, to_boolean, to_list_of_env_values, to_py_dependencies

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from configparser import ConfigParser, SectionProxy


def format_tox_section(parser: ConfigParser, pin_toxenvs: list[str]) -> None:
    """
    Format the core tox section.

    :param parser: the INI parser
    :param pin_toxenvs: environments to pin at start
    """
    if not parser.has_section("tox"):
        parser.add_section("tox")
    tox = parser["tox"]
    _handle_min_version(tox)
    tox.pop("isolated_build", None)

    tox_section_cfg: Mapping[str, Callable[[str], str]] = {
        "min_version": str,
        "requires": to_py_dependencies,
        "provision_tox_env": str,
        "env_list": partial(to_list_of_env_values, pin_toxenvs),
        "package_env": str,
        "isolated_build_env": str,
        "no_package": to_boolean,
        "skip_missing_interpreters": to_boolean,
        "ignore_base_python_conflict": to_boolean,
    }
    upgrade = {
        "envlist": "env_list",
        "toxinidir": "tox_root",
        "toxworkdir": "work_dir",
        "skipsdist": "no_package",
        "isolated_build_env": "package_env",
        "setupdir": "package_root",
        "ignore_basepython_conflict": "ignore_base_python_conflict",
    }
    fix_and_reorder(parser, "tox", tox_section_cfg, upgrade)


def _handle_min_version(tox: SectionProxy) -> None:
    min_version = next((tox.pop(i) for i in ("minversion", "min_version") if i in tox), None)
    # After minversion is removed, the next pass uses the default.
    default = "4.2"
    if min_version is None or Version(min_version) < Version(default):
        min_version = default
    tox_requires = [
        Requirement(i)
        for i in collect_multi_line(
            tox.get("requires", ""),
            line_split=None,
            normalize=lambda groups: {k: requires(v) for k, v in groups.items()},
        )[0]
    ]
    if (at := next((index for index, entry in enumerate(tox_requires) if entry.name == "tox"), -1)) == -1:
        tox_requires.append(Requirement(f"tox>={min_version}"))
    else:
        tox_requires[at] = _raise_tox_minimum(tox_requires[at], min_version)
    tox["requires"] = "\n".join(str(i) for i in tox_requires)


def _raise_tox_minimum(tox_req: Requirement, min_version: str) -> Requirement:
    # A direct reference cannot carry a version specifier, so a URL the user picked stays as written.
    if tox_req.url:
        return tox_req
    minimum = Version(min_version)
    lower = [spec for spec in tox_req.specifier if spec.operator in {">=", ">", "==", "~=", "==="}]
    if lower and all(Version(spec.version.removesuffix(".*")) >= minimum for spec in lower):
        return tox_req
    # An upper bound below the new minimum would make the requirement unsatisfiable.
    kept = [str(spec) for spec in tox_req.specifier if spec not in lower and spec.contains(minimum, prereleases=True)]
    tox_req.specifier = SpecifierSet(",".join([*kept, f">={min_version}"]))
    return tox_req


__all__ = [
    "format_tox_section",
]
