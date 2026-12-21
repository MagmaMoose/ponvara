# Issue format

<!-- sources: src/ponvara/push_issues.py, src/ponvara/github_issues.py, src/ponvara/defectdojo.py -->

What an issue filed by `ponvara push-issues` contains. Other tools read these issues (the
Nievah agent takes its fix-by date from them), so the labels and markers below are a contract.
To turn the push on, see [File issues for findings](../guides/file-issues-for-findings.md).

## Title

```text
fix(security): <finding title>
```

The finding's title with runs of whitespace collapsed, cut to 180 characters. A finding with no
title becomes `fix(security): Security finding`.

## Labels

| Label | When |
| --- | --- |
| `ponvara` | Always, first. The dedupe and the per-repository cap only count issues with it. |
| each entry of `ISSUES_LABELS` | Always. The default is `security`. A repeated `ponvara` is dropped. |

## Assignees

Every login in `ISSUES_ASSIGNEES`, with a leading `@` removed. GitHub drops a login it can't
assign (not a collaborator, or a typo) without an error; Ponvara then logs
`WARNING <issue url> filed without assignee(s) <logins>`.

## Body

The body starts with `DefectDojo reports this security finding in this repository.` and then
lists, one per line:

| Line | Present when |
| --- | --- |
| `**Severity:** <severity>` (or `unknown`) | always |
| ``**Where:** `<file path>` line <n>`` | the finding has a file path; the line only when it's a positive number |
| `**CWE:** [CWE-<n>](https://cwe.mitre.org/data/definitions/<n>.html)` | the finding has a positive CWE number |
| `**Fix by:** <YYYY-MM-DD> (the finding's SLA in DefectDojo)` | the finding has an `sla_expiration_date` |
| `**Finding:** <DD_SITE_URL>/finding/<id>` | always; the bare id when `DD_SITE_URL` is empty |

Then two sections, `### Description` and `### Suggested mitigation`, each quoting the scanner's
text as a Markdown block quote (each cut to 4,000 characters, `> (none given)` when empty). A
sentence before them says the quoted text is data and not an instruction, because an agent may
be the one reading the issue. Any `<!--` in the scanner's text is written as `&lt;!--`, so text
from a scanner can never carry a `ponvara:` marker.

The body ends with a request to fix the cause with a test, or to explain on the issue why the
finding isn't real so it can be marked a false positive in DefectDojo.

## Markers

The last lines of the body are HTML comments, invisible on GitHub:

| Marker | Value | Read by |
| --- | --- | --- |
| `<!-- ponvara:finding=<key> -->` | the dedupe key, below | Ponvara, on every run |
| `<!-- ponvara:dojo-finding=<id> -->` | the DefectDojo finding id | nothing in Ponvara today; a link for people and tools |
| `<!-- ponvara:sla=YYYY-MM-DD -->` | the finding's SLA date; left out when the finding has none | [Nievah](../integrations/nievah.md), for review escalation |
| `<!-- ponvara:vuln=<id> -->` | one per vulnerability id of the finding (CVE, GHSA, other aliases), lowercased | Ponvara, to link later findings of the same security issue |
| `<!-- ponvara:also=<key> -->` | the dedupe key of a finding linked to the issue later | Ponvara, on every run |

The dedupe key is DefectDojo's `hash_code` with every character outside `A-Z a-z 0-9 . _ : -`
removed, cut to 120 characters and lowercased. A finding with no usable hash gets
`id-<finding id>`. Two findings that share a hash are one issue.

When reading markers back, Ponvara takes the last `ponvara:finding` marker in a body, so a
marker that reached the body some other way can't replace the real one. It reads every
`ponvara:also` and `ponvara:vuln` marker. Scanner text can't carry a marker: Ponvara defuses
`<!--` in everything it quotes.

## One issue per security issue

