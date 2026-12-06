Keep `usedevelop` set to a substitution or factor-conditional value, such as `{env:DEV:false}`, as `use_develop` instead
of dropping it. When a section sets both, `use_develop` wins as it does in tox, and `usedevelop` stays beside a
`use_develop` that only tox can resolve, as the fallback for envs its factors do not cover.
