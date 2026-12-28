from __future__ import annotations

from textwrap import dedent, indent
from typing import TYPE_CHECKING

import pytest
from tox.run import setup_state

from tox_ini_fmt.formatter import _environment, format_tox_ini  # ruff:ignore[import-private-name] # spied to bound the work

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_mock import MockerFixture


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
    ("env", "expected"),
    [
        pytest.param("alldeps-macos", {"osx-platform", "posix-extra"}, id="joined"),
        pytest.param("mssql-py311", {"mssql-pymssql", "posix-extra"}, id="braces"),
        pytest.param("windows", set(), id="no-match"),
    ],
)
def test_resolved_extras(tox_ini: Path, env: str, expected: set[str]) -> None:
    source = dedent("""\
        [testenv]
        extras =
            alldeps-macos: osx_platform
            mssql-py{38,39,310,311,312,313}: mssql_pymssql
            !windows: posix_extra
    """)
    args = ["c", "-c", str(tox_ini), "-e", env]
    tox_ini.write_text(source, encoding="utf-8")
    assert setup_state(args).envs[env].conf["extras"] == expected
    tox_ini.write_text(format_tox_ini(source), encoding="utf-8")
    assert setup_state(args).envs[env].conf["extras"] == expected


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


@pytest.mark.parametrize(
    ("base", "env", "expected"),
    [
        pytest.param(
            "usedevelop = true",
            "usedevelop = false",
            dedent(
                """\
                [testenv]
                use_develop = true

                [testenv:a]
                use_develop = false
                """
            ),
            id="env-false-over-true",
        ),
        pytest.param(
            "use_develop = {env:DEV:true}",
            "usedevelop = false",
            dedent(
                """\
                [testenv]
                use_develop = {env:DEV:true}

                [testenv:a]
                use_develop = false
                """
            ),
            id="env-false-over-substitution",
        ),
        pytest.param(
            "usedevelop = true",
            "package = wheel",
            dedent(
                """\
                [testenv]
                use_develop = true

                [testenv:a]
                package = wheel
                """
            ),
            id="env-package-under-true",
        ),
        pytest.param(
            "usedevelop = true",
            "deps = x",
            dedent(
                """\
                [testenv]
                package = editable

                [testenv:a]
                deps =
                    x
                """
            ),
            id="true-not-overridden",
        ),
        pytest.param(
            "usedevelop = false",
            "usedevelop = false",
            dedent(
                """\
                [testenv]

                [testenv:a]
                """
            ),
            id="false-everywhere",
        ),
    ],
)
def test_use_develop_keeps_what_an_env_inherits(base: str, env: str, expected: str) -> None:
    result = format_tox_ini(f"[testenv]\n{base}\n[testenv:a]\n{env}\n")
    assert result == f"[tox]\nrequires =\n    tox>=4.2\n\n{expected}"


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param(
            dedent(
                """\
                [testenv:a]
                usedevelop = true
                [testenv:b]
                base = a
                usedevelop = false
                """
            ),
            dedent(
                """\
                [testenv:a]
                use_develop = true

                [testenv:b]
                use_develop = false
                base = a
                """
            ),
            id="env-false-over-an-env-base",
        ),
        pytest.param(
            dedent(
                """\
                [testenv:a]
                usedevelop = true
                [testenv:b]
                base = testenv:a
                package = wheel
                """
            ),
            dedent(
                """\
                [testenv:a]
                use_develop = true

                [testenv:b]
                package = wheel
                base = testenv:a
                """
            ),
            id="env-package-under-an-env-base",
        ),
        pytest.param(
            dedent(
                """\
                [testenv:a]
                usedevelop = false
                [testenv]
                usedevelop = true
                use_develop = false
                """
            ),
            dedent(
                """\
                [testenv]

                [testenv:a]
                """
            ),
            id="base-use-develop-wins-over-its-alias",
        ),
        pytest.param(
            dedent(
                """\
                [testenv:e]
                usedevelop = false
                [testenv:n]
                usedevelop = true
                [testenv:h]
                base = testenv:e, testenv:n
                """
            ),
            dedent(
                """\
                [testenv:e]
                use_develop = false

                [testenv:n]
                use_develop = true

                [testenv:h]
                base = testenv:e, testenv:n
                """
            ),
            id="false-read-before-a-base-that-develops",
        ),
        pytest.param(
            dedent(
                """\
                [testenv]
                usedevelop = false
                [testenv:n]
                usedevelop = true
                [testenv:h]
                base = testenv, testenv:n
                """
            ),
            dedent(
                """\
                [testenv]
                use_develop = false

                [testenv:n]
                use_develop = true

                [testenv:h]
                base = testenv, testenv:n
                """
            ),
            id="testenv-false-read-first",
        ),
        pytest.param(
            dedent(
                """\
                [vars]
                b = testenv:x
                [testenv:x]
                usedevelop = true
                [testenv:a]
                base = {[vars]b}
                usedevelop = false
                """
            ),
            dedent(
                """\
                [testenv:x]
                use_develop = true

                [testenv:a]
                use_develop = false
                base = {[vars]b}

                [vars]
                b = testenv:x
                """
            ),
            id="base-only-tox-expands",
        ),
        pytest.param(
            dedent(
                """\
                [testenv:py{310,311}]
                usedevelop = true
                [testenv:a]
                base = py310
                package = wheel
                """
            ),
            dedent(
                """\
                [testenv:py{310,311}]
                use_develop = true

                [testenv:a]
                package = wheel
                base = py310
                """
            ),
            id="base-names-an-env-of-a-generative-section",
        ),
        pytest.param(
            dedent(
                """\
                [testenv:dev-{a,b}]
                usedevelop = true
                [testenv:c]
                base = testenv:dev-a
                usedevelop = false
                """
            ),
            dedent(
                """\
                [testenv:dev-{a,b}]
                use_develop = true

                [testenv:c]
                use_develop = false
                base = testenv:dev-a
                """
            ),
            id="base-names-a-generative-env-with-its-prefix",
        ),
        pytest.param(
            dedent(
                """\
                [testenv:py3{12-10}]
                usedevelop = true
                [testenv:a]
                base = py311
                package = wheel
                """
            ),
            dedent(
                """\
                [testenv:py3{12-10}]
                use_develop = true

                [testenv:a]
                package = wheel
                base = py311
                """
            ),
            id="base-names-an-env-of-a-range",
        ),
        pytest.param(
            dedent(
                """\
                [testenv:py3{12-}]
                usedevelop = true
                [testenv:a]
                base = py313
                package = wheel
                """
            ),
            dedent(
                """\
                [testenv:py3{12-}]
                use_develop = true

                [testenv:a]
                package = wheel
                base = py313
                """
            ),
            id="open-range-only-tox-expands",
        ),
        pytest.param(
            dedent(
                """\
                [testenv:x]
                usedevelop = true
                [testenv:{!a,b}]
                base = x
                package = wheel
                """
            ),
            dedent(
                """\
                [testenv:x]
                use_develop = true

                [testenv:{!a,b}]
                package = wheel
                base = x
                """
            ),
            id="negated-section-name",
        ),
        pytest.param(
            dedent(
                """\
                [testenv:x]
                usedevelop = true
                [testenv:py310]
                base = py310: x
                package = wheel
                """
            ),
            dedent(
                """\
                [testenv:x]
                use_develop = true

                [testenv:py310]
                package = wheel
                base = py310: x
                """
            ),
            id="factor-conditional-base",
        ),
        pytest.param(
            dedent(
                """\
                [other:x]
                usedevelop = true
                [testenv:a]
                base = other:x
                usedevelop = false
                """
            ),
            dedent(
                """\
                [testenv:a]
                use_develop = false
                base = other:x

                [other:x]
                usedevelop = true
                """
            ),
            id="base-names-a-section-of-another-kind",
        ),
        pytest.param(
            dedent(
                """\
                [testenv:a]
                usedevelop = true
                [testenv:b]
                base = a  # share a
                usedevelop = false
                """
            ),
            dedent(
                """\
                [testenv:a]
                use_develop = true

                [testenv:b]
                use_develop = false
                base = a  # share a
                """
            ),
            id="base-with-a-comment",
        ),
        pytest.param(
            dedent(
                """\
                [testenv:ab]
                usedevelop = true
                [testenv:c]
                base = a\\
                  b
                usedevelop = false
                """
            ),
            dedent(
                """\
                [testenv:ab]
                use_develop = true

                [testenv:c]
                use_develop = false
                base = a\\
                    b
                """
            ),
            id="base-continued-on-the-next-line",
        ),
        pytest.param(
            dedent(
                """\
                [testenv]
                use_develop = {env:DEV:sometimes}
                [testenv:a]
                usedevelop = true
                """
            ),
            dedent(
                """\
                [testenv]
                use_develop = {env:DEV:sometimes}

                [testenv:a]
                use_develop = true
                """
            ),
            id="true-before-a-value-tox-cannot-read-as-boolean",
        ),
        pytest.param(
            dedent(
                """\
                [testenv:a]
                usedevelop = true
                [testenv:c]
                base =
                    a, b
                usedevelop = false
                """
            ),
            dedent(
                """\
                [testenv:a]
                use_develop = true

                [testenv:c]
                use_develop = false
                base =
                    a, b
                """
            ),
            id="base-on-its-own-line-split-by-commas",
        ),
        pytest.param(
            dedent(
                """\
                [testenv:py3{10}]
                base = x
                usedevelop = false
                [testenv:x]
                usedevelop = true
                [testenv:py310]
                deps = y
                """
            ),
            dedent(
                """\
                [testenv:py3{10}]
                use_develop = false
                base = x

                [testenv:x]
                use_develop = true

                [testenv:py310]
                deps =
                    y
                """
            ),
            id="env-declared-by-two-sections",
        ),
    ],
)
def test_use_develop_follows_the_base_setting(source: str, expected: str) -> None:
    assert format_tox_ini(source) == f"[tox]\nrequires =\n    tox>=4.2\n\n{expected}"


