"""GitHub Issues REST client (httpx): the issue push's sink.

Kept apart from :mod:`ponvara.github`, which only reads GitHub Advanced Security
alerts: connectors read, sinks write, and neither imports the other. The token
needs Issues read and write on every repository the push files into. It also reads the
global advisory database, which any token may read.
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

    def advisory(self, owner: str, ghsa_id: str) -> dict | None:
        """The global advisory ``ghsa_id``, read with ``owner``'s token, or None when GitHub
        has none by that id."""
        resp = self._client.get(
            f"{self._base}/advisories/{ghsa_id}",
            headers=self._headers(owner),
            timeout=self._timeout,
        )
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.json()

    def issue(self, owner: str, repo: str, number: int) -> dict:
        """One issue as it is now."""
        resp = self._client.get(
            f"{self._base}/repos/{owner}/{repo}/issues/{int(number)}",
            headers=self._headers(owner),
            timeout=self._timeout,
        )
        resp.raise_for_status()
        return resp.json()

    def issue_comments(self, owner: str, repo: str, number: int) -> list[dict]:
        """An issue's comments, oldest first."""
        return self._list(owner, f"/repos/{owner}/{repo}/issues/{int(number)}/comments")

    def issue_events(self, owner: str, repo: str, number: int) -> list[dict]:
        """An issue's events (closed, reopened, labeled ...), oldest first."""
        return self._list(owner, f"/repos/{owner}/{repo}/issues/{int(number)}/events")

    def _list(self, owner: str, path: str, *, limit: int = 500) -> list[dict]:
        out: list[dict] = []
        url: str | None = f"{self._base}{path}"
        params: dict[str, int] | None = {"per_page": 100}
        while url and len(out) < limit:
            resp = self._client.get(
                url, headers=self._headers(owner), params=params, timeout=self._timeout
            )
            resp.raise_for_status()
            out.extend(c for c in resp.json() if isinstance(c, dict))
            url = resp.links.get("next", {}).get("url")
            params = None
        return out[:limit]

    def update_issue_body(self, owner: str, repo: str, number: int, *, body: str) -> None:
        """Replace an issue's body."""
        resp = self._client.patch(
            f"{self._base}/repos/{owner}/{repo}/issues/{int(number)}",
            headers=self._headers(owner),
            json={"body": body},
            timeout=self._timeout,
        )
        resp.raise_for_status()

    def add_comment(self, owner: str, repo: str, number: int, *, body: str) -> None:
        """Comment on an issue."""
        resp = self._client.post(
            f"{self._base}/repos/{owner}/{repo}/issues/{int(number)}/comments",
            headers=self._headers(owner),
            json={"body": body},
            timeout=self._timeout,
        )
        resp.raise_for_status()

    def close_issue(
        self,
        owner: str,
        repo: str,
        number: int,
        *,
        comment: str | None,
        reason: str = "not_planned",
    ) -> None:
        """Say why on the issue (unless ``comment`` is None), then close it with ``reason``
        (``completed`` or ``not_planned``)."""
        url = f"{self._base}/repos/{owner}/{repo}/issues/{int(number)}"
        if comment is not None:
            resp = self._client.post(
                f"{url}/comments",
                headers=self._headers(owner),
                json={"body": comment},
                timeout=self._timeout,
            )
            resp.raise_for_status()
        resp = self._client.patch(
            url,
            headers=self._headers(owner),
            json={"state": "closed", "state_reason": reason},
            timeout=self._timeout,
        )
        resp.raise_for_status()
