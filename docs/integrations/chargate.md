# Chargate

<!-- sources: src/ponvara/sync.py, src/ponvara/sync_github.py, src/ponvara/github.py,
     src/ponvara/push_issues.py, .github/workflows/security.yml -->

[Chargate](https://github.com/MagmaMoose/chargate) is the security gate that runs on pull
requests: it scans a change and blocks it on new findings. Ponvara never calls Chargate, and
Chargate never calls Ponvara. They meet in three shared places: Dependency-Track, GitHub code
scanning and DefectDojo.

Counterpart page: [Ponvara, from Chargate's side](https://docs.magmamoose.com/chargate/integrations/ponvara/).

## What crosses the boundary

| Path | Chargate writes | Ponvara reads | Result in DefectDojo |
| --- | --- | --- | --- |
| Source SBOM | a CycloneDX BOM to Dependency-Track, project `dependency_track_project_name` (default `${{ github.repository }}`, so `owner/repo`), version `dependency_track_project_version` (default `${{ github.ref_name }}`), tag `repo:<name>` | `ponvara sync` exports the project's findings as FPF | product `owner/repo`, engagement `DD_ENGAGEMENT` (`Dependency Track`) |
| Code scanning | the full SARIF to GitHub code scanning (`upload_github_sarif`, default `true`) | `ponvara sync-github` takes the newest code-scanning analysis in the repository | product `owner/repo`, test `GHAS code scanning`, but only when Chargate's analysis is the newest one |
| Direct import | the full SARIF to DefectDojo (`defectdojo_url`), product `defectdojo_product` (default the bare repository name), engagement `defectdojo_engagement` (default `ci`) | nothing; Chargate imports this itself | product `<repo>`, engagement `ci` |

Then `ponvara push-issues` reads the products:

- `owner/repo` products (from the source SBOM and from `sync-github`) resolve to a repository on
  their own, so their findings become issues with no setup.
- Chargate's own import goes to a product named like `ponvara`, not `owner/repo`. Map it to file
  issues for those findings too: `ISSUES_PRODUCT_MAP="ponvara = MagmaMoose/ponvara"`.

## Wire them together

In the repository you want covered, run Chargate with both sinks set. The org's provisioned
`security.yml` does it like this: the gate on pull requests, and a cheap SBOM-only job on pushes
to `main`, because the gate itself never sees a push:

```yaml
jobs:
  chargate:
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-latest
    steps:
      - uses: magmamoose/chargate@fd1bee50332668c4b9bdc6dd66c87ef6e04aa6e9 # v2.11.80
        with:
          defectdojo_url: ${{ vars.MM_DEFECTDOJO_URL }}
          defectdojo_token: ${{ secrets.MM_DEFECTDOJO_API_KEY }}
          dependency_track_url: ${{ vars.MM_DEPENDENCYTRACK_URL }}
          dependency_track_api_key: ${{ secrets.MM_DEPENDENCYTRACK_API_KEY }}
  sbom:
    if: github.event_name == 'push'
    runs-on: ubuntu-latest
    steps:
      - uses: magmamoose/chargate@fd1bee50332668c4b9bdc6dd66c87ef6e04aa6e9 # v2.11.80
        with:
          sbom_only: 'true'
          fetch_depth: '1'
          dependency_track_url: ${{ vars.MM_DEPENDENCYTRACK_URL }}
          dependency_track_api_key: ${{ secrets.MM_DEPENDENCYTRACK_API_KEY }}
```

Then make sure Ponvara reads the same Dependency-Track server (`dependencyTrack.url`) and, for
the code-scanning path, lists the repository in `github.repos` or its organization in
`github.org`. See [Sync GitHub Advanced Security](../guides/sync-github-advanced-security.md).

## When one side is missing or fails

- **No Chargate:** Ponvara still syncs whatever else is in Dependency-Track and GitHub. Nothing
  from that repository's source dependencies reaches DefectDojo through it.
- **No Ponvara:** Chargate's direct SARIF import still lands in DefectDojo, and its gate still
  works. Its SBOM sits in Dependency-Track and never reaches DefectDojo, and no issue is filed.
- **Chargate's Dependency-Track upload fails:** Ponvara reimports whatever Dependency-Track holds
  for the project, which reflects the last BOM that arrived.
- **A pull request scan is newer than the default branch's:** `sync-github` imports the pull
  request's analysis, because it takes the newest one with no branch filter. The reimport sends
  `close_old_findings=true`, so findings missing from that analysis are closed until a later run
  imports the default branch's again.

## The gate on this repository

Chargate also gates Ponvara's own pull requests: the provisioned `security.yml` runs it as the
`chargate` check. That's how this repository is checked, not part of Ponvara's runtime. See
[Caldrith](caldrith.md) for where the workflow comes from.
