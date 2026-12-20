import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from ponvara.github_app import AppTokens, token_for
from ponvara.github_issues import GitHubIssuesClient

_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_PEM = _KEY.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
).decode()


class _GitHub:
    """A fake GitHub: the App is installed on a user account and an organisation."""

    def __init__(self):
        self.calls = []
        self.jwts = []
        self.issued = 0

    def __call__(self, request):
        self.calls.append((request.method, request.url.path))
        if request.url.path.startswith(("/orgs/", "/users/", "/app/")):
            self.jwts.append(request.headers["Authorization"].removeprefix("Bearer "))
        path = request.url.path
        if path == "/orgs/MagmaMoose/installation":
            return httpx.Response(200, json={"id": 11})
        if path == "/users/CalebSargeant/installation":
            return httpx.Response(200, json={"id": 22})
        if path.endswith("/installation"):
            return httpx.Response(404, json={"message": "Not Found"})
        if path.startswith("/app/installations/") and request.method == "POST":
            self.issued += 1
            inst = path.split("/")[3]
            return httpx.Response(
                201,
                json={"token": f"ghs_{inst}_{self.issued}", "expires_at": "2027-01-01T01:00:00Z"},
            )
        if path.endswith("/issues"):
            return httpx.Response(201, json={"auth": request.headers["Authorization"]})
        return httpx.Response(500)


def _tokens(fake, clock):
    return AppTokens(
        "https://api.github.test",
        "123",
        _PEM,
        client=httpx.Client(transport=httpx.MockTransport(fake)),
        clock=clock,
    )


def test_a_user_account_installation_is_found_after_the_org_lookup_misses():
    fake = _GitHub()
    now = [1798761600.0]  # 2027-01-01T00:00:00Z
    assert _tokens(fake, lambda: now[0])("CalebSargeant") == "ghs_22_1"
    assert ("GET", "/orgs/CalebSargeant/installation") in fake.calls
    claims = jwt.decode(
        fake.jwts[0],
        _KEY.public_key(),
        algorithms=["RS256"],
        options={"verify_iat": False, "verify_exp": False},
    )
    assert claims["iss"] == "123" and claims["exp"] - claims["iat"] <= 600


def test_tokens_are_cached_per_owner_and_renewed_before_expiry():
    fake = _GitHub()
    now = [1798761600.0]
    tokens = _tokens(fake, lambda: now[0])
    assert tokens("MagmaMoose") == "ghs_11_1"
    assert tokens("magmamoose") == "ghs_11_1"  # same owner, any case: from the cache
    assert tokens("CalebSargeant") == "ghs_22_2"  # another owner: its own installation
    now[0] += 3600 - 200  # inside the renewal window of the first token
    assert tokens("MagmaMoose") == "ghs_11_3"
    assert fake.issued == 3


def test_an_owner_without_the_app_is_an_error_not_a_silent_skip():
    fake = _GitHub()
    with pytest.raises(LookupError):
        _tokens(fake, lambda: 1798761600.0)("someone-else")


def test_a_key_with_escaped_newlines_still_signs():
    fake = _GitHub()
    tokens = AppTokens(
        "https://api.github.test",
        "123",
        _PEM.replace("\n", "\\n"),
        client=httpx.Client(transport=httpx.MockTransport(fake)),
        clock=lambda: 1798761600.0,
    )
    assert tokens("MagmaMoose") == "ghs_11_1"


def test_the_issues_client_presents_the_owners_installation_token():
    fake = _GitHub()
    client = httpx.Client(transport=httpx.MockTransport(fake))
    tokens = AppTokens(
        "https://api.github.test", "123", _PEM, client=client, clock=lambda: 1798761600.0
    )
    gh = GitHubIssuesClient("https://api.github.test", tokens, client=client)
    out = gh.create_issue(
        "CalebSargeant", "timesheet", title="t", body="b", labels=[], assignees=[]
    )
    assert out["auth"] == "Bearer ghs_22_1"


def test_a_fixed_token_is_used_as_is():
    assert token_for("pat", "anyone") == "pat"
