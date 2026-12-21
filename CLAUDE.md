ponvara is a security finding bus: Dependency-Track and GitHub Advanced Security → DefectDojo over the REST API (no Django ORM), running as Kubernetes CronJobs. Breaking it silently drops vulnerability findings from the security programme.

CLAUDE.md is canonical. AGENTS.md restates the same rules — edit both together.

## Commands

```
uv run pytest                        # test suite
uv run ruff check .                  # lint
uv run ruff format --check .         # format check (CI uses this)
uv run ruff format .                 # format
uv run --group docs mkdocs serve     # docs dev server
uv run --group docs mkdocs build     # docs build (strict)
ponvara sync                         # Dependency-Track → DefectDojo
ponvara sync-github                  # GHAS → DefectDojo
ponvara push-issues                  # DefectDojo findings → GitHub issues, assigned
```

## Architecture

Two independent sync paths and the issue push, no shared state between them:

- `sync.py`: `DependencyTrackClient.list_projects` → `export_findings` (FPF) → `DefectDojoClient.reimport_scan`
- `sync_github.py`: `GitHubClient` (SARIF, Dependabot alerts, secret-scanning alerts) → transform to Generic Findings Import JSON → `DefectDojoClient.reimport_scan`
- `push_issues.py`: `DefectDojoClient.open_findings` → dedupe by the issue's `ponvara:finding`/`ponvara:also` markers → link a finding that shares a vulnerability id with an open issue (`ponvara:vuln`), else `GitHubIssuesClient.create_issue` (assigned, per-repo open and daily caps) → note on the finding; an open issue closes once every finding it tracks reads back inactive; a finding matched on a GitHub advisory GitHub withdrew is marked a false positive instead, and its open issue closed only when nothing else it tracks is active (else one `ponvara:dropped` comment)
- `config.py`: single pydantic-settings `Config`; all env vars live here
- `defectdojo.py` / `dependencytrack.py` / `github.py` / `github_issues.py`: thin httpx clients, no business logic
- `github_app.py`: GitHub App auth, an installation token per repository owner (cached, renewed before expiry); both GitHub clients take it or a fixed token

Connectors read; sinks write; they never import each other. `src/ponvara/__main__.py` is the only CLI entry point.

Before locating unfamiliar code, read ./PROJECT_INDEX.json first.

Read .claude/decisions/ and .claude/sessions/ only when the task relates to them, never by default.

[tooling]
- Prefer targeted line-range reads over whole files; use PROJECT_INDEX.json to find the location.
- grep/find/glob: return matching paths and matched lines only, never whole-file dumps.
- Commands that can flood output: pipe through head/tail/grep, or redirect to .claude/last_output.txt and read ranges. Never paste thousands of lines into the transcript.
- After a successful write or edit, trust it. Don't re-read the file to "verify" it.

[maintenance]
- Bug that took more than an hour: append it to .claude/COMMON_MISTAKES.md.
- Architectural decision: write it to .claude/decisions/.
- Public behaviour, API, config or setup changed: sync ./docs (run /claude-skills:docs-update).
- PROJECT_INDEX.json stale after a new module or a big refactor: regenerate the affected modules section only, and update "generated" in that same edit. Never change "generated" on its own.
- Keep CLAUDE.md under ~500 tokens. Push detail into on-demand .claude/ files.
