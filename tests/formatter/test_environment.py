from __future__ import annotations

from textwrap import dedent, indent
from typing import TYPE_CHECKING

import pytest

from tox_ini_fmt.formatter import format_tox_ini

if TYPE_CHECKING:
    from pathlib import Path


def test_no_tox_section(tox_ini: Path) -> None:
    tox_ini.write_text("", encoding="utf-8")
    assert format_tox_ini(tox_ini) == "[tox]\nrequires =\n    tox>=4.2\n"


def test_format_test_env(tox_ini: Path) -> None:
    content = dedent(
        """
    package = editable
    skip_install =\tFalse
    parallel_show_output = false
    commands = \te
      \tf  \\
      \t \\
      \t g
    extras = \tc,d
    description = \tdesc\t
    deps = \tb\t
      \ta\t
    base_python=\tpython3.8\t
    pass_env=z y x
    setenv= C=D
            E =F

            file|path/to/envfile
            A = B
    """,
    ).strip()
    tox_ini.write_text(f"[testenv]\n{content}", encoding="utf-8")
    outcome = format_tox_ini(tox_ini)
    expected = dedent(
        """
        [tox]
        requires =
            tox>=4.2

        [testenv]
        description = desc
        base_python = python3.8
        package = editable
        skip_install = false
        deps =
            a
            b
        extras =
            c
            d
        parallel_show_output = false
        pass_env =
            x
            y
            z
        set_env =
            A = B
            C = D
            E = F
            file|path/to/envfile
        commands =
            e
            f \\
              g
        """,
    ).lstrip()
    assert outcome == expected


@pytest.mark.parametrize(
    ("arg", "output"),
    [
        pytest.param("", "", id="empty"),
        pytest.param("\t", "", id="tab"),
        pytest.param("\n", "", id="newline"),
        pytest.param("a", "\na", id="single"),
        pytest.param(" a ", "\na", id="stripped"),
        pytest.param("b,a", "\na\nb", id="comma-sorted"),
        pytest.param("a,b", "\na\nb", id="comma-already-sorted"),
        pytest.param("b\n  a,c", "\na\nb\nc", id="multi-line-merged"),
        pytest.param("c\n  c,c", "\nc", id="duplicates-removed"),
        pytest.param(
            "\n b\n a\n a: b\n b: c\n a,b: g\n b, a: h\n ",
            "\na\nb\na: b\nb: c\na, b: g\na, b: h",
            id="conditional-factors",
        ),
        pytest.param("\n a\n alldeps-macos: osx", "\na\nalldeps-macos: osx", id="conditional-factors-joined"),
        pytest.param("\n a\n py{38,39}-db: b", "\na\npy{38,39}-db: b", id="conditional-factors-braces"),
        pytest.param("\n a\n !py38: b", "\na\n!py38: b", id="conditional-factors-negated"),
        pytest.param("\n x-{b,a},c: d\n py3.12: e", "\npy3.12: e\nc, x-{b,a}: d", id="conditional-factors-mixed"),
        pytest.param("\n a\n py3*: b", "\na\npy3*: b", id="conditional-factors-glob"),
        pytest.param("\n {env:EXTRA}\n a", "\na\n{env:EXTRA}", id="substitution-with-colon"),
        pytest.param("\n a\n py38:x", "\na\npy38:x", id="colon-without-space"),
        pytest.param(
            "\n c,d-{x,y}: z\n py{38, 39}-db: b", "\npy{38, 39}-db: b\nc, d-{x,y}: z", id="spaced-braces-one-group"
        ),
    ],
)
def test_extras(arg: str, output: str) -> None:
    result = format_tox_ini(f"[testenv]\nextras = {arg}\n")
    assert result == f"[tox]\nrequires =\n    tox>=4.2\n\n[testenv]\nextras ={indent(output, '    ')}\n"


@pytest.mark.parametrize(
    ("key", "before", "pre", "post", "expected"),
    [
        pytest.param(
            "set_env",
            "\n    A = B",
            "C=D",
            "E=F",
            "\n    {[testenv:x]X}\n    {[testenv]set_env}\n    C = D\n    E = F",
            id="setenv",
        ),
        pytest.param(
            "pass_env",
            "\n    A",
            "C",
            "E",
            "\n    {[testenv:x]X}\n    {[testenv]pass_env}\n    C\n    E",
            id="pass_env",
        ),
        pytest.param(
            "deps",
            "\n    A",
            "C",
            "B",
            "\n    {[testenv:x]X}\n    {[testenv]deps}\n    B\n    C",
            id="deps",
        ),
        pytest.param(
            "extras",
            "\n    A",
            "B",
            "C",
            "\n    {[testenv:x]X}\n    {[testenv]extras}\n    B\n    C",
            id="extras",
        ),
    ],
)
def test_format_test_env_ref(  # ruff:ignore[too-many-arguments] # fixtures and parametrized cases add arguments
    tox_ini: Path,
    key: str,
    before: str,
    pre: str,
    post: str,
    expected: str,
) -> None:
    text = f"[testenv]\n{key}={before}\n[testenv:py]\n{key}=\n {pre}\n {{[testenv:x]X}}\n {{[testenv]{key}}}\n {post}\n"
    tox_ini.write_text(text, encoding="utf-8")
    outcome = format_tox_ini(tox_ini)
    expected = f"[tox]\nrequires =\n    tox>=4.2\n\n[testenv]\n{key} ={before}\n\n[testenv:py]\n{key} ={expected}\n"
    assert outcome == expected


