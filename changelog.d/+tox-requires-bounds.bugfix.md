Raise the `tox` requirement in `requires` to the 4.2 minimum when it also has an upper bound, such as `tox>=3,<5`, and
keep its upper bound, extras and markers when raising it. A `tox @ <url>` requirement is left as written.
