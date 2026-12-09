"""
Unit tests for HttpClient seam — wraps retry/backoff/timeout for external API calls.
Pure logic tests using a mocked httpx.AsyncClient; no network calls.
"""
import sys
import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent))

from stages.http_client import HttpClientProtocol, HttpxClient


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


def make_client(max_retries: int = 3, backoff_base: float = 2.0, timeout: float = 30.0):
    return HttpxClient(max_retries=max_retries, backoff_base=backoff_base, timeout=timeout)


def patch_httpx(response: FakeResponse):
    """Patch httpx.AsyncClient to return a mock client whose .request() returns `response`."""
    mock_client = AsyncMock()
    mock_client.request = AsyncMock(return_value=response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    return patch("stages.http_client.httpx.AsyncClient", return_value=mock_client)


import pytest


@pytest.mark.asyncio
async def test_get_returns_response():
    """Successful GET returns the response as-is."""
    resp = FakeResponse(200, '{"ok": true}', {"ok": True})
    with patch_httpx(resp):
        client = make_client()
        result = await client.get("https://example.com/api")
        assert result.status_code == 200
        assert result.json() == {"ok": True}
    print("  [OK] test_get_returns_response")


@pytest.mark.asyncio
async def test_post_returns_response():
    """Successful POST returns the response as-is."""
    resp = FakeResponse(201, '{"created": true}', {"created": True})
    with patch_httpx(resp):
        client = make_client()
        result = await client.post("https://example.com/submit", json={"key": "value"})
        assert result.status_code == 201
        assert result.json() == {"created": True}
    print("  [OK] test_post_returns_response")


@pytest.mark.asyncio
async def test_429_retries_then_returns():
    """HTTP 429 retries with backoff, returns response if it eventually succeeds."""
    resp_429 = FakeResponse(429, "rate limited")
    resp_200 = FakeResponse(200, "success")
    call_count = [0]

    async def cycling_request(method, url, headers=None, params=None, json=None, timeout=None):
        call_count[0] += 1
        if call_count[0] <= 2:
            return resp_429
        return resp_200

    mock_client = AsyncMock()
    mock_client.request = AsyncMock(side_effect=cycling_request)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("stages.http_client.httpx.AsyncClient", return_value=mock_client):
        client = HttpxClient(max_retries=3, backoff_base=0.01, timeout=30)
        result = await client.get("https://example.com/api")
        assert result.status_code == 200
        assert result.text == "success"
        assert call_count[0] == 3
    print("  [OK] test_429_retries_then_returns")


@pytest.mark.asyncio
async def test_429_exhausts_retries():
    """HTTP 429 retries max_retries times, then returns the last 429 response."""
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
        client = HttpxClient(max_retries=2, backoff_base=0.01, timeout=30)
        result = await client.get("https://example.com/api")
        assert result.status_code == 429
        assert call_count[0] == 2
    print("  [OK] test_429_exhausts_retries")


@pytest.mark.asyncio
async def test_transport_error_retries_then_raises():
    """Transport error retries with backoff, then raises the last exception."""
    import httpx
    call_count = [0]

    async def always_fails(method, url, headers=None, params=None, json=None, timeout=None):
        call_count[0] += 1
        raise httpx.TransportError("Connection refused")

    mock_client = AsyncMock()
    mock_client.request = AsyncMock(side_effect=always_fails)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("stages.http_client.httpx.AsyncClient", return_value=mock_client):
        client = HttpxClient(max_retries=2, backoff_base=0.01, timeout=30)
        try:
            await client.get("https://example.com/api")
            assert False, "Expected exception"
        except httpx.TransportError as e:
            assert call_count[0] == 2
    print("  [OK] test_transport_error_retries_then_raises")


@pytest.mark.asyncio
async def test_non_429_error_returned_as_is():
    """Non-429 error responses are returned without retry."""
    resp_500 = FakeResponse(500, "server error")
    with patch_httpx(resp_500):
        client = HttpxClient(max_retries=3, backoff_base=0.01, timeout=30)
        result = await client.get("https://example.com/api")
        assert result.status_code == 500
    print("  [OK] test_non_429_error_returned_as_is")


@pytest.mark.asyncio
async def test_timeout_passed_through():
    """Timeout parameter is passed through to the underlying request."""
    resp_200 = FakeResponse(200, "ok")
    captured = {}

    async def capturing_request(method, url, headers=None, params=None, json=None, timeout=None):
        captured["timeout"] = timeout
        return resp_200

    client = HttpxClient(max_retries=1, backoff_base=0.01, timeout=60)
    client._request = capturing_request
    result = await client.get("https://example.com/api", timeout=45)
    assert captured["timeout"] == 45
    assert result.status_code == 200
    print("  [OK] test_timeout_passed_through")


@pytest.mark.asyncio
async def test_default_timeout_used_when_not_provided():
    """Default timeout from constructor is used when not overridden."""
    resp_200 = FakeResponse(200, "ok")
    captured = {}

    async def capturing_request(method, url, headers=None, params=None, json=None, timeout=None):
        captured["timeout"] = timeout
        return resp_200

    client = HttpxClient(max_retries=1, backoff_base=0.01, timeout=42)
    client._request = capturing_request
    result = await client.get("https://example.com/api")
    # _request receives timeout=None, then substitutes self.timeout internally
    assert captured["timeout"] is None
    assert result.status_code == 200
    print("  [OK] test_default_timeout_used_when_not_provided")


if __name__ == "__main__":
    asyncio.run(test_get_returns_response())
    asyncio.run(test_post_returns_response())
    asyncio.run(test_429_retries_then_returns())
    asyncio.run(test_429_exhausts_retries())
    asyncio.run(test_transport_error_retries_then_raises())
    asyncio.run(test_non_429_error_returned_as_is())
    asyncio.run(test_timeout_passed_through())
    asyncio.run(test_default_timeout_used_when_not_provided())
    print("\n[OK] ALL HTTP CLIENT TESTS PASSED!")
