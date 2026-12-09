"""
HTTP client seam — wraps retry/backoff/timeout for external API calls.

Deep module: hides httpx details, retry policy and backoff behind a simple
protocol. API callers depend on the seam, not on httpx directly, so they can
be unit-tested with a fake client and share one retry/backoff policy.
"""
import asyncio
import httpx
import logging
from typing import Any, Dict, Optional, Protocol, runtime_checkable

logger = logging.getLogger(__name__)


@runtime_checkable
class HttpClientProtocol(Protocol):
    """Seam for making HTTP requests with retries and backoff."""

    async def get(
        self,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        params: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None,
    ) -> httpx.Response:
        ...

    async def post(
        self,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        json: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None,
    ) -> httpx.Response:
        ...


class HttpxClient:
    """Concrete httpx-based client with retry/backoff on 429 and timeouts.

    Returns the response as-is so callers can handle status codes (401/404 etc.);
    only retries on 429 and transport errors.
    """

    def __init__(self, max_retries: int = 3, backoff_base: float = 2.0, timeout: float = 30.0):
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self.timeout = timeout

    async def _request(
        self,
        method: str,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        params: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None,
    ) -> httpx.Response:
        timeout = timeout or self.timeout
        last_exc: Optional[Exception] = None
        for attempt in range(self.max_retries):
            try:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    resp = await client.request(method, url, headers=headers, params=params, json=json)
                    if resp.status_code == 429 and attempt < self.max_retries - 1:
                        backoff = self.backoff_base * (2 ** attempt)
                        logger.warning(f"HTTP 429 rate limited on {url}, retrying in {backoff:.1f}s")
                        await asyncio.sleep(backoff)
                        continue
                    return resp
            except httpx.TransportError as e:
                last_exc = e
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(self.backoff_base)
                    continue
                raise
        if last_exc is not None:
            raise last_exc
        raise RuntimeError("unreachable")

    async def get(
        self,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        params: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None,
    ) -> httpx.Response:
        return await self._request("GET", url, headers=headers, params=params, timeout=timeout)

    async def post(
        self,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        json: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None,
    ) -> httpx.Response:
        return await self._request("POST", url, headers=headers, json=json, timeout=timeout)
