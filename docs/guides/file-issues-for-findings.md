# File issues for findings

<!-- sources: src/ponvara/push_issues.py, src/ponvara/__main__.py, src/ponvara/config.py,
     charts/ponvara/templates/cronjob-issues.yaml, charts/ponvara/values.yaml -->

Turn on `ponvara push-issues` so each new serious finding in DefectDojo becomes a GitHub issue,
in the right repository, assigned to whoever fixes it. That can be a person or an agent such as
[Nievah](../integrations/nievah.md). It's off by default.

At the end you'll have a CronJob that runs hourly at `:30`, after the syncs, and files at most
20 issues a run, at most 5 open Ponvara issues per repository and at most 5 new issues per
repository a day.

## Before you start

- Ponvara installed with the Helm chart ([Quickstart](../getting-started/quickstart.md)).
- DefectDojo products named `owner/repo`, or a list that maps other product names to a
  repository. Every product `ponvara sync-github` creates is already named `owner/repo`.
- A GitHub token with Issues read and write on every repository it may file into, stored in OCI
  Vault under `ponvara-issues-github-token` (or the key you set in
  `externalSecrets.issuesGithubTokenRef`). Or use the GitHub App instead: set
  `githubApp.appId`, store its key under `ponvara-github-app-private-key`, and install it on
  every owner it files into with Issues read and write (see
  [Sign in as the GitHub App](../reference/deployment.md#sign-in-as-the-github-app)). Issues are
  then opened by the App rather than by a user.
- The DefectDojo token the chart already uses. It also needs to read products and findings, add
  notes to findings and edit findings (to mark one a false positive).

## How it chooses findings

For each DefectDojo product:

1. It resolves the repository: the product's entry in `issues.productMap`, else the product
   name itself when it looks like `owner/repo`. A product that resolves to nothing is left
   alone. With `issues.repos` set, a product that resolves to any other repository is left
   alone too.
2. It reads up to 500 findings that are active, not a false positive, not risk accepted and not
   a duplicate (and verified, with `issues.verifiedOnly`), most severe first. It checks those
   filters again itself.
3. It keeps findings at `issues.minSeverity` or worse, ordered critical first, then oldest
   (`date`), then lowest id.
4. It skips any finding that already has an issue, open or closed (see
   [What counts as already filed](../reference/issue-format.md#what-counts-as-already-filed)).
5. It links a finding that shares a vulnerability id with an open Ponvara issue to that issue
   instead of filing it (see
   [One issue per security issue](../reference/issue-format.md#one-issue-per-security-issue)).
6. It files the rest until the repository has `issues.maxOpenPerRepo` open Ponvara issues or
   `issues.maxNewPerRepoPerDay` issues opened in the last 24 hours, or the run has filed
   `issues.maxPerRun`. The rest wait for a later run.
7. Before counting the open issues, it closes one whose findings DefectDojo all holds inactive
   (see [When Ponvara closes an issue](../reference/issue-format.md#when-ponvara-closes-an-issue)).

GitHub sometimes withdraws an advisory, for example when it turns out not to be a
vulnerability, and a scanner can keep reporting it. When the id a finding was matched on (the
first of its vulnerability ids) is a GitHub advisory, Ponvara reads that advisory before it files
the finding, and again for a finding whose issue is still open. If GitHub withdrew it, Ponvara
marks the finding a false positive in DefectDojo with a note that links GitHub's withdrawal, files
nothing, and closes an open issue for it with the same reason. An issue that still tracks another
active finding stays open for it, with one comment that names it. A reimport keeps the false
positive. An advisory GitHub doesn't know, or that can't be read, changes nothing: the
finding is filed as usual.

## Steps

1. Try it on one repository first. Write a values file, `issues-values.yaml`:

   ```yaml
   issues:
     enabled: true
     minSeverity: High
     assignees: "my-fixer-login"
     repos: "my-org/my-service"
     # Only for products not named owner/repo, one entry per line or separated by ";":
     productMap: "my-service = my-org/my-service"
   ```

2. Upgrade the release:

   ```bash
   helm upgrade ponvara charts/ponvara --namespace security --reuse-values \
     -f issues-values.yaml
   ```

3. Start a run now instead of waiting for `:30`:

   ```bash
   kubectl create job --from=cronjob/ponvara-issues ponvara-issues-first -n security
   kubectl logs -n security job/ponvara-issues-first --follow
   ```

## Verify

The log names each issue it filed and ends with a summary:

```text
ponvara: [my-org/my-service] finding 4812 -> https://github.com/my-org/my-service/issues/57
ponvara: done: 1 issue(s) filed, 0 finding(s) linked to an open issue, 0 issue(s) closed with no active finding, 0 withdrawn finding(s) dismissed, 0 skipped, 1 product(s) mapped
```

`1 product(s) mapped` counts the products that resolved to an allowed repository. If it's `0`,
no product name matched: check the names in DefectDojo against `issues.productMap`.

On GitHub the issue carries the `ponvara` and `security` labels, is assigned to your login, and
the finding in DefectDojo has a note `Ponvara filed <issue url> for this finding.` Run the job
again and nothing new is filed for the same finding. The issue format is in
[Issue format](../reference/issue-format.md).

When it looks right, widen it: empty `issues.repos` lets it file in any repository a product
resolves to.

## Hand the issues to Nievah

Set `issues.assignees` to a login Nievah watches (one of her `ISSUE_ASSIGNEE_LOGINS`). Nievah
plans and fixes an issue when it's assigned to that login, and holds the fix's pull request
review to the `ponvara:sla` date. The full contract is on the
[Nievah integration page](../integrations/nievah.md).

## Undo

Turn the CronJob off again. Issues already filed stay open; close them on GitHub if you want.

```bash
helm upgrade ponvara charts/ponvara --namespace security --reuse-values \
  --set issues.enabled=false
```

## If something goes wrong

| Log line | Cause | Fix |
| --- | --- | --- |
| `ISSUES_GITHUB_TOKEN (or GITHUB_TOKEN, or GITHUB_APP_ID) is empty; aborting` | no token reached the pod | provision the OCI Vault key and check `kubectl get externalsecret -n security` |
| `GITHUB_APP_ID is set but GITHUB_APP_PRIVATE_KEY is empty; aborting` | the App's key didn't reach the pod | provision `ponvara-github-app-private-key` |
| `ISSUES_MIN_SEVERITY '<value>' is not one of critical, high, medium, low, info; aborting` | a typo in `issues.minSeverity` | use one of the listed values (any case) |
| `ISSUES_MAX_PER_RUN, ISSUES_MAX_OPEN_PER_REPO and ISSUES_MAX_NEW_PER_REPO_PER_DAY must be at least 1` | a cap set to `0` | set it to 1 or more, or turn the push off |
| `[<product>] read failed; skipping: ...` | DefectDojo or GitHub refused a read, often a token without access to that repository, or `the GitHub App is not installed on <owner>` | give the token or App Issues access there, or leave the repository out |
| `WARNING <url> filed without assignee(s) <logins>` | GitHub couldn't assign that login | make the login a collaborator on the repository |
| `WARNING 500+ open findings; only the 500 most severe were read this run` | a product with more than 500 open findings | nothing is lost at the top: the least severe wait |
| `WARNING finding <id> not marked a false positive (GitHub withdrew <GHSA id> ...): ...` | DefectDojo refused the edit, usually a token without permission to edit findings | give the DefectDojo user edit rights; until then the finding is neither filed nor dismissed, and its open issue stays open |
| `WARNING <url> not closed: ...` | GitHub refused to close the issue of a dismissed finding | give the token or App Issues write there, then close the issue by hand |
| `WARNING <url>: dropped finding <id> not noted: ...` | GitHub refused the comment on an issue that stays open | give the token or App Issues write there; the finding stays a false positive |

More symptoms are in [Troubleshooting](../operations/troubleshooting.md). Every setting is in
[Configuration](../reference/configuration.md#issue-push).
