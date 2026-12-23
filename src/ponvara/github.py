"""GitHub Advanced Security REST client (httpx).

Pulls the three GHAS finding surfaces for a repository:

* **code scanning** (CodeQL & friends) — fetched as **SARIF** from the default
  branch's newest analysis per tool and category, so DefectDojo's first-class
  ``SARIF`` parser ingests it.
* **Dependabot** alerts — the REST alert list (transformed to Generic Findings
  Import by :mod:`ponvara.sync_github`).
* **secret scanning** alerts — the REST alert list (likewise transformed).

Every call is failure-isolated at the feed level: a repo with a surface disabled
(or a token lacking that scope) returns ``403``/``404``, which we translate to an
empty result rather than an error, so one missing feed never aborts a repo.
"""

from __future__ import annotations

import json

import httpx

from ponvara import __version__
from ponvara.github_app import TokenSource, token_for

_USER_AGENT = f"ponvara/{__version__} (+https://github.com/MagmaMoose/ponvara)"
_API_VERSION = "2022-11-28"

# GitHub returns these when a GHAS surface is disabled for the repo, or the token
# lacks the scope. Treated as "no findings from this feed", never a hard error.
_DISABLED_STATUSES = frozenset({403, 404})

# The most pages of code-scanning analyses (100 each) read to find each category's newest.
_ANALYSIS_PAGES = 5


class GitHubClient:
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

    def _headers(self, owner: str, accept: str = "application/vnd.github+json") -> dict[str, str]:
        return {
            "Authorization": f"Bearer {token_for(self._token, owner)}",
            "Accept": accept,
            "X-GitHub-Api-Version": _API_VERSION,
            "User-Agent": _USER_AGENT,
        }

    def _paginate(self, owner: str, url: str, params: dict[str, str | int]) -> list[dict] | None:
        """Follow RFC-5988 ``Link: rel="next"`` pagination; None if feed is disabled."""
        out: list[dict] = []
        page: str | None = url
        first = True
        while page:
            resp = self._client.get(
                page,
                headers=self._headers(owner),
                params=params if first else None,
                timeout=self._timeout,
            )
            if resp.status_code in _DISABLED_STATUSES:
                return None
            resp.raise_for_status()
            out.extend(resp.json())
            page = resp.links.get("next", {}).get("url")
            first = False
        return out

    def list_org_repos(self, org: str) -> list[str]:
        """``owner/repo`` for every non-archived repo in the org (paginated)."""
        repos = self._paginate(
            org,
            f"{self._base}/orgs/{org}/repos",
            {"per_page": 100, "type": "all"},
        )
        return [r["full_name"] for r in repos if not r.get("archived")]

    def code_scanning_sarif(self, owner: str, repo: str) -> bytes | None:
        """SARIF of the default branch's current code-scanning results, or None.

        Only analyses of the default branch count. A pull request's analysis covers
        what that pull request changed (usually nothing), so taking the newest
        analysis of any ref let a PR run with 0 results replace the default branch's
        findings in DefectDojo, and the reimport then closed them all.

        A repository can upload several analyses per commit, one per tool and
        category (CodeQL per language, MegaLinter, ...). The newest analysis of each
        is fetched with the ``application/sarif+json`` media type and their runs are
        merged into one SARIF log, so no category hides another.
        """
        meta = self._client.get(
            f"{self._base}/repos/{owner}/{repo}",
            headers=self._headers(owner),
            timeout=self._timeout,
        )
        if meta.status_code in _DISABLED_STATUSES:
            return None
        meta.raise_for_status()
        branch = meta.json().get("default_branch")
        if not branch:
            return None

        # Newest first, so the first analysis seen per (tool, category) is current.
        # Paged, so a category that runs rarely is not pushed off the first page by a
        # busy one; bounded, so a repository with years of history stays cheap.
        latest: dict[tuple[str, str], int] = {}
        page: str | None = f"{self._base}/repos/{owner}/{repo}/code-scanning/analyses"
        params: dict[str, str | int] | None = {
            "ref": f"refs/heads/{branch}",
            "per_page": 100,
            "sort": "created",
            "direction": "desc",
        }
        for _ in range(_ANALYSIS_PAGES):
            if not page:
                break
            analyses = self._client.get(
                page, headers=self._headers(owner), params=params, timeout=self._timeout
            )
            if analyses.status_code in _DISABLED_STATUSES:
                return None
            analyses.raise_for_status()
            for item in analyses.json():
                key = ((item.get("tool") or {}).get("name") or "", item.get("category") or "")
                latest.setdefault(key, item["id"])
            page = analyses.links.get("next", {}).get("url")
            params = None
        if not latest:
            return None

        logs: list[bytes] = []
        for analysis_id in latest.values():
            sarif = self._client.get(
                f"{self._base}/repos/{owner}/{repo}/code-scanning/analyses/{analysis_id}",
                headers=self._headers(owner, accept="application/sarif+json"),
                timeout=self._timeout,
            )
            if sarif.status_code in _DISABLED_STATUSES:
                # A partial log would make the reimport close every finding of the
                # missing category, so import nothing this run instead.
                return None
            sarif.raise_for_status()
            logs.append(sarif.content)
        if len(logs) == 1:
            return logs[0]
        merged = json.loads(logs[0])
        for extra in logs[1:]:
            merged.setdefault("runs", []).extend(json.loads(extra).get("runs", []))
        return json.dumps(merged).encode()

    def dependabot_alerts(self, owner: str, repo: str) -> list[dict] | None:
        """Open Dependabot (SCA) alerts for the repo; None if feed is disabled."""
        return self._paginate(
            owner,
            f"{self._base}/repos/{owner}/{repo}/dependabot/alerts",
            {"state": "open", "per_page": 100},
        )

    def secret_scanning_alerts(self, owner: str, repo: str) -> list[dict] | None:
        """Open secret-scanning alerts for the repo; None if feed is disabled."""
        return self._paginate(
            owner,
            f"{self._base}/repos/{owner}/{repo}/secret-scanning/alerts",
            {"state": "open", "per_page": 100},
        )