def test_fail_on_bad_set_env(tox_ini: Path) -> None:
    tox_ini.write_text("[testenv]\nsetenv = A", encoding="utf-8")
    with pytest.raises(RuntimeError, match="invalid line A in setenv"):
        format_tox_ini(tox_ini)


def test_deps_conditional() -> None:
    result = format_tox_ini(
        "[testenv]\ndeps =\n    coverage,codecov: coverage\n    codecov: codecov"
        "\n    -r{toxinidir}/test-requirements.txt\n    -r{toxinidir}/dev-requirements.txt"
        "\n    virtue\n    b",
    )
    assert result == (
        "[tox]\nrequires =\n    tox>=4.2\n\n[testenv]\ndeps ="
        "\n    -r{toxinidir}/dev-requirements.txt\n    -r{toxinidir}/test-requirements.txt"
        "\n    b\n    virtue\n    codecov: codecov\n    codecov, coverage: coverage\n"
    )


def test_deps_url_not_split_as_conditional() -> None:
    result = format_tox_ini(
        "[testenv]\ndeps =\n    https://releases.wagtail.org/nightly/dist/latest.whl"
        "\n    git+https://github.com/x/y.git\n    pytest>=7",
    )
    assert result == (
        "[tox]\nrequires =\n    tox>=4.2\n\n[testenv]\ndeps ="
        "\n    git+https://github.com/x/y.git\n    https://releases.wagtail.org/nightly/dist/latest.whl"
        "\n    pytest>=7\n"
    )


def test_python_req_sort_by_name() -> None:
    result = format_tox_ini("[testenv]\ndeps =\n    pytest-cov\n    pytest\n    pytest-magic>=1\n    pytest>=1")
    assert result == (
        "[tox]\nrequires =\n    tox>=4.2\n\n[testenv]\ndeps ="
        "\n    pytest\n    pytest>=1\n    pytest-cov\n    pytest-magic>=1\n"
    )


def test_depends_ordering(tox_ini: Path) -> None:
    tox_ini.write_text("[testenv]\ndepends =\n py311\n py312\n py39\n p310", encoding="utf-8")
    outcome = format_tox_ini(tox_ini)
    msg = "[tox]\nrequires =\n    tox>=4.2\n\n[testenv]\ndepends =\n    py312\n    py311\n    py39\n    p310\n"
    assert outcome == msg


@pytest.mark.parametrize(
    "key",
    [
        pytest.param("usedevelop", id="usedevelop"),
        pytest.param("use_develop", id="use-develop"),
    ],
)
def test_use_develop_upgrade(tox_ini: Path, key: str) -> None:
    text = f"""\
    [tox]
    requires =
        tox>=4.2
    [testenv]
    {key} = true
    """
    tox_ini.write_text(dedent(text), encoding="utf-8")
    outcome = format_tox_ini(tox_ini)
    expected = """\
    [tox]
    requires =
        tox>=4.2

    [testenv]
    package = editable
    """
    result = dedent(expected)
    assert outcome == result


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param("1", " true", id="one"),
        pytest.param("yes", " true", id="yes"),
        pytest.param("on", " true", id="on"),
        pytest.param("0", " false", id="zero"),
        pytest.param("No", " false", id="no"),
        pytest.param("OFF", " false", id="off"),
        pytest.param("{env:RECREATE:false}", " {env:RECREATE:false}", id="substitution-kept"),
        pytest.param("\n  py39: true\n  py38: false", "\n    py39: true\n    py38: false", id="conditional-kept"),
    ],
)
def test_test_env_boolean(value: str, expected: str) -> None:
    result = format_tox_ini(f"[testenv]\nrecreate = {value}\n")
    assert result == f"[tox]\nrequires =\n    tox>=4.2\n\n[testenv]\nrecreate ={expected}\n"


@pytest.mark.parametrize("value", ["yes", "1", "on"])
def test_use_develop_truthy_upgrade(value: str) -> None:
    result = format_tox_ini(f"[testenv]\nusedevelop = {value}\n")
    assert result == "[tox]\nrequires =\n    tox>=4.2\n\n[testenv]\npackage = editable\n"


@pytest.mark.parametrize(
    ("key", "value"),
    [
        pytest.param("usedevelop", " {env:DEV:false}", id="usedevelop-substitution"),
        pytest.param("use_develop", " {env:DEV:true}", id="use-develop-substitution"),
        pytest.param("usedevelop", "\n    py39: true\n    py38: false", id="factor-conditional"),
    ],
)
def test_use_develop_resolved_by_tox_kept(key: str, value: str) -> None:
    result = format_tox_ini(f"[testenv]\n{key} ={value}\n")
    assert result == f"[tox]\nrequires =\n    tox>=4.2\n\n[testenv]\nuse_develop ={value}\n"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param("false", "", id="false"),
        pytest.param("true", "package = editable\n", id="true"),
        pytest.param("{env:B}", "use_develop = {env:B}\nusedevelop = {env:A}\n", id="substitution"),
        pytest.param(
            "\n    py38: false", "use_develop =\n    py38: false\nusedevelop = {env:A}\n", id="factor-keeps-fallback"
        ),
    ],
)
def test_use_develop_wins_over_usedevelop(value: str, expected: str) -> None:
    result = format_tox_ini(f"[testenv]\nusedevelop = {{env:A}}\nuse_develop = {value}\n")
    assert result == f"[tox]\nrequires =\n    tox>=4.2\n\n[testenv]\n{expected}"
