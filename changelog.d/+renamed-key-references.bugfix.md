Rename references such as `{[testenv]setenv}` along with the keys they point to. Renaming `setenv` to `set_env` left the
reference behind, which tox cannot resolve, so the formatted file failed with
`invalid line '{[testenv]setenv}' in set_env`.
