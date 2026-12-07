Keep factor conditions that join factors with `-`, use `{a,b}` braces, `!` negation or globs, such as `py312-macos: osx`
in `extras` or `pass_env`, as conditions. They were split into a bare `py312-macos:` entry and an unconditional `osx`
entry, so the value applied to every env. As in tox, only a colon followed by whitespace or the line end starts a
condition, so `{env:EXTRA}` stays one value.
