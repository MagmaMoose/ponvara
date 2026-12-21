"""ponvara CLI.

    ponvara sync          # Dependency-Track → DefectDojo (all projects)
    ponvara sync-github   # GitHub Advanced Security → DefectDojo (all repos)
    ponvara push-issues   # DefectDojo findings → GitHub issues, assigned to the fixer

Each command runs once and exits (the k8s CronJob schedules it). The long-lived
service + scheduler + metrics are a later phase; see docs/DESIGN.md.

Exit codes: ``0`` ok · ``1`` setup / fatal error (no token, source unreachable).
Per-project / per-repo / per-feed failures are logged and skipped, not fatal.
"""

from __future__ import annotations

import argparse
import logging

import httpx
import jwt

from ponvara import __version__
from ponvara.config import Config
from ponvara.defectdojo import DefectDojoClient
from ponvara.dependencytrack import DependencyTrackClient
from ponvara.github import GitHubClient
from ponvara.github_app import AppTokens, TokenSource
from ponvara.github_issues import GitHubIssuesClient
from ponvara.push_issues import SEVERITIES, product_map, run_issue_push, valid_severity
from ponvara.sync import run_sync
from ponvara.sync_github import run_github_sync

log = logging.getLogger("ponvara")


def _run_dt_sync(config: Config) -> int:
    if not config.dtrack_api_key:
        log.error("DTRACK_API_KEY is empty; aborting")
        return 1
    if not config.defectdojo_token:
        log.error("DEFECTDOJO_TOKEN is empty; aborting")
        return 1

    with httpx.Client(verify=config.verify_ssl) as client:
        dt = DependencyTrackClient(
            config.dtrack_api_url,
            config.dtrack_api_key,
            client=client,
            timeout=config.http_timeout,
        )
        dd = DefectDojoClient(
            config.defectdojo_url,
            config.defectdojo_token,
            client=client,
            timeout=config.http_timeout,
        )
        try:
            run_sync(
                dt,
                dd,
                product_type=config.dd_product_type,
                engagement=config.dd_engagement,
                log=log.info,
            )
        except httpx.HTTPError as exc:
            log.error("failed to list Dependency-Track projects; aborting: %s", exc)
            return 1
    return 0


def _github_auth(config: Config, client: httpx.Client, token: str) -> TokenSource | None:
    """The GitHub App when GITHUB_APP_ID is set, else the given token; None (logged) when the
    App's key cannot sign, so a bad key fails the run instead of skipping every repository."""
    if not config.github_app_id:
        return token
    app = AppTokens(
        config.github_api_url,
        config.github_app_id,
        config.github_app_private_key,
        client=client,
        timeout=min(config.http_timeout, 60.0),
    )
    try:
        app.check()
    except (jwt.PyJWTError, ValueError, TypeError) as exc:
        log.error("GITHUB_APP_PRIVATE_KEY cannot sign a JWT; aborting: %s", type(exc).__name__)
        return None
    return app


def _app_config_error(config: Config) -> str | None:
    if config.github_app_id and not config.github_app_private_key:
        return "GITHUB_APP_ID is set but GITHUB_APP_PRIVATE_KEY is empty; aborting"
    return None


def _run_github_sync(config: Config) -> int:
    if (problem := _app_config_error(config)) is not None:
        log.error(problem)
        return 1
    if not config.github_app_id and not config.github_token:
        log.error("GITHUB_TOKEN (or GITHUB_APP_ID) is empty; aborting")
        return 1
    if not config.defectdojo_token:
        log.error("DEFECTDOJO_TOKEN is empty; aborting")
        return 1
    if not config.github_repo_list() and not config.github_org:
        log.error("set GITHUB_REPOS (owner/repo,...) or GITHUB_ORG; aborting")
        return 1

    with httpx.Client(verify=config.verify_ssl) as client:
        auth = _github_auth(config, client, config.github_token)
        if auth is None:
            return 1
        gh = GitHubClient(
            config.github_api_url,
            auth,
            client=client,
            timeout=config.http_timeout,
        )
        dd = DefectDojoClient(
            config.defectdojo_url,
            config.defectdojo_token,
            client=client,
            timeout=config.http_timeout,
        )
        try:
            repos = config.github_repo_list() or gh.list_org_repos(config.github_org)
        except (httpx.HTTPError, LookupError) as exc:
            log.error("failed to resolve the GitHub repo list; aborting: %s", exc)
            return 1
        run_github_sync(
            gh,
            dd,
            repos=repos,
            product_type=config.dd_github_product_type,
            engagement=config.dd_github_engagement,
            log=log.info,
        )
    return 0


def _run_issue_push(config: Config) -> int:
    if (problem := _app_config_error(config)) is not None:
        log.error(problem)
        return 1
    token = config.issues_github_token or config.github_token
    if not config.github_app_id and not token:
        log.error("ISSUES_GITHUB_TOKEN (or GITHUB_TOKEN, or GITHUB_APP_ID) is empty; aborting")
        return 1
    if not config.defectdojo_token:
        log.error("DEFECTDOJO_TOKEN is empty; aborting")
        return 1
    if not valid_severity(config.issues_min_severity):
        log.error(
            "ISSUES_MIN_SEVERITY %r is not one of %s; aborting",
            config.issues_min_severity,
            ", ".join(SEVERITIES),
        )
        return 1
    if (
        min(
            config.issues_max_per_run,
            config.issues_max_open_per_repo,
            config.issues_max_new_per_repo_per_day,
        )
        < 1
    ):
        log.error(
            "ISSUES_MAX_PER_RUN, ISSUES_MAX_OPEN_PER_REPO and ISSUES_MAX_NEW_PER_REPO_PER_DAY "
            "must be at least 1"
        )
        return 1

    with httpx.Client(verify=config.verify_ssl) as client:
        auth = _github_auth(config, client, token)
        if auth is None:
            return 1
        dd = DefectDojoClient(
            config.defectdojo_url,
            config.defectdojo_token,
            client=client,
            timeout=config.http_timeout,
        )
        gh = GitHubIssuesClient(
            config.github_api_url,
            auth,
            client=client,
            timeout=config.http_timeout,
        )
        try:
            run_issue_push(
                dd,
                gh,
                min_severity=config.issues_min_severity,
                verified_only=config.issues_verified_only,
                labels=config.issues_label_list(),
                assignees=config.issues_assignee_list(),
                mapped=product_map(config.issues_product_map),
                max_per_run=config.issues_max_per_run,
                max_open_per_repo=config.issues_max_open_per_repo,
                max_new_per_repo_per_day=config.issues_max_new_per_repo_per_day,
                only_repos=config.issues_repo_list(),
                site_url=config.dd_site_url,
                log=log.info,
            )
        except httpx.HTTPError as exc:
            log.error("failed to list DefectDojo products; aborting: %s", exc)
            return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ponvara", description="Security finding bus.")
    parser.add_argument("--version", action="version", version=f"ponvara {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("sync", help="Sync all Dependency-Track projects into DefectDojo (once).")
    sub.add_parser(
        "sync-github", help="Sync GitHub Advanced Security findings into DefectDojo (once)."
    )
    sub.add_parser(
        "push-issues",
        help="File GitHub issues for new DefectDojo findings and assign them (once).",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="ponvara: %(message)s")
    config = Config()

    if args.command == "sync":
        return _run_dt_sync(config)
    if args.command == "sync-github":
        return _run_github_sync(config)
    if args.command == "push-issues":
        return _run_issue_push(config)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
