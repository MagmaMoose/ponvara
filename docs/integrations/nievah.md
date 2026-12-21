# Nievah

<!-- sources: src/ponvara/push_issues.py, src/ponvara/github_issues.py, src/ponvara/config.py,
     charts/ponvara/values.yaml -->

Nievah is the Magma Moose agent that plans and fixes GitHub issues and opens the pull requests.
Ponvara files a security issue and assigns it; Nievah picks it up because of the assignment and
fixes it. Neither calls the other: the GitHub issue is the whole interface. The decision behind
this split is Nievah's ADR-0045, "Ponvara files security issues, Nievah takes the assignment".

Counterpart page: [Ponvara, from Nievah's side](https://docs.magmamoose.com/nievah/integrations/ponvara/).

## What crosses the boundary

Ponvara to Nievah, on each issue it files:

| Item | Ponvara writes | Nievah reads |
| --- | --- | --- |
| Assignee | every login in `ISSUES_ASSIGNEES` | the `issues.assigned` webhook, acted on when the login is one of its `ISSUE_ASSIGNEE_LOGINS` (case-insensitive) |
| Label | `ponvara`, always | `ponvara` (case-insensitive) gates the SLA marker below |
| SLA marker | `<!-- ponvara:sla=YYYY-MM-DD -->`, when the finding has an SLA date | the first match of `<!--\s*ponvara:sla=(\d{4}-\d{2}-\d{2})\s*-->`, ignored if it isn't a valid date |
| Body | severity, location, CWE, DefectDojo link, the scanner's text quoted as data | the issue text, as the task to plan |

The markers and body are specified in [Issue format](../reference/issue-format.md). Any `<!--`
in the scanner's text is defused, so the only `ponvara:sla` marker in a body is the one Ponvara
wrote.

Nothing goes back from Nievah to Ponvara. When Nievah's pull request merges and closes the issue,
Ponvara counts the closed issue as filed and never files that finding again. Marking the finding
fixed or false positive happens in DefectDojo, and Ponvara does that itself for one thing: when
GitHub withdrew the advisory a finding was matched on, Ponvara marks it a false positive and
closes its issue, so Nievah never has to fix a finding that isn't real. An issue that also tracks
an active finding, such as the same CVE on an advisory GitHub didn't withdraw, stays open for it.

## How Nievah uses the SLA date

When a pull request body closes an issue in the same repository (`Closes #57`), Nievah reads the
first three closed issues. For each one with the `ponvara` label it takes the `ponvara:sla` date
(cached for a day per issue) and holds the pull request's review to the earliest of them: a
reminder no later than halfway from the pull request's opening to that date, and escalation to
the repository's contacts no later than the date itself. This needs no DefectDojo access on
Nievah's side.

## Wire them together

1. On Nievah's runtime: turn on `ISSUE_WATCH_ENABLED`, put the login in `ISSUE_ASSIGNEE_LOGINS`,
   and allowlist the repository with `issue_watch: true`. Leave its deprecated DefectDojo lane
   (`DEFECTDOJO_ENABLED`) off, or the same finding is filed twice by two filers with different
   markers.
2. On Ponvara: assign the issues to that login only. With `githubApp.appId` set, the App opens
   the issues; the assignment, not the author, is what Nievah acts on.

   ```yaml
   issues:
     enabled: true
     minSeverity: High
     assignees: "my-nievah-login"
     repos: "my-org/my-service"
   ```

3. Check one run: the issue appears assigned to the login, and Nievah drafts a plan for it.

!!! warning "Assign only the agent's login"
    With its default `ISSUE_SKIP_BUSY` on, Nievah skips an issue that another person is assigned
    to. If `issues.assignees` lists a person and the agent, the agent won't pick it up.

## When one side is missing or fails

- **No Nievah:** the issues are ordinary assigned issues. Assign them to a person instead.
- **No Ponvara:** Nievah gets no security issues from DefectDojo unless its deprecated DefectDojo
  lane is on.
- **The login can't be assigned in that repository:** GitHub drops it, the issue is filed
  unassigned, Ponvara logs `WARNING <url> filed without assignee(s) <login>`, and Nievah never
  sees it. Make the login a collaborator, then assign the issue by hand.
- **The finding has no SLA date:** Ponvara writes no `ponvara:sla` marker and Nievah applies only
  its usual review timing.
- **Caps:** Ponvara's caps (`issues.maxPerRun`, `issues.maxOpenPerRepo`,
  `issues.maxNewPerRepoPerDay`) bound how much work reaches Nievah. An issue Nievah closes frees
  an open slot at once; the daily cap still spreads a large backlog over days. Ponvara's issues
  don't go through Nievah's own security queue or its daily cap.
