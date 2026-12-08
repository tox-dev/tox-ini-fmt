Keep the package each env builds when rewriting `usedevelop`, following the order in which an env reads its own section,
`[testenv]` and the sections its `base` setting names, generative sections included. A `true` stays as
`use_develop = true` while an env reads a section that sets `package` or `usedevelop` before it, or one after it whose
`usedevelop` tox cannot read as a boolean, and a `false` stays while an env reads a section that develops after it, so
formatting no longer turns an env that built an sdist into an editable one. A file with a substitution reading
`usedevelop`, `use_develop` or `package`, or with two sections declaring the same env, keeps every `usedevelop` as
written.
