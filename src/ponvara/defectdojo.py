"""DefectDojo REST client (httpx): reimport scans, and read and dismiss findings for the
issue push.

Uses a **provisioned** API token (no Django ORM token-minting), which is what lets
ponvara run on a slim image decoupled from DefectDojo's version.
"""

from __future__ import annotations

import httpx

from ponvara import __version__

FPF_SCAN_TYPE = "Dependency Track Finding Packaging Format (FPF) Export"

_PAGE = 100
# The most findings one product yields per run. They come worst first (numerical_severity
# S0 = Critical), so a product past the cap loses its least severe findings, never a Critical.
FINDINGS_LIMIT = 500
_USER_AGENT = f"ponvara/{__version__} (+https://github.com/MagmaMoose/ponvara)"


class DefectDojoClient:
    def __init__(
        self,
        base_url: str,
        token: str,
        *,
        client: httpx.Client,
        timeout: float = 300.0,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._token = token
        self._client = client
        self._timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Token {self._token}", "User-Agent": _USER_AGENT}

    def reimport(
        self,
        *,
        scan_type: str,
        file_bytes: bytes,
        filename: str,
        product_name: str,
        product_type: str,
        engagement: str,
        test_title: str | None = None,
    ) -> dict:
        """reimport-scan any report; auto-creates product/engagement/test, dedups.

        ``test_title`` disambiguates multiple tests that share a ``scan_type`` in
        the same engagement (e.g. Dependabot vs secret scanning, both imported as
        ``Generic Findings Import``).
        """
        data = {
            "scan_type": scan_type,
            "product_type_name": product_type,
            "product_name": product_name,
            "engagement_name": engagement,
            "auto_create_context": "true",
            "active": "true",
            "close_old_findings": "true",
            "minimum_severity": "Info",
        }
        if test_title:
            data["test_title"] = test_title
        files = {"file": (filename, file_bytes, "application/json")}
        resp = self._client.post(
            f"{self._base}/api/v2/reimport-scan/",
            headers=self._headers(),
            data=data,
            files=files,
            timeout=self._timeout,
        )
        resp.raise_for_status()
        return resp.json()

    def reimport_fpf(
        self,
        *,
        product_name: str,
        product_type: str,
        engagement: str,
        fpf_bytes: bytes,
    ) -> dict:
        """reimport-scan a Dependency-Track FPF export (thin wrapper over reimport)."""
        return self.reimport(
            scan_type=FPF_SCAN_TYPE,
            file_bytes=fpf_bytes,
            filename="findings.json",
            product_name=product_name,
            product_type=product_type,
            engagement=engagement,
        )

    def _paginate(self, path: str, params: dict[str, str | int], limit: int) -> list[dict]:
        """Follow DefectDojo's ``next`` links until ``limit`` results are read."""
        out: list[dict] = []
        url: str | None = f"{self._base}/api/v2/{path}"
        query: dict[str, str | int] | None = {**params, "limit": _PAGE}
        while url and len(out) < limit:
            resp = self._client.get(
                url, headers=self._headers(), params=query, timeout=self._timeout
            )
            resp.raise_for_status()
            payload = resp.json()
            out.extend(r for r in payload.get("results") or [] if isinstance(r, dict))
            url = payload.get("next")
            query = None  # ``next`` already carries the query string
        return out[:limit]

    def product_names(self, *, limit: int = 2000) -> list[str]:
        """Every product's name, as DefectDojo spells it."""
        return [str(p["name"]) for p in self._paginate("products/", {}, limit) if p.get("name")]

    def open_findings(
        self, product_name: str, *, verified_only: bool, limit: int = FINDINGS_LIMIT
    ) -> list[dict]:
        """A product's findings that are active, not a false positive, not risk accepted and
        not a duplicate (and verified, when ``verified_only``). The filters are DefectDojo's;
        the caller checks them again so a server that ignores one cannot turn a dismissed
        finding into an issue. They come worst first, so ``limit`` trims the least severe."""
        params: dict[str, str | int] = {
            "product_name": product_name,
            "o": "numerical_severity",
            "active": "true",
            "false_p": "false",
            "risk_accepted": "false",
            "duplicate": "false",
        }
        if verified_only:
            params["verified"] = "true"
        return self._paginate("findings/", params, limit)

    def finding(self, finding_id: int) -> dict | None:
        """One finding, whatever its state, or None when DefectDojo has none by that id."""
        resp = self._client.get(
            f"{self._base}/api/v2/findings/{int(finding_id)}/",
            headers=self._headers(),
            timeout=self._timeout,
        )
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.json()

    def findings_by_hash(
        self, product_name: str, hash_code: str, *, limit: int = 100
    ) -> list[dict]:
        """A product's findings whose hash contains ``hash_code``, whatever their state.
        DefectDojo matches the hash as a substring; the caller keeps exact matches."""
        params: dict[str, str | int] = {"product_name": product_name, "hash_code": hash_code}
        return self._paginate("findings/", params, limit)

    def add_note(self, finding_id: int, entry: str) -> None:
        """Add a note to a finding (used to record the issue Ponvara filed for it)."""
        resp = self._client.post(
            f"{self._base}/api/v2/findings/{int(finding_id)}/notes/",
            headers=self._headers(),
            json={"entry": entry},
            timeout=self._timeout,
        )
        resp.raise_for_status()

    def mark_false_positive(self, finding_id: int) -> None:
        """Mark a finding a false positive: inactive, and unverified as DefectDojo requires.
        A reimport keeps that status, because it never takes one from the scanner."""
        resp = self._client.patch(
            f"{self._base}/api/v2/findings/{int(finding_id)}/",
            headers=self._headers(),
            json={"active": False, "verified": False, "false_p": True},
            timeout=self._timeout,
        )
        resp.raise_for_status()
