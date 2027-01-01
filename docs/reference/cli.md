# CLI reference

<!-- sources: src/ponvara/__main__.py, src/ponvara/sync.py, src/ponvara/sync_github.py,
     src/ponvara/github.py, src/ponvara/push_issues.py, src/ponvara/__init__.py -->

Ponvara runs as one-shot commands scheduled by a CronJob. Each command reads configuration from
environment variables (see [Configuration](configuration.md)), does its work once, and exits.

```text
usage: ponvara [-h] [--version] {sync,sync-github,push-issues} ...
```

## Commands

### ponvara sync

Syncs Dependency-Track projects into DefectDojo via the REST API.

```bash
ponvara sync
```

Requires `DTRACK_API_KEY` and `DEFECTDOJO_TOKEN`. Reads every active project from Dependency-Track
(inactive projects are excluded), exports its findings as FPF, and reimports them into DefectDojo
under a product named after the project.

Exit codes:

- `0`: success, including skipped projects (a failed project is logged, not fatal)
- `1`: setup or fatal error (a missing token, or the project list can't be read)

### ponvara sync-github

Syncs GitHub Advanced Security findings into DefectDojo.

```bash
ponvara sync-github
```

Requires `DEFECTDOJO_TOKEN` and either `GITHUB_TOKEN` or a GitHub App (`GITHUB_APP_ID` and
`GITHUB_APP_PRIVATE_KEY`, see [GitHub App](configuration.md#github-app)). Must also set either
`GITHUB_REPOS` (explicit list) or `GITHUB_ORG` (enumerate all repositories). Reads code
scanning (SARIF), Dependabot, and secret scanning from each repository and reimports into
DefectDojo. Each feed is imported on its own, so a
failed feed is logged and skipped while the other feeds for that repository still run. When
`GITHUB_ORG` enumerates the organization, archived repositories are left out.

A feed that GitHub answers with `403` or `404` is treated as disabled (the feature isn't turned on,
or the token lacks the scope) and counted as empty, not as a failure.

Exit codes:

- `0`: success or skipped repositories
- `1`: setup or fatal error (missing token, no repos configured, or the organization's repository
  list cannot be fetched)

### ponvara push-issues

Files a GitHub issue for each new DefectDojo finding and assigns it to whoever fixes it.

```bash
ponvara push-issues
```

Requires `DEFECTDOJO_TOKEN` and either `ISSUES_GITHUB_TOKEN` (or `GITHUB_TOKEN`), a token with
Issues read and write on every repository it files into, or the GitHub App. For each DefectDojo
product whose name is a GitHub `owner/repo` (every product `sync-github` creates is), or
that `ISSUES_PRODUCT_MAP` maps to one:

1. It reads the findings that are active, not a false positive, not risk accepted and not a
   duplicate, at `ISSUES_MIN_SEVERITY` or worse (verified too, with `ISSUES_VERIFIED_ONLY`).
   It reads at most 500 findings per product, most severe first, and logs a warning when a
   product reaches that cap, so a large product loses its least severe findings, never a Critical.
2. It files them critical first, then oldest first.
3. It skips a finding already filed or linked. Each issue carries
   `<!-- ponvara:finding=<hash> -->` and the `ponvara` label, and open and closed issues both
   count, so a finding that was fixed or dismissed is never filed again.
4. It files one issue per security issue. A finding that shares a vulnerability id (a CVE, a
   GHSA or another alias) with an open Ponvara issue on the repository is linked to that issue
   instead: an "Also found" line is appended to the issue, and the finding gets a note.
5. It stops filing at `ISSUES_MAX_OPEN_PER_REPO` open Ponvara issues on a repository, at
   `ISSUES_MAX_NEW_PER_REPO_PER_DAY` issues opened there in the last 24 hours, and at
   `ISSUES_MAX_PER_RUN` new issues in one run. Linking isn't capped.
6. With `ISSUES_REPOS` set, it files only in those repositories and leaves every other product
   alone.
7. It assigns each issue to `ISSUES_ASSIGNEES` and adds a note with the issue's link to the finding.
8. It closes an open issue once every finding it tracks is read back from DefectDojo and is
   inactive, before it counts the open issues, so the slot frees in the same run. See
   [When Ponvara closes an issue](issue-format.md#when-ponvara-closes-an-issue).

The issue quotes the scanner's description and mitigation as data, gives the severity, file, CWE
and DefectDojo link, and carries the finding's SLA date as `<!-- ponvara:sla=YYYY-MM-DD -->` so the
assignee can see the deadline without reading DefectDojo. Products that map to no repository are
left alone. A product or finding that fails is logged and skipped. The full issue layout is in
[Issue format](issue-format.md), and the step-by-step setup in
[File issues for findings](../guides/file-issues-for-findings.md).

Exit codes:

- `0`: success, including skipped products or findings
- `1`: setup or fatal error (missing token, an `ISSUES_MIN_SEVERITY` that isn't one of
  `critical`, `high`, `medium`, `low` or `info`, a cap below 1, or the product list can't be
  read)

### Global options

```bash
ponvara --version
```

Prints `ponvara <version>` and exits. The version is the package's `__version__` (`0.1.0`),
which isn't the release tag the image was published under.

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Success (all or partial runs; per-source failures are logged, not fatal) |
| `1` | Setup or fatal network error (missing token, source unreachable) |
| `2` | Usage error: no command, or an unknown one (printed by argparse) |

## Logging

Every command logs to stderr with the prefix `ponvara:` at `INFO` level by default. Run via
`docker run` or `kubectl logs` to capture output.

Each run ends with a summary line. `sync` prints `done: 2 synced, 0 skipped`. `sync-github` prints
`done: 5 imported, 0 skipped, 3 empty`, where `empty` counts feeds that were disabled or had nothing
to report. `push-issues` ends with a line of this shape:

```text
done: 1 issue(s) filed, 0 finding(s) linked to an open issue, 0 issue(s) closed with no active finding, 0 withdrawn finding(s) dismissed, 0 skipped, 1 product(s) mapped
```

Every log message and what to do about it is in [Troubleshooting](../operations/troubleshooting.md).
