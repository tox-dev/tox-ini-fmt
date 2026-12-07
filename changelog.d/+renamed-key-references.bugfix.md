Rename references such as `{[testenv]setenv}` along with the keys the formatter renames, including references with a
default (`{[testenv]passenv:NONE}`) or a key in another case. Renaming `setenv` to `set_env` left the reference behind,
which tox cannot resolve, so the formatted file failed with `invalid line '{[testenv]setenv}' in set_env`, or silently
used the default.
