# Brimyr

<!-- sources: .github/workflows/quality.yml, pyproject.toml -->

[Brimyr](https://github.com/MagmaMoose/brimyr) is the quality gate: it measures test coverage of
the lines a pull request changes (patch coverage) and blocks the merge below a threshold. Its
only link to Ponvara is that it gates Ponvara's own pull requests. Brimyr's results stay on the
pull request and never reach DefectDojo, so Ponvara never reads them and never files an issue
for them.

Counterpart page: [Ponvara, from Brimyr's side](https://docs.magmamoose.com/brimyr/integrations/ponvara/).

## What crosses the boundary

`.github/workflows/quality.yml`, provisioned by [Caldrith](caldrith.md), runs Brimyr on every
pull request:

```yaml
jobs:
  brimyr:
    runs-on: ubuntu-latest
    steps:
      - uses: magmamoose/brimyr@f688e110f5d88cedfa1458ac6ae1c2197c6e7aca # v1.12.2
        with:
          pr_comment: 'true'
          token_broker_url: https://broker-brimyr.magmamoose.com
```

| Ponvara provides | Brimyr does with it |
| --- | --- |
| the `tests/` suite, run with pytest (`[tool.pytest.ini_options]` in `pyproject.toml`) | installs the test dependencies, runs the suite with coverage |
| the pull request's diff | measures coverage of the changed lines against the default threshold of 80% |
| | reports the `brimyr` check and posts one patch-coverage comment, updated in place |

The tests mock every HTTP call, so they need no DefectDojo, Dependency-Track or GitHub. See
[Development](../contributing/development.md) to run them locally.

## When one side is missing or fails

- **Patch coverage below 80%:** the `brimyr` check fails. Add tests for the changed lines.
- **No Brimyr:** pull requests aren't gated on coverage. Ponvara's runtime isn't affected.
