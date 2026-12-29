from __future__ import annotations

__lazy_modules__ = [
    "collections",
    "functools",
    "itertools",
    f"{__spec__.parent}.values",  # ty: ignore[missing-union-attribute]  # imported modules have a spec
]

import re
from collections import defaultdict
from functools import partial
from itertools import product
from typing import TYPE_CHECKING, Final

from .values import (
    collect_multi_line,
    fix_and_reorder,
    fmt_list,
    to_boolean,
    to_list_of_env_values,
    to_py_dependencies,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from configparser import ConfigParser, SectionProxy


def format_test_env(parser: ConfigParser, name: str) -> None:
    tox_section_cfg: Mapping[str, Callable[[str], str]] = {
        "runner": str,
        "description": str,
        "base_python": str,
        "system_site_packages": to_boolean,
        "always_copy": to_boolean,
        "download": to_boolean,
        "package": str,
        "use_develop": str,
        "package_env": str,
        "wheel_build_env": str,
        "package_tox_env_type": str,
        "package_root": str,
        "skip_install": to_boolean,
        "meta_dir": str,
        "pkg_dir": str,
        "pip_pre": to_boolean,
        "deps": to_py_dependencies,
        "extras": _to_ordered_list,
        "recreate": to_boolean,
        "parallel_show_output": to_boolean,
        "pass_env": _to_pass_env,
        "set_env": _to_set_env,
        "setenv": _to_set_env,
        "change_dir": str,
        "args_are_paths": to_boolean,
        "ignore_errors": to_boolean,
        "ignore_outcome": to_boolean,
        "commands_pre": _to_commands,
        "commands": _to_commands,
        "commands_post": _to_commands,
        "allowlist_externals": _to_ordered_list,
        "suicide_timeout": str,
        "interrupt_timeout": str,
        "terminate_timeout": str,
        "depends": partial(to_list_of_env_values, []),
    }

    upgrade = {
        "alwayscopy": "always_copy",
        "basepython": "base_python",
        "changedir": "change_dir",
        "envbindir": "env_bin_dir",
        "envdir": "env_dir",
        "envlogdir": "env_log_dir",
        "envname": "env_name",
        "envsitepackagesdir": "env_site_packages_dir",
        "envtmpdir": "env_tmp_dir",
        "ignore_basepython_conflict": "ignore_base_python_conflict",
        "isolated_build_env": "package_env",
        "passenv": "pass_env",
        "setenv": "set_env",
        "setupdir": "package_root",
        "sitepackages": "system_site_packages",
        "skipsdist": "no_package",
    }
    fix_and_reorder(parser, name, tox_section_cfg, upgrade)


def _to_ordered_list(value: str) -> str:
    extras, substitute = collect_multi_line(value)
    return fmt_list(extras, substitute)


def _to_pass_env(value: str) -> str:
    pass_env, substitute = collect_multi_line(value)
    return fmt_list(sorted(pass_env), substitute)


def _to_set_env(value: str) -> str:
    raw_set_env, substitute = collect_multi_line(value, line_split=None)
    set_env: list[str] = []
    for env in raw_set_env:
        if env.strip().startswith("file|"):
            set_env.append(env.strip())
            continue

        at = env.find("=")
        if at == -1:
            msg = f"invalid line {env} in setenv"
            raise RuntimeError(msg)
        set_env.append(f"{env[:at].strip()} = {env[at + 1 :].strip()}")
    return fmt_list(sorted(set_env), substitute)


def _to_commands(value: str) -> str:
    result: list[str] = []
    cmd_sep: str = "\\"
    ends_with_sep = False
    for raw_val in value.splitlines():
        val = raw_val.strip()
        cur_ends_with_sep = val.endswith(cmd_sep)
        space_before_sep = False
        if cur_ends_with_sep:
            # tox joins a continued line by dropping the backslash and the newline, so whitespace
            # written before the backslash is part of the command and must be kept
            body = val[:-1]
            space_before_sep = body != body.rstrip()
            val = body.strip()
        if val and val != cmd_sep:
            line = f"{'  ' if ends_with_sep else ''}{val}"
            if cur_ends_with_sep:
                line = f"{line} {cmd_sep}" if space_before_sep else f"{line}{cmd_sep}"
            result.append(line)
            ends_with_sep = cur_ends_with_sep
    return fmt_list(result, [])


def fold_use_develop(parser: ConfigParser) -> None:
    # runs before any section is formatted, so each decision reads the values as written
    tests = (name for name in parser.sections() if name == "testenv" or name.startswith("testenv:"))
    keys = {"use_develop", "usedevelop"}
    if not (written := [name for name in tests if not keys.isdisjoint(parser[name])]):
        return
    if any(_REFERENCE.search(value) for section in parser.values() for value in section.values()):
        # tox reads the raw value, or the resolved setting when the raw key is missing, so leave every section as is
        return
    deciding = {name for name in parser.sections() if not (keys | {"package"}).isdisjoint(parser[name])}
    settings = {name: _use_develop(parser[name]) for name in parser.sections()}
    developing = {name for name, setting in settings.items() if setting != "false"}
    # tox stops at the first use_develop it finds, so a value it cannot read as a boolean only fails it once reached
    unreadable = {name for name, setting in settings.items() if setting not in {"true", "false"}}
    chains = _lookup_chains(parser)
    flags = None if chains is None else _chain_flags(chains, deciding, developing, unreadable)
    for name in written:
        if flags is None:
            # without a known read order, an env may read any other section before or after this one
            keep_true = _has_other(deciding, name) or _has_other(unreadable, name)
            keep_false = _has_other(developing, name)
        else:
            keep_true, keep_false = flags[name]
        _fold(parser[name], keep_true=keep_true, keep_false=keep_false)


def _use_develop(section: SectionProxy) -> str:
    return to_boolean(section.get("use_develop", section.get("usedevelop")) or "false")


def _lookup_chains(parser: ConfigParser) -> list[list[str]] | None:
    # tox reads an env's section, then each section its base names, in order and one level deep; an env without a
    # section, or a base setting, reads [testenv]
    if (envs := env_sections(parser)) is None:
        return None
    chains = [["testenv"]] if parser.has_section("testenv") else []
    for own in dict.fromkeys(envs.values()):
        if (bases := _bases(parser[own].get("base", "testenv"))) is None:
            return None
        # tox looks a base up as written, then as an env name
        keys = (key for base in bases for key in (base, f"testenv:{base}"))
        found = filter(parser.has_section, (_section_of(envs, key) for key in keys))
        # reading a section again changes nothing
        chains.append(list(dict.fromkeys([own, *found])))
    return chains


def env_sections(parser: ConfigParser) -> dict[str, str] | None:
    # the section declaring each env name, which a generative section does through its factors
    envs: dict[str, str] = {}
    for section in filter(lambda key: key.startswith("testenv:"), parser.sections()):
        if (names := env_names(section.removeprefix("testenv:"))) is None:
            return None
        for env in names:
            if envs.setdefault(env, section) != section:
                return None  # tox takes the first in file order, which reordering the sections changes
    return envs


def env_names(name: str) -> list[str] | None:
    # an open range ends at the newest Python the running tox knows, and a negation names no env of its own
    if "!" in name or _OPEN_RANGE.search(name):
        return None
    name = _CLOSED_RANGE.sub(
        lambda match: ",".join(map(str, _closed_range(int(match["start"]), int(match["end"])))), name
    )
    names: list[str] = []
    for part in filter(None, (part.strip() for part in _TOP_LEVEL_COMMA.split(name))):
        pieces = _BRACES.split(part)
        options = [[piece] if at % 2 == 0 else piece.split(",") for at, piece in enumerate(pieces)]
        names.extend("".join(option.strip() for option in chosen) for chosen in product(*options))
    return names


def _closed_range(start: int, end: int) -> range:
    step = 1 if start < end else -1
    return range(start, end + step, step)


def _bases(written: str) -> list[str] | None:
    # mirrors how tox strips comments and joins continued lines before it splits the value
    lines = (_COMMENT.sub("", line).replace("\\#", "#") for line in written.split("\n") if not line.startswith("#"))
    # tox's factor filter drops empty lines before it joins continued lines and picks the separator
    value = "\n".join(text for line in lines if (text := line.replace("\r", "")))
    if "{" in value or _FACTOR_MARKER.search(value):
        return None  # a substitution or a factor condition only tox resolves, so the env may read any section
    value = value.replace("\\\n", "")
    return [base for part in value.split("\n" if "\n" in value else ",") if (base := part.strip())]


def _section_of(envs: dict[str, str], key: str) -> str:
    # tox finds an env through the sections declaring its name before taking the key as a section name
    prefix, colon, env = key.partition(":")
    if colon and prefix != "testenv":
        return key
    return envs.get(env if colon else prefix, key)


def _chain_flags(
    chains: list[list[str]], deciding: set[str], developing: set[str], unreadable: set[str]
) -> defaultdict[str, list[bool]]:
    # for each section, whether some env must keep its true and whether some env must keep its false
    flags: defaultdict[str, list[bool]] = defaultdict(lambda: [False, False])
    for chain in chains:
        decided = False
        for name in chain:
            # a section read first decides the package, and use_develop outranks any package it sets
            flags[name][0] |= decided
            decided |= name in deciding
        develops_later = unreadable_later = False
        for name in reversed(chain):
            flags[name][0] |= unreadable_later
            # a false stops an env from reaching a section it reads later that develops
            flags[name][1] |= develops_later
            develops_later |= name in developing
            unreadable_later |= name in unreadable
    return flags


def _has_other(group: set[str], name: str) -> bool:
    return any(other != name for other in group)


def _fold(section: SectionProxy, *, keep_true: bool, keep_false: bool) -> None:
    alias = section.pop("usedevelop", None)
    fallback = alias if "use_develop" in section else None
    # tox reads use_develop before its alias usedevelop, so that value wins
    if (use_develop := to_boolean(section.pop("use_develop", alias) or "false")) == "true":
        if keep_true:
            section["use_develop"] = "true"
        else:
            section["package"] = "editable"
    elif use_develop == "false":
        if keep_false:
            section["use_develop"] = "false"
    else:  # a substitution or factor condition, only tox can resolve it
        section["use_develop"] = use_develop
        if fallback is not None:
            # tox falls back to usedevelop in an env none of the use_develop factors match
            section["usedevelop"] = fallback


_REFERENCE: Final[re.Pattern[str]] = re.compile(
    r"""
    \{
    (?: \[ [^]]* \] )?          # the section, the env's own settings without one
    (?: use_?develop | package )  # a key that decides the package
    (?: : [^}]* )?               # the default
    \}
    """,
    re.VERBOSE | re.IGNORECASE,  # the parser folds key case
)
_COMMENT: Final[re.Pattern[str]] = re.compile(r"\s*(?<!\\)#.*")
_FACTOR_MARKER: Final[re.Pattern[str]] = re.compile(r":(?:\s|$)", re.MULTILINE)
_OPEN_RANGE: Final[re.Pattern[str]] = re.compile(
    r"""
    (?<! [\w.-] ) \d+ - (?= [,}] )  # right-open: start-
    |
    (?<= [{,] ) - \d+ (?= [,}] )     # left-open: -end
    """,
    re.VERBOSE,
)
_CLOSED_RANGE: Final[re.Pattern[str]] = re.compile(
    r"""
    (?<! [\w.-] )      # an env or brace item opens a range, so py-django-4-2 stays one name
    (?P<start> \d+ )
    -
    (?P<end> \d+ )
    (?= [,}] )         # followed by the next item or the closing brace
    """,
    re.VERBOSE,
)
_TOP_LEVEL_COMMA: Final[re.Pattern[str]] = re.compile(r",(?![^{]*\})")
_BRACES: Final[re.Pattern[str]] = re.compile(r"\{([^}]+)\}")

__all__ = [
    "env_names",
    "env_sections",
    "fold_use_develop",
    "format_test_env",
]