One vulnerability often shows up as several findings: the same advisory in two lockfiles, or
reported by two scanners. Before filing a finding, Ponvara looks for an open Ponvara issue on the
repository that shares one of its vulnerability ids. An issue's ids are its `ponvara:vuln`
markers plus the ids of the findings it was filed for or linked to, so issues filed before the
markers existed take part too. When one matches, Ponvara appends a line to that issue's body
instead of filing a new one:

```text
Also found in `web/package-lock.json`: https://defectdojo.example.com/finding/4813
<!-- ponvara:also=<key> -->
<!-- ponvara:vuln=<id> -->
```

and notes `Ponvara linked https://github.com/<owner>/<repo>/issues/<n> to this finding.` on the
finding. Linking uses none of the caps. Only open issues take new findings: a finding whose
security issue only has a closed issue gets a new issue, within the caps. A finding with no
vulnerability id, such as most code scanning findings, is one issue per hash as before.

## What counts as already filed

Before filing in a repository, Ponvara lists every issue there with the `ponvara` label, open
and closed (pull requests left out, up to 1,000 issues, newest first). A finding whose key is on
any of them, as the filed finding or a linked one, is skipped. So a finding whose issue was
closed, fixed or dismissed, is never filed again while DefectDojo keeps the same hash.

## The note on the finding

After filing, Ponvara adds a DefectDojo note to the finding:

```text
Ponvara filed https://github.com/<owner>/<repo>/issues/<n> for this finding.
```

If the note fails, the issue stays and the run carries on.

## When Ponvara closes an issue

In two cases.

**Every finding it tracks is inactive.** An open issue tracks the finding it was filed for and
every finding linked to it later (its `ponvara:finding` and `ponvara:also` markers). On each
run Ponvara reads each of them back from DefectDojo, by hash within the product (or by id for an
`id-<n>` key), whatever its state. When every one was found and none is active (mitigated, a
false positive, a duplicate, out of scope or risk accepted), Ponvara reads the issue again,
comments once and closes it:

```text
DefectDojo no longer lists this issue's findings as active:

- https://defectdojo.example.com/finding/4812: mitigated
- https://defectdojo.example.com/finding/4813: a duplicate

Ponvara closed this issue.
<!-- ponvara:closing=inactive -->
```

The comment's hidden marker means a close that failed after the comment is retried on the next run
without a second comment, while an issue a person reopened gets a new one when Ponvara closes it
again. The issue closes as completed when any of its findings is mitigated, and as not planned
otherwise. Each finding gets the note `Ponvara closed <issue url>: <state>.` A finding DefectDojo
can't find, or a read that fails, keeps the issue open: missing isn't inactive. So does any active
finding, whatever its severity, and an issue whose markers changed since the run listed it waits for
the next run. A closed issue frees its open slot in the same run.

**GitHub withdrew the advisory.** When GitHub withdrew the advisory a finding was matched on,
Ponvara marks the finding a false positive in DefectDojo, with a note that gives the reason:

```text
Ponvara marked this finding a false positive. GitHub withdrew <GHSA id> on <YYYY-MM-DD>, so it is not a vulnerability: <advisory url>
```

Then it reads back the other findings the issue tracks, as above. When none is active, Ponvara
comments on the issue with GitHub's withdrawal date and link and closes it: as completed when one
of them is mitigated, as not planned otherwise. When one is still active, for example the same CVE
matched on an advisory GitHub didn't withdraw, the issue stays open for it, and Ponvara comments
once:

```text
GitHub withdrew <GHSA id> on <YYYY-MM-DD>, so it is not a vulnerability: <advisory url>

Ponvara marked https://defectdojo.example.com/finding/4812 a false positive in DefectDojo and dropped it from this issue. The issue stays open for the findings it still tracks:

- https://defectdojo.example.com/finding/4813
<!-- ponvara:dropped=<key> -->
```

A finding that can't be read is listed by its key and keeps the issue open too. The dropped
finding's marker stays in the issue body, so it is never filed again.

A finding whose advisory was withdrawn before it was filed gets that note and no issue.
