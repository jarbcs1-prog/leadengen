"""
SEO/GEO Audit Module — Audits business websites for local search visibility.

Uses Firecrawl to scrape websites and evaluates SEO/GEO readiness factors:
HTTPS validity, mobile viewport, Schema.org/LocalBusiness markup, GA4/GTM tracking,
Google Maps embed, contact form, phone click tracking, page title, meta description.
"""

import asyncio
import re
import logging
import time
from datetime import datetime
from typing import Dict, List, Any, Optional
from config_loader import load_config
from stages.http_client import HttpxClient

logger = logging.getLogger(__name__)


class SEOAuditor:
    """Audits business websites for SEO/GEO readiness."""

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or load_config()
        self.seo_config = self.config.get('seo_audit', {})
        self.firecrawl_config = self.config.get('firecrawl', {})
        # HTTP client seam with 429 retry/backoff for Firecrawl calls
        self.http_client = HttpxClient(timeout=self.firecrawl_config.get('timeout_seconds', 60))
        self._last_request_time = 0.0
        self._request_delay = self.seo_config.get('request_delay_seconds', 1.0)

    async def _rate_limit(self) -> None:
        """Enforce minimum interval between Firecrawl API requests."""
        now = time.time()
        elapsed = now - self._last_request_time
        if elapsed < self._request_delay:
            await asyncio.sleep(self._request_delay - elapsed)
        self._last_request_time = time.time()

    def _log_failure(self, url: str, error: str) -> None:
        """Log operational failures for later analysis."""
        logger.warning(f"SEO Audit Firecrawl failure: {url} — {error}")

    async def _scrape_jina(self, url: str) -> Dict[str, Any]:
        """Fallback scrape via Jina Reader API when Firecrawl is rate-limited."""
        jina_config = self.config.get('jina', {})
        api_key = jina_config.get('jina_api_key', '')
        if not api_key or api_key == 'your_jina_api_key_here':
            return {}

        jina_url = f"https://r.jina.ai/{url}"
        headers = {"Authorization": f"Bearer {api_key}"}

        try:
            resp = await self.http_client.get(jina_url, headers=headers)
            if resp.status_code == 200:
                return {"markdown": resp.text, "html": ""}
            self._log_failure(jina_url, f"HTTP {resp.status_code}")
            return {}
        except Exception as e:
            self._log_failure(jina_url, str(e))
            return {}

    async def audit_website(self, url: str) -> Dict[str, Any]:
        """Audit a website for SEO/GEO readiness.

        Args:
            url: Website URL to audit

        Returns:
            Dict with audit results including per-check pass/fail and scores
        """
        audit_result = {
            "url": url,
            "audited_at": datetime.now().isoformat(),
            "audit_successful": False,
            "checks": {},
            "scores": {},
        }

        try:
            await self._rate_limit()

            firecrawl_config = self.config.get('firecrawl', {})
            api_url = f"{firecrawl_config.get('base_url', 'https://api.firecrawl.dev/v1')}/scrape"
            headers = {
                "Authorization": f"Bearer {firecrawl_config.get('api_key', '')}",
                "Content-Type": "application/json"
            }
            payload = {
                "url": url,
                "formats": ["markdown", "html"],
                "onlyMainContent": False
            }

            resp = await self.http_client.post(api_url, headers=headers, json=payload)
            if resp.status_code == 429:
                # Try Jina fallback
                jina_result = await self._scrape_jina(url)
                if jina_result and jina_result.get('markdown'):
                    markdown = jina_result['markdown']
                    html = jina_result.get('html', '')
                    audit_result = self._evaluate_website(url, markdown, html)
                    return audit_result
                self._log_failure(url, "rate limited (429) after retries, Jina fallback failed")
                audit_result["error"] = "rate_limited"
                return audit_result
            resp.raise_for_status()
            data = resp.json().get('data', {})

            markdown = data.get('markdown', '') or ''
            html = data.get('html', '') or ''

            audit_result = self._evaluate_website(url, markdown, html)

        except Exception as e:
            self._log_failure(url, str(e))
            audit_result["error"] = str(e)

        return audit_result

    def _evaluate_website(self, url: str, markdown: str, html: str) -> Dict[str, Any]:
        """Evaluate website markdown and HTML for SEO/GEO readiness factors."""
        combined = (markdown + ' ' + html).lower()
        html_lower = html.lower()
        markdown_lower = markdown.lower()

        checks = {}
        scores = {}

        # 1. HTTPS valid
        has_https = bool(re.search(r'https://', html_lower)) or bool(re.search(r'https://', markdown_lower))
        checks['https_valid'] = has_https
        scores['https_valid'] = 100 if has_https else 0

        # 2. Mobile viewport meta tag
        has_viewport = bool(re.search(r'<meta[^>]+viewport[^>]*>', html_lower))
        checks['mobile_viewport'] = has_viewport
        scores['mobile_viewport'] = 100 if has_viewport else 0

        # 3. Schema.org markup present
        has_schema = bool(re.search(r'schema\.org', html_lower)) or bool(re.search(r'schema\.org', markdown_lower))
        checks['schema_org_present'] = has_schema
        scores['schema_org_present'] = 100 if has_schema else 0

        # 4. LocalBusiness schema specifically
        has_local_business = bool(re.search(r'schema\.org/LocalBusiness|"@type":\s*"LocalBusiness"', html_lower))
        checks['local_business_schema'] = has_local_business
        scores['local_business_schema'] = 100 if has_local_business else 0

        # 5. GA4/GTM tracking
        has_gtm = bool(re.search(r'gtm-', html_lower)) or bool(re.search(r'dataLayer', html_lower))
        has_ga4 = bool(re.search(r'g-[a-z0-9]+', html_lower)) or bool(re.search(r'gtag\(', html_lower))
        has_tracking = has_gtm or has_ga4
        checks['ga4_gtm_present'] = has_tracking
        scores['ga4_gtm_present'] = 100 if has_tracking else 0

        # 6. Google Maps embed
        has_maps_embed = bool(re.search(r'google\.com/maps', html_lower)) or bool(re.search(r'google\.com/maps', markdown_lower))
        checks['google_maps_embed'] = has_maps_embed
        scores['google_maps_embed'] = 100 if has_maps_embed else 0

        # 7. Contact form
        has_contact_form = bool(re.search(r'<form[^>]*>', html_lower)) or bool(re.search(r'contact', markdown_lower))
        checks['contact_form_present'] = has_contact_form
        scores['contact_form_present'] = 100 if has_contact_form else 0

        # 8. Phone click tracking (tel: links)
        has_tel_links = bool(re.search(r'tel:', html_lower))
        checks['phone_click_tracking'] = has_tel_links
        scores['phone_click_tracking'] = 100 if has_tel_links else 0

        # 9. Page title
        has_title = bool(re.search(r'<title[^>]*>.*?</title>', html_lower, re.DOTALL))
        checks['page_title_present'] = has_title
        scores['page_title_present'] = 100 if has_title else 0

        # 10. Meta description
        has_meta_description = bool(re.search(r'<meta[^>]+description[^>]*>', html_lower))
        checks['meta_description_present'] = has_meta_description
        scores['meta_description_present'] = 100 if has_meta_description else 0

        # Calculate overall score
        total_score = sum(scores.values())
        max_score = len(scores) * 100
        overall_score = round((total_score / max_score) * 100, 1) if max_score > 0 else 0

        return {
            "url": url,
            "audited_at": datetime.now().isoformat(),
            "audit_successful": True,
            "checks": checks,
            "scores": scores,
            "overall_score": overall_score,
        }