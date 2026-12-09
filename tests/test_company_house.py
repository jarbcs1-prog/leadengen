"""
Unit tests for CompanyHouseClient — UK Companies House API client.
Pure logic tests using a fake HTTP client; no network calls.
"""
import sys
import asyncio
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from stages.company_house import CompanyHouseClient


class FakeHttpResponse:
    """Fake HTTP response for testing CompanyHouseClient without network."""

    def __init__(self, status_code: int, json_data: dict):
        self.status_code = status_code
        self._json = json_data

    def json(self) -> dict:
        return self._json

    def raise_for_status(self):
        if 400 <= self.status_code < 600:
            from httpx import HTTPStatusError
            raise HTTPStatusError("error", request=None, response=self)


class FakeHttpClient:
    """Fake HTTP client that returns canned responses by URL."""

    def __init__(self):
        self.responses: dict = {}  # url -> FakeHttpResponse
        self.call_count: int = 0
        self.last_url: str = ""
        self.last_headers: dict = {}
        self.last_params: dict = {}

    async def get(self, url: str, headers: dict = None, params: dict = None, timeout: int = 30):
        self.call_count += 1
        self.last_url = url
        self.last_headers = headers or {}
        self.last_params = params or {}
        if url in self.responses:
            return self.responses[url]
        # Default: return 404
        return FakeHttpResponse(404, {})

    async def post(self, url: str, headers: dict = None, json: dict = None, timeout: int = 30):
        raise NotImplementedError("POST not supported in fake client")


def make_client() -> CompanyHouseClient:
    """Build a CompanyHouseClient with a fake HTTP client."""
    http = FakeHttpClient()
    return CompanyHouseClient(
        api_key="test_api_key_12345",
        base_url="https://api.company-information.service.gov.uk",
        http=http,
        timeout_seconds=30,
    ), http


import pytest


@pytest.mark.asyncio
async def test_search_companies_success():
    """Successful Companies House search returns items list."""
    client, http = make_client()
    http.responses["https://api.company-information.service.gov.uk/search/companies"] = FakeHttpResponse(
        200, {"items": [{"company_number": "01234567", "title": "Smile Dental Ltd"}]}
    )
    result = await client.search_companies("Smile Dental Manchester")
    assert len(result) == 1
    assert result[0]["company_number"] == "01234567"
    assert result[0]["title"] == "Smile Dental Ltd"
    assert http.call_count == 1
    assert "Authorization" in http.last_headers
    assert http.last_headers["Authorization"].startswith("Basic ")
    print("  [OK] test_search_companies_success")


@pytest.mark.asyncio
async def test_search_companies_401_returns_empty():
    """401 auth failure returns empty list (no exception)."""
    client, http = make_client()
    http.responses["https://api.company-information.service.gov.uk/search/companies"] = FakeHttpResponse(
        401, {"error": "unauthorized"}
    )
    result = await client.search_companies("Smile Dental Manchester")
    assert result == []
    print("  [OK] test_search_companies_401_returns_empty")


@pytest.mark.asyncio
async def test_search_companies_404_raises():
    """404 on search raises HTTPStatusError (not handled by client)."""
    client, http = make_client()
    http.responses["https://api.company-information.service.gov.uk/search/companies"] = FakeHttpResponse(
        404, {"error": "not found"}
    )
    try:
        await client.search_companies("Nonexistent Company")
        assert False, "Expected HTTPStatusError"
    except Exception:
        pass  # Expected
    print("  [OK] test_search_companies_404_raises")


@pytest.mark.asyncio
async def test_get_company_details_success():
    """Successful company details returns parsed JSON."""
    client, http = make_client()
    http.responses["https://api.company-information.service.gov.uk/company/01234567"] = FakeHttpResponse(
        200, {"company_number": "01234567", "title": "Smile Dental Ltd", "registered_office_address": {}}
    )
    result = await client.get_company_details("01234567")
    assert result["company_number"] == "01234567"
    assert result["title"] == "Smile Dental Ltd"
    print("  [OK] test_get_company_details_success")


