Keep factor conditions that join factors with `-`, use `{a,b}` braces or `!` negation, such as `py312-macos: osx` in
`extras` or `pass_env`, as conditions. They were split into a bare `py312-macos:` entry and an unconditional `osx`
entry, so the value applied to every env.
