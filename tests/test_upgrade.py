from __future__ import annotations

from typing import TYPE_CHECKING

from tox_ini_fmt.formatter import format_tox_ini

if TYPE_CHECKING:
    from pathlib import Path


def test_upgrade_tox_section(tox_ini: Path) -> None:
    tox_ini.write_text("[tox]\nenvlist =\n test", encoding="utf-8")
    outcome = format_tox_ini(tox_ini)
    assert outcome == "[tox]\nrequires =\n    tox>=4.2\nenv_list =\n    test\n"


def test_upgrade_renames_references(tox_ini: Path) -> None:
    tox_ini.write_text(
        "[tox]\nenvlist = a\n[testenv]\nsetenv =\n A=1\npassenv = B\n"
        "[testenv:a]\nsetenv =\n {[testenv]setenv}\n C=2\npassenv = {[testenv]passenv:NONE}\ndepends = {[tox]ENVLIST}\n"
        "[base]\nsetenv = {[testenv]setenv}\ndescription = \\{[testenv]setenv} \\\\{[testenv]setenv}\n",
        encoding="utf-8",
    )
    outcome = format_tox_ini(tox_ini)
    assert outcome == (
        "[tox]\nrequires =\n    tox>=4.2\nenv_list =\n    a\n\n"
        "[testenv]\npass_env =\n    B\nset_env =\n    A = 1\n\n"
        "[testenv:a]\npass_env =\n    {[testenv]pass_env:NONE}\nset_env =\n    {[testenv]set_env}\n    C = 2\n"
        "depends =\n    {[tox]env_list}\n\n"
        "[base]\nsetenv = {[testenv]set_env}\ndescription = \\{[testenv]setenv} \\\\{[testenv]set_env}\n"
    )
