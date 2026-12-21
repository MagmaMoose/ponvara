import json

import httpx
import pytest

from ponvara.defectdojo import DefectDojoClient


def test_reimport_fpf_posts_multipart():
    seen = {}

    def handler(request):
        seen["path"] = request.url.path
        seen["auth"] = request.headers.get("Authorization")
        seen["body"] = request.content
        return httpx.Response(201, json={"test_id": 5})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    dd = DefectDojoClient("http://dd", "tok", client=client)
    res = dd.reimport_fpf(
        product_name="svc", product_type="Dependency-Track", engagement="DT", fpf_bytes=b'{"x": 1}'
    )

    assert res["test_id"] == 5
    assert seen["path"] == "/api/v2/reimport-scan/"
    assert seen["auth"] == "Token tok"
    assert b"Dependency Track Finding Packaging Format" in seen["body"]
    assert b"svc" in seen["body"]


def test_reimport_raises_on_http_error():
    def handler(request):
        return httpx.Response(400, json={"detail": "bad"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    dd = DefectDojoClient("http://dd", "tok", client=client)
    with pytest.raises(httpx.HTTPStatusError):
        dd.reimport_fpf(product_name="x", product_type="t", engagement="e", fpf_bytes=b"{}")


def test_open_findings_filters_and_follows_next():
    calls = []

    def handler(request):
        calls.append(request.url)
        if request.url.params.get("offset") == "100":
            return httpx.Response(200, json={"results": [{"id": 2}], "next": None})
        return httpx.Response(
            200,
            json={"results": [{"id": 1}], "next": "https://dd/api/v2/findings/?offset=100"},
        )

    dd = DefectDojoClient(
        "https://dd", "tok", client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    out = dd.open_findings("o/r", verified_only=True)
    assert [f["id"] for f in out] == [1, 2]
    first = calls[0].params
    assert first["product_name"] == "o/r"
    assert first["active"] == "true" and first["false_p"] == "false"
    assert first["risk_accepted"] == "false" and first["verified"] == "true"
    # Worst first, so the per-product cap trims the least severe findings.
    assert first["o"] == "numerical_severity"


def test_open_findings_without_verified_filter():
    seen = {}

    def handler(request):
        seen["params"] = request.url.params
        return httpx.Response(200, json={"results": [], "next": None})

    dd = DefectDojoClient(
        "https://dd", "tok", client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    dd.open_findings("o/r", verified_only=False)
    assert "verified" not in seen["params"]


def test_product_names_and_add_note():
    seen = {}

    def handler(request):
        if request.url.path == "/api/v2/products/":
            return httpx.Response(
                200, json={"results": [{"name": "a/b"}, {"name": ""}], "next": None}
            )
        seen["path"] = request.url.path
        seen["body"] = request.content
        return httpx.Response(201, json={})

    dd = DefectDojoClient(
        "https://dd", "tok", client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    assert dd.product_names() == ["a/b"]
    dd.add_note(7, "filed")
    assert seen["path"] == "/api/v2/findings/7/notes/"
    assert b"filed" in seen["body"]


def test_mark_false_positive_patches_the_status():
    seen = {}

    def handler(request):
        seen["method"] = request.method
        seen["path"] = request.url.path
        seen["json"] = json.loads(request.content)
        return httpx.Response(200, json={})

    dd = DefectDojoClient(
        "https://dd", "tok", client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    dd.mark_false_positive(15127)
    assert (seen["method"], seen["path"]) == ("PATCH", "/api/v2/findings/15127/")
    assert seen["json"] == {"active": False, "verified": False, "false_p": True}


def test_finding_reads_one_and_404_is_none():
    def handler(request):
        if request.url.path.endswith("/404/"):
            return httpx.Response(404, json={})
        return httpx.Response(200, json={"id": 7, "active": False})

    dd = DefectDojoClient(
        "https://dd", "tok", client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    assert dd.finding(7) == {"id": 7, "active": False}
    assert dd.finding(404) is None


def test_findings_by_hash_filters_on_product_and_hash():
    seen = []

    def handler(request):
        seen.append(dict(request.url.params))
        return httpx.Response(200, json={"results": [{"id": 1}], "next": None})

    dd = DefectDojoClient(
        "https://dd", "tok", client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    assert dd.findings_by_hash("o/r", "abc") == [{"id": 1}]
    assert seen[0]["product_name"] == "o/r" and seen[0]["hash_code"] == "abc"