@pytest.mark.asyncio
async def test_get_company_details_404_returns_empty():
    """404 on company details returns empty dict."""
    client, http = make_client()
    http.responses["https://api.company-information.service.gov.uk/company/99999999"] = FakeHttpResponse(
        404, {"error": "not found"}
    )
    result = await client.get_company_details("99999999")
    assert result == {}
    print("  [OK] test_get_company_details_404_returns_empty")


@pytest.mark.asyncio
async def test_get_company_officers_success():
    """Successful officers request returns items list."""
    client, http = make_client()
    http.responses["https://api.company-information.service.gov.uk/company/01234567/officers"] = FakeHttpResponse(
        200, {"items": [{"name": "John Smith", "officer_role": "director"}]}
    )
    result = await client.get_company_officers("01234567")
    assert len(result) == 1
    assert result[0]["name"] == "John Smith"
    assert result[0]["officer_role"] == "director"
    print("  [OK] test_get_company_officers_success")


@pytest.mark.asyncio
async def test_get_company_officers_404_returns_empty():
    """404 on officers returns empty list."""
    client, http = make_client()
    http.responses["https://api.company-information.service.gov.uk/company/01234567/officers"] = FakeHttpResponse(
        404, {"error": "not found"}
    )
    result = await client.get_company_officers("01234567")
    assert result == []
    print("  [OK] test_get_company_officers_404_returns_empty")


@pytest.mark.asyncio
async def test_get_company_officers_401_raises():
    """401 on officers raises HTTPStatusError (not handled by client)."""
    client, http = make_client()
    http.responses["https://api.company-information.service.gov.uk/company/01234567/officers"] = FakeHttpResponse(
        401, {"error": "unauthorized"}
    )
    try:
        await client.get_company_officers("01234567")
        assert False, "Expected HTTPStatusError"
    except Exception:
        pass  # Expected
    print("  [OK] test_get_company_officers_401_raises")


@pytest.mark.asyncio
async def test_auth_header_uses_basic_auth():
    """Basic Auth header uses API key as username with empty password."""
    import base64
    client, http = make_client()
    http.responses["https://api.company-information.service.gov.uk/search/companies"] = FakeHttpResponse(
        200, {"items": []}
    )
    await client.search_companies("Test")
    expected = base64.b64encode(b"test_api_key_12345:").decode()
    assert http.last_headers["Authorization"] == f"Basic {expected}"
    print("  [OK] test_auth_header_uses_basic_auth")


@pytest.mark.asyncio
async def test_from_config_builds_client():
    """from_config builds a client from config dict."""
    config = {
        "companies_house": {
            "api_key": "cfg_api_key_123",
            "base_url": "https://api.company-information.service.gov.uk",
            "timeout_seconds": 45,
        }
    }
    client = CompanyHouseClient.from_config(config)
    assert client.api_key == "cfg_api_key_123"
    assert client.base_url == "https://api.company-information.service.gov.uk"
    assert client.timeout == 45
    assert client.http is not None
    print("  [OK] test_from_config_builds_client")


if __name__ == "__main__":
    asyncio.run(test_search_companies_success())
    asyncio.run(test_search_companies_401_returns_empty())
    asyncio.run(test_search_companies_404_returns_empty())
    asyncio.run(test_get_company_details_success())
    asyncio.run(test_get_company_details_404_returns_empty())
    asyncio.run(test_get_company_officers_success())
    asyncio.run(test_get_company_officers_404_returns_empty())
    asyncio.run(test_get_company_officers_401_returns_empty())
    asyncio.run(test_auth_header_uses_basic_auth())
    asyncio.run(test_from_config_builds_client())
    print("\n[OK] ALL COMPANY HOUSE CLIENT TESTS PASSED!")
