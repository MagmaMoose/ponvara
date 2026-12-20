"""GitHub App authentication: installation tokens per repository owner.

Ponvara signs a short JWT with the App's private key, finds the App's installation on
each owner (an organisation or a user account) and exchanges it for an installation
token, which GitHub expires after an hour. Tokens are cached per owner and renewed
five minutes before they expire, so a long sync never presents a stale one.

Both GitHub clients take a token source: a fixed token string, or one of these. The App
never needs a personal access token, and what it can reach is exactly where it is
installed and what its permissions allow.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import datetime

import httpx
import jwt

from ponvara import __version__

_USER_AGENT = f"ponvara/{__version__} (+https://github.com/MagmaMoose/ponvara)"
_API_VERSION = "2022-11-28"
_RENEW_BEFORE = 300  # seconds before expiry a cached token is replaced
_JWT_LIFETIME = 540  # GitHub allows at most ten minutes


class AppTokens:
    """Installation tokens for one GitHub App, cached per owner."""

    def __init__(
        self,
        base_url: str,
        app_id: str,
        private_key: str,
        *,
        client: httpx.Client,
        timeout: float = 30.0,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._app_id = app_id.strip()
        # A key pasted into a secret store often arrives with literal "\n" escapes.
        self._key = private_key.replace("\\n", "\n").strip()
        self._client = client
        self._timeout = timeout
        self._clock = clock
        self._cache: dict[str, tuple[str, float]] = {}

    def _jwt(self) -> str:
        now = int(self._clock())
        # iat 60s in the past absorbs clock drift between this pod and GitHub.
        claims = {"iat": now - 60, "exp": now + _JWT_LIFETIME, "iss": self._app_id}
        return jwt.encode(claims, self._key, algorithm="RS256")

    def check(self) -> None:
        """Raise if the key cannot sign a JWT, so a bad key stops a run before any repository."""
        self._jwt()

    def _app_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._jwt()}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": _API_VERSION,
            "User-Agent": _USER_AGENT,
        }

    def _installation_id(self, owner: str) -> int:
        """The App's installation on ``owner``: tried as an organisation, then as a user."""
        for kind in ("orgs", "users"):
            resp = self._client.get(
                f"{self._base}/{kind}/{owner}/installation",
                headers=self._app_headers(),
                timeout=self._timeout,
            )
            if resp.status_code == 404:
                continue
            resp.raise_for_status()
            return int(resp.json()["id"])
        raise LookupError(f"the GitHub App is not installed on {owner}")

    def __call__(self, owner: str) -> str:
        """An installation token for ``owner``, from the cache while it is fresh."""
        key = owner.lower()
        cached = self._cache.get(key)
        if cached and cached[1] - _RENEW_BEFORE > self._clock():
            return cached[0]
        installation = self._installation_id(owner)
        resp = self._client.post(
            f"{self._base}/app/installations/{installation}/access_tokens",
            headers=self._app_headers(),
            timeout=self._timeout,
        )
        resp.raise_for_status()
        payload = resp.json()
        token = str(payload["token"])
        expires = _parse_expiry(payload.get("expires_at"), self._clock())
        self._cache[key] = (token, expires)
        return token


def _parse_expiry(value: object, now: float) -> float:
    """GitHub's ``expires_at`` as a timestamp; an unreadable one counts as ten minutes."""
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
        except ValueError:
            pass
    return now + 600


TokenSource = str | Callable[[str], str]


def token_for(source: TokenSource, owner: str) -> str:
    """The token to present for ``owner``: the fixed one, or the App's for that owner."""
    return source if isinstance(source, str) else source(owner)
