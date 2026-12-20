"""GitHub Issues REST client (httpx): the issue push's sink.

Kept apart from :mod:`ponvara.github`, which only reads GitHub Advanced Security
alerts: connectors read, sinks write, and neither imports the other. The token
needs Issues read and write on every repository the push files into.
"""

from __future__ import annotations

import httpx

from ponvara import __version__
from ponvara.github_app import TokenSource, token_for

_USER_AGENT = f"ponvara/{__version__} (+https://github.com/MagmaMoose/ponvara)"
_API_VERSION = "2022-11-28"


class GitHubIssuesClient:
    def __init__(
        self,
        base_url: str,
        token: TokenSource,
        *,
        client: httpx.Client,
        timeout: float = 300.0,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._token = token
        self._client = client
        self._timeout = timeout

    def _headers(self, owner: str) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {token_for(self._token, owner)}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": _API_VERSION,
            "User-Agent": _USER_AGENT,
        }

    def issues_with_label(
        self, owner: str, repo: str, label: str, *, limit: int = 1000
    ) -> list[dict]:
        """Open AND closed issues carrying ``label`` (pull requests left out), newest first."""
        out: list[dict] = []
        url: str | None = f"{self._base}/repos/{owner}/{repo}/issues"
        params: dict[str, str | int] | None = {
            "labels": label,
            "state": "all",
            "per_page": 100,
        }
        while url and len(out) < limit:
            resp = self._client.get(
                url, headers=self._headers(owner), params=params, timeout=self._timeout
            )
            resp.raise_for_status()
            out.extend(i for i in resp.json() if "pull_request" not in i)
            url = resp.links.get("next", {}).get("url")
            params = None
        return out[:limit]

    def create_issue(
        self,
        owner: str,
        repo: str,
        *,
        title: str,
        body: str,
        labels: list[str],
        assignees: list[str],
    ) -> dict:
        """Open an issue. GitHub drops an assignee who cannot be assigned rather than failing."""
        payload: dict[str, object] = {"title": title, "body": body, "labels": labels}
        if assignees:
            payload["assignees"] = assignees
        resp = self._client.post(
            f"{self._base}/repos/{owner}/{repo}/issues",
            headers=self._headers(owner),
            json=payload,
            timeout=self._timeout,
        )
        resp.raise_for_status()
        return resp.json()
