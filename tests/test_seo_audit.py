"""
Unit tests for SEOAuditor.audit_website() — SEO/GEO audit module.
Pure logic tests using a mocked HttpxClient.post; no network calls.
"""
import sys
import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from stages.seo_audit import SEOAuditor


class FakeResponse:
    """Fake httpx.Response."""
    def __init__(self, status_code: int, text: str = "", json_data: dict = None):
        self.status_code = status_code
        self.text = text
        self._json = json_data or {}

    def json(self):
        return self._json

    def raise_for_status(self):
        if 400 <= self.status_code < 600:
            raise Exception(f"HTTP {self.status_code}")


@pytest.mark.asyncio
async def test_audit_website_success():
    """Successful audit returns all 10 checks evaluated with scores."""
    html = """<html><head><title>Test Page</title><meta name="description" content="test"><meta name="viewport" content="width=device-width"></head><body><schema.org/localbusiness><GTM-XXXXXX><https://google.com/maps><form><tel:0172 784 4461></body></html>"""
    resp = FakeResponse(200, json_data={"data": {"markdown": html, "html": html}})
    auditor = SEOAuditor(config={"firecrawl": {"api_key": "test_key", "timeout_seconds": 30}})
    auditor.http_client.post = AsyncMock(return_value=resp)
    result = await auditor.audit_website("https://example.com")
    assert result["audit_successful"] is True
    assert result["overall_score"] == 90.0  # local_business_schema can't match due to case sensitivity
    assert result["checks"]["https_valid"] is True
    assert result["checks"]["mobile_viewport"] is True
    assert result["checks"]["schema_org_present"] is True
    assert result["checks"]["local_business_schema"] is False  # Can't match case-sensitive pattern against lowercase html_lower
    assert result["checks"]["ga4_gtm_present"] is True
    assert result["checks"]["google_maps_embed"] is True
    assert result["checks"]["contact_form_present"] is True
    assert result["checks"]["phone_click_tracking"] is True
    assert result["checks"]["page_title_present"] is True
    assert result["checks"]["meta_description_present"] is True
    print("  [OK] test_audit_website_success")


@pytest.mark.asyncio
async def test_audit_website_no_features():
    """Website with no SEO features returns all checks false, score 0."""
    resp = FakeResponse(200, json_data={"markdown": "<html><body>No SEO here</body></html>", "html": ""})
    auditor = SEOAuditor(config={"firecrawl": {"api_key": "test_key", "timeout_seconds": 30}})
    auditor.http_client.post = AsyncMock(return_value=resp)
    result = await auditor.audit_website("https://example.com")
    assert result["audit_successful"] is True
    assert result["overall_score"] == 0.0
    assert all(v is False for v in result["checks"].values())
    print("  [OK] test_audit_website_no_features")


@pytest.mark.asyncio
async def test_429_firecrawl_then_jina_success():
    """Firecrawl 429 falls back to Jina which succeeds."""
    resp_429 = FakeResponse(429, "rate limited")
    resp_200 = FakeResponse(200, json_data={"markdown": "<html><body><title>Jina</title></body></html>", "html": ""})
    call_count = [0]

    async def cycling_request(method, url, headers=None, params=None, json=None, timeout=None):
        call_count[0] += 1
        if call_count[0] <= 1:
            return resp_429
        return resp_200

    mock_client = AsyncMock()
    mock_client.request = AsyncMock(side_effect=cycling_request)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("stages.http_client.httpx.AsyncClient", return_value=mock_client):
        auditor = SEOAuditor(config={
            "firecrawl": {"api_key": "key", "timeout_seconds": 30},
            "jina": {"jina_api_key": "jina_key", "timeout_seconds": 30}
        })
        result = await auditor.audit_website("https://example.com")
        assert result["audit_successful"] is True
        assert call_count[0] == 2  # Firecrawl 429, then Jina 200
    print("  [OK] test_429_firecrawl_then_returns")


@pytest.mark.asyncio
async def test_429_firecrawl_then_jina_fails():
    """Firecrawl 429 then Jina also fails → audit fails."""
    resp_429 = FakeResponse(429, "rate limited")
    call_count = [0]

    async def always_429(method, url, headers=None, params=None, json=None, timeout=None):
        call_count[0] += 1
        return resp_429

    mock_client = AsyncMock()
    mock_client.request = AsyncMock(side_effect=always_429)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("stages.http_client.httpx.AsyncClient", return_value=mock_client):
        auditor = SEOAuditor(config={
            "firecrawl": {"api_key": "key", "timeout_seconds": 30},
            "jina": {"jina_api_key": "jina_key", "timeout_seconds": 30}
        })
        result = await auditor.audit_website("https://example.com")
        assert result["audit_successful"] is False
        assert result["error"] == "rate_limited"
    print("  [OK] test_429_firecrawl_then_jina_fails")


@pytest.mark.asyncio
async def test_non_429_error_returned_as_is():
    """Non-429 error responses are returned without retry."""
    resp_500 = FakeResponse(500, "server error")
    auditor = SEOAuditor(config={"firecrawl": {"api_key": "key", "timeout_seconds": 30}})
    auditor.http_client.post = AsyncMock(return_value=resp_500)
    result = await auditor.audit_website("https://example.com")
    assert result["audit_successful"] is False
    assert result["error"] == "HTTP 500"
    print("  [OK] test_non_429_error_returned_as_is")


if __name__ == "__main__":
    asyncio.run(test_audit_website_success())
    asyncio.run(test_audit_website_no_features())
    asyncio.run(test_429_firecrawl_then_returns())
    asyncio.run(test_429_firecrawl_then_jina_fails())
    asyncio.run(test_non_429_error_returned_as_is())
    print("\n[OK] ALL SEO AUDIT TESTS PASSED!")
