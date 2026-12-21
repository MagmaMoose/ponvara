import json

import httpx
import pytest

from ponvara.github_issues import GitHubIssuesClient


def test_issues_with_label_pages_and_drops_pull_requests():
    calls = []

    def handler(request):
        calls.append(str(request.url))
        if "page=2" in str(request.url):
            return httpx.Response(200, json=[{"number": 3, "body": "c"}])
        return httpx.Response(
            200,
            json=[{"number": 1, "body": "a"}, {"number": 2, "pull_request": {}}],
            headers={"Link": '<https://api.test/repos/o/r/issues?page=2>; rel="next"'},
        )

    gh = GitHubIssuesClient(
        "https://api.test", "tok", client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    issues = gh.issues_with_label("o", "r", "ponvara")
    assert [i["number"] for i in issues] == [1, 3]
    assert "labels=ponvara" in calls[0] and "state=all" in calls[0]


def test_create_issue_posts_labels_and_assignees():
    seen = {}

    def handler(request):
        seen["path"] = request.url.path
        seen["auth"] = request.headers["Authorization"]
        seen["json"] = json.loads(request.content)
        return httpx.Response(201, json={"html_url": "https://github.com/o/r/issues/9"})

    gh = GitHubIssuesClient(
        "https://api.test", "tok", client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    out = gh.create_issue("o", "r", title="t", body="b", labels=["ponvara"], assignees=["x"])
    assert out["html_url"].endswith("/9")
    assert seen["path"] == "/repos/o/r/issues"
    assert seen["auth"] == "Bearer tok"
    assert seen["json"] == {"title": "t", "body": "b", "labels": ["ponvara"], "assignees": ["x"]}


def test_create_issue_raises_on_error():
    gh = GitHubIssuesClient(
        "https://api.test",
        "tok",
        client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(410))),
    )
    with pytest.raises(httpx.HTTPStatusError):
        gh.create_issue("o", "r", title="t", body="b", labels=[], assignees=[])


def test_advisory_reads_one_and_404_is_none():
    def handler(request):
        if request.url.path == "/advisories/GHSA-aaaa-bbbb-cccc":
            return httpx.Response(200, json={"withdrawn_at": "2026-11-18T15:38:56Z"})
        return httpx.Response(404, json={"message": "Not Found"})

    gh = GitHubIssuesClient(
        "https://api.test", "tok", client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    assert gh.advisory("o", "GHSA-aaaa-bbbb-cccc") == {"withdrawn_at": "2026-11-18T15:38:56Z"}
    assert gh.advisory("o", "GHSA-zzzz-zzzz-zzzz") is None


def test_close_issue_says_why_then_closes_as_not_planned():
    calls = []

    def handler(request):
        calls.append((request.method, request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={})

    gh = GitHubIssuesClient(
        "https://api.test", "tok", client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    gh.close_issue("o", "r", 586, comment="withdrawn")
    assert calls == [
        ("POST", "/repos/o/r/issues/586/comments", {"body": "withdrawn"}),
        ("PATCH", "/repos/o/r/issues/586", {"state": "closed", "state_reason": "not_planned"}),
    ]


def test_update_issue_body_patches_the_body():
    seen = {}

    def handler(request):
        seen["method"], seen["path"] = request.method, request.url.path
        seen["json"] = json.loads(request.content)
        return httpx.Response(200, json={})

    gh = GitHubIssuesClient(
        "https://api.test", "tok", client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    gh.update_issue_body("o", "r", 7, body="new")
    assert seen == {"method": "PATCH", "path": "/repos/o/r/issues/7", "json": {"body": "new"}}


def test_issue_reads_one():
    def handler(request):
        assert (request.method, request.url.path) == ("GET", "/repos/o/r/issues/7")
        return httpx.Response(200, json={"number": 7, "body": "b"})

    gh = GitHubIssuesClient(
        "https://api.test", "tok", client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    assert gh.issue("o", "r", 7)["body"] == "b"


def test_close_issue_takes_a_reason():
    calls = []

    def handler(request):
        calls.append(json.loads(request.content))
        return httpx.Response(200, json={})

    gh = GitHubIssuesClient(
        "https://api.test", "tok", client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    gh.close_issue("o", "r", 4, comment="fixed", reason="completed")
    assert calls[1] == {"state": "closed", "state_reason": "completed"}


def test_close_issue_without_a_comment_only_closes():
    calls = []

    def handler(request):
        calls.append((request.method, request.url.path))
        return httpx.Response(200, json={})

    gh = GitHubIssuesClient(
        "https://api.test", "tok", client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    gh.close_issue("o", "r", 4, comment=None, reason="completed")
    assert calls == [("PATCH", "/repos/o/r/issues/4")]


def test_issue_comments_pages():
    def handler(request):
        if "page=2" in str(request.url):
            return httpx.Response(200, json=[{"body": "b"}])
        return httpx.Response(
            200,
            json=[{"body": "a"}],
            headers={"Link": '<https://api.test/repos/o/r/issues/4/comments?page=2>; rel="next"'},
        )

    gh = GitHubIssuesClient(
        "https://api.test", "tok", client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    assert [c["body"] for c in gh.issue_comments("o", "r", 4)] == ["a", "b"]


def test_add_comment_posts_it():
    seen = {}

    def handler(request):
        seen["call"] = (request.method, request.url.path, json.loads(request.content))
        return httpx.Response(201, json={})

    gh = GitHubIssuesClient(
        "https://api.test", "tok", client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    gh.add_comment("o", "r", 10, body="hi")
    assert seen["call"] == ("POST", "/repos/o/r/issues/10/comments", {"body": "hi"})
