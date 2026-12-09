"""
Company House client — UK company registry search, company details and officers.

Deep module: hides the Companies House REST API behind a small interface.
Depends on the HttpClientProtocol seam, not on httpx directly, so entity
resolution can be tested with a fake HTTP client.
"""
import base64
import logging
from typing import Dict, List, Any

from stages.http_client import HttpClientProtocol, HttpxClient

logger = logging.getLogger(__name__)


class CompanyHouseClient:
    """Client for the UK Companies House API.

    Uses Basic Auth with the API key as username and an empty password.
    """

    def __init__(
        self,
        api_key: str,
        base_url: str,
        http: HttpClientProtocol,
        timeout_seconds: int = 30,
    ):
        self.api_key = api_key
        self.base_url = base_url
        self.http = http
        self.timeout = timeout_seconds

    @classmethod
    def from_config(cls, config: Dict[str, Any]) -> "CompanyHouseClient":
        """Build from a Companies House config section."""
        ch_config = config.get("companies_house", {})
        http = HttpxClient(timeout=ch_config.get("timeout_seconds", 30))
        return cls(
            api_key=ch_config.get("api_key", ""),
            base_url=ch_config.get(
                "base_url", "https://api.company-information.service.gov.uk"
            ),
            http=http,
            timeout_seconds=ch_config.get("timeout_seconds", 30),
        )

    def _auth(self) -> Dict[str, str]:
        credentials = base64.b64encode(f"{self.api_key}:".encode()).decode()
        return {"Authorization": f"Basic {credentials}"}

    async def search_companies(self, query: str, items_per_page: int = 10) -> List[Dict[str, Any]]:
        """Search Companies House for company matches."""
        url = f"{self.base_url}/search/companies"
        headers = self._auth()
        params = {"q": query, "items_per_page": items_per_page}
        resp = await self.http.get(url, headers=headers, params=params, timeout=self.timeout)
        if resp.status_code == 401:
            print("  [!] Companies House auth failed - check API key")
            return []
        resp.raise_for_status()
        return resp.json().get('items', [])

    async def get_company_details(self, company_number: str) -> Dict[str, Any]:
        """Get full company details from Companies House."""
        url = f"{self.base_url}/company/{company_number}"
        headers = self._auth()
        resp = await self.http.get(url, headers=headers, timeout=self.timeout)
        if resp.status_code == 404:
            return {}
        resp.raise_for_status()
        return resp.json()

    async def get_company_officers(self, company_number: str) -> List[Dict[str, Any]]:
        """Get company officers (directors) from Companies House."""
        url = f"{self.base_url}/company/{company_number}/officers"
        headers = self._auth()
        resp = await self.http.get(url, headers=headers, timeout=self.timeout)
        if resp.status_code == 404:
            return []
        resp.raise_for_status()
        return resp.json().get('items', [])
