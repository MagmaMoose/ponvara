CLAUDE.md is canonical. Keep both files edited together when rules change.

ponvara is a security finding bus: Dependency-Track and GitHub Advanced Security → DefectDojo over the REST API (no Django ORM), running as Kubernetes CronJobs. Breaking it silently drops vulnerability findings from the security programme.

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

- `sync.py`: DependencyTrackClient → FPF export → DefectDojoClient reimport
- `sync_github.py`: GitHubClient (SARIF, Dependabot, secret-scanning) → transform → DefectDojoClient reimport
- `push_issues.py`: DefectDojo findings → dedupe by issue markers → link to an open issue sharing a vulnerability id, else GitHubIssuesClient issue (assigned, open and daily caps) → note on the finding; an open issue closes once every finding it tracks reads back inactive; a withdrawn GitHub advisory's finding is marked a false positive instead, its open issue closed only when nothing else it tracks is active
- `config.py`: single pydantic-settings Config; all env vars live here
- `defectdojo.py` / `dependencytrack.py` / `github.py` / `github_issues.py`: thin httpx clients, no business logic
- `github_app.py`: GitHub App auth, an installation token per repository owner (cached, renewed before expiry); both GitHub clients take it or a fixed token

Connectors read; sinks write; they never import each other. `src/ponvara/__main__.py` is the only CLI entry point.

Before locating unfamiliar code, read PROJECT_INDEX.json first.

[tooling]
- Prefer targeted line-range reads over whole files; use PROJECT_INDEX.json to find the location.
- grep/find/glob: return matching paths and matched lines only, never whole-file dumps.
- After a successful write or edit, trust it. Don't re-read the file to "verify" it.

[maintenance]
- Bug that took more than an hour: append it to .claude/COMMON_MISTAKES.md.
- Architectural decision: write it to .claude/decisions/.
- Public behaviour, API, config or setup changed: sync ./docs.
- PROJECT_INDEX.json stale after a new module or a big refactor: regenerate the affected modules section only, and update "generated" in that same edit. Never change "generated" on its own.
