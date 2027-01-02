from __future__ import annotations

from textwrap import dedent
from typing import TYPE_CHECKING

import pytest

from tox_ini_fmt.cli import ToxIniFmtNamespace
from tox_ini_fmt.formatter import format_tox_ini

if TYPE_CHECKING:
    from pathlib import Path


def test_section_order_expands_brace_env_list() -> None:
    result = format_tox_ini(
        "[tox]\nenv_list = {py38,py37}-{,magic}\n"
        "[testenv:py37-magic]\na = 1\n"
        "[testenv:py38-magic]\na = 2\n"
        "[testenv:py37]\na = 3\n"
        "[testenv:py38]\na = 4\n",
    )
    assert result == (
        "[tox]\nrequires =\n    tox>=4.2\nenv_list =\n    {py38, py37}-{, magic}\n\n"
        "[testenv:py38]\na = 4\n\n"
        "[testenv:py38-magic]\na = 2\n\n"
        "[testenv:py37]\na = 3\n\n"
        "[testenv:py37-magic]\na = 1\n"
    )


@pytest.mark.parametrize(
    "lint_section",
    [
        pytest.param("[testenv:lint]\n", id="unique"),
        pytest.param("[testenv:{lint,lint}]\n", id="repeat-within-section"),
    ],
)
def test_section_order_expands_prefixed_brace_env_list(lint_section: str) -> None:
    result = format_tox_ini(
        dedent("""
            [tox]
            env_list = py3{10,11}
            [testenv:py310]
            a = 1
            [testenv:py311]
            a = 2
            """).lstrip()
        + lint_section,
    )
    expected = dedent("""
        [tox]
        requires =
            tox>=4.2
        env_list =
            py3{11, 10}

        [testenv:py311]
        a = 2

        [testenv:py310]
        a = 1
        """).lstrip()
    assert result == f"{expected}\n{lint_section}"


def test_section_order_expands_prefixed_brace_range() -> None:
    result = format_tox_ini(
        dedent("""
            [tox]
            env_list = py3{10-12}
            [testenv:py310-12]
            [testenv:py310]
            [testenv:py312]
            """).lstrip(),
    )
    assert [line for line in result.splitlines() if line.startswith("[testenv:")] == [
        "[testenv:py312]",
        "[testenv:py310]",
        "[testenv:py310-12]",
    ]


def test_section_order_expands_many_brace_groups() -> None:
    generator = "-".join(["{factor}"] * 1100 + ["py311"])
    env_name = generator.replace("{", "").replace("}", "")
    result = format_tox_ini(
        f"[tox]\nenv_list = {generator}, lint\n[testenv:lint]\n[testenv:{env_name}]\n",
    )
    assert [line for line in result.splitlines() if line.startswith("[testenv:")] == [
        f"[testenv:{env_name}]",
        "[testenv:lint]",
    ]


def test_section_order_preserves_first_matching_section() -> None:
    result = format_tox_ini(
        dedent("""
            [tox]
            env_list = py3{10,11}
            [testenv:py3{10,11}]
            description = common
            [testenv:py311]
            description = override
            """).lstrip(),
    )
    assert [line for line in result.splitlines() if line.startswith("[testenv:")] == [
        "[testenv:py3{10,11}]",
        "[testenv:py311]",
    ]


def test_section_order(tox_ini: Path) -> None:
    tox_ini.write_text(
        dedent(
            """
        [testenv:py37]
        c = d
        [testenv]
        a = b
        [testenv:dev]
        g = h

        [magic]
        i = j
        [tox]
        env_list = py38,py37
        e = f

        """,
        ),
        encoding="utf-8",
    )
    result = format_tox_ini(tox_ini)

    expected = dedent(
        """
        [tox]
        requires =
            tox>=4.2
        env_list =
            py38
            py37
        e = f

        [testenv]
        a = b

        [testenv:py37]
        c = d

        [testenv:dev]
        g = h

        [magic]
        i = j
    """,
    ).lstrip()
    assert result == expected


def test_pin_missing(tox_ini: Path) -> None:
    tox_ini.write_text("[tox]\nenv_list=py", encoding="utf-8")

    with pytest.raises(RuntimeError, match=r"missing tox environment\(s\) to pin missing_1, missing_2"):
        format_tox_ini(tox_ini, ToxIniFmtNamespace(pin_toxenvs=["missing_1", "missing_2"]))


def test_pin(tox_ini: Path) -> None:
    tox_ini.write_text(
        "[tox]\nenv_list=py38,pkg,py,py39,pypy3,pypy,pin,extra\n"
        "[testenv:py38]\ne=f\n"
        "[testenv:pkg]\nc=d\n"
        "[testenv:py]\ng=h\n"
        "[testenv:py39]\ni=j\n"
        "[testenv:pypy3]\nk=l\n"
        "[testenv:pypy]\nm=n\n"
        "[testenv:pin]\na=b\n"
        "[testenv:extra]\no=p\n",
        encoding="utf-8",
    )
    result = format_tox_ini(tox_ini, ToxIniFmtNamespace(pin_toxenvs=["pin", "pkg"]))

    expected = dedent(
        """
        [tox]
        requires =
            tox>=4.2
        env_list =
            pin
            pkg
            py39
            py38
            py
            pypy3
            pypy
            extra

        [testenv:pin]
        a = b

        [testenv:pkg]
        c = d

        [testenv:py39]
        i = j

        [testenv:py38]
        e = f

        [testenv:py]
        g = h

        [testenv:pypy3]
        k = l

        [testenv:pypy]
        m = n

        [testenv:extra]
        o = p
    """,
    ).lstrip()
    assert result == expected


@pytest.mark.parametrize(
    ("source", "kept"),
    [
        pytest.param(
            "[pytest]\nDJANGO_SETTINGS_MODULE = settings\n",
            "[pytest]\nDJANGO_SETTINGS_MODULE = settings\n",
            id="pytest",
        ),
        pytest.param(
            "[base]\nDeps = pytest\n[testenv]\ndeps = {[base]Deps}\n",
            "[base]\nDeps = pytest\n",
            id="referenced-section",
        ),
        pytest.param(
            "[DEFAULT]\nName = a\n[other]\nName = b\n",
            "[other]\nName = b\n",
            id="overrides-default",
        ),
        pytest.param(
            "[DEFAULT]\na = 1\n[pytest]\nName = b\n[DEFAULT]\nc = 2\n",
            "[pytest]\nName = b\n",
            id="repeated-default",
        ),
    ],
)
def test_other_sections_keep_key_case(source: str, kept: str) -> None:
    assert kept in format_tox_ini(source)