@pytest.mark.parametrize(
    "reference",
    [
        pytest.param("{[testenv:x]usedevelop}", id="section-alias"),
        pytest.param("{[testenv:z]use_develop:false}", id="setting-with-default"),
        pytest.param("{[testenv:z]package}", id="package"),
        pytest.param("{use_develop}", id="own-setting"),
        pytest.param("{[testenv:x]UseDevelop:false}", id="key-in-another-case"),
    ],
)
def test_use_develop_stays_while_a_value_references_it(reference: str) -> None:
    source = f"[testenv:x]\nusedevelop = true\n[testenv:y]\ndescription = {reference}\n"
    expected = f"[testenv:x]\nusedevelop = true\n\n[testenv:y]\ndescription = {reference}\n"
    assert format_tox_ini(source) == f"[tox]\nrequires =\n    tox>=4.2\n\n{expected}"


@pytest.mark.parametrize(
    ("use_develop", "calls"),
    [
        pytest.param(
            dedent(
                """
                usedevelop = true"""
            ),
            1,
            id="once-per-file",
        ),
        pytest.param("", 0, id="never-without-usedevelop"),
    ],
)
def test_use_develop_reads_the_sections_once(mocker: MockerFixture, use_develop: str, calls: int) -> None:
    spy = mocker.spy(_environment, "_lookup_chains")
    format_tox_ini("".join(f"[testenv:e{at}]\nbase = e{at - 1}{use_develop}\n" for at in range(50)))
    assert spy.call_count == calls


@pytest.mark.parametrize(
    ("commands", "expected"),
    [
        pytest.param(
            "echo foo\\\n  echo bar",
            "echo foo\\\n      echo bar",
            id="no-space-before-backslash",
        ),
        pytest.param(
            "echo foo\\\\\n  echo bar",
            "echo foo\\\\\n      echo bar",
            id="escaped-backslash-no-space",
        ),
        pytest.param(
            "echo foo \\\n  echo bar",
            "echo foo \\\n      echo bar",
            id="space-before-backslash-kept",
        ),
        pytest.param(
            "echo foo\\\\\n  echo bar\\\n  echo baz",
            "echo foo\\\\\n      echo bar\\\n      echo baz",
            id="chained-continuations",
        ),
    ],
)
def test_commands_keep_whitespace_before_continuation(commands: str, expected: str) -> None:
    source = f"[testenv]\ncommands =\n{indent(commands, '  ')}\n"
    outcome = format_tox_ini(source)
    assert outcome == f"[tox]\nrequires =\n    tox>=4.2\n\n[testenv]\ncommands =\n    {expected}\n"
