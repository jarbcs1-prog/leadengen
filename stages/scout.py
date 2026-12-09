"""
STAGE 1: SCOUT — Complaint & Friction Signal Hunter
Uses Brave/DuckDuckGo for search, Firecrawl for scraping then LLM for extraction.
"""
import json
import asyncio
import httpx
import re
import logging
import time
from datetime import date
from pathlib import Path
from typing import List, Dict, Any, Optional
from config_loader import load_config, get_model_name, get_ollama_config
from stages.search import SearchManager
from stages.address_resolver import AddressResolver, AddressResolverProtocol
from stages.http_client import HttpxClient

logger = logging.getLogger(__name__)


class Scout:
    def __init__(
        self,
        config: Dict[str, Any],
        address_resolver: Optional[AddressResolverProtocol] = None,
    ):
        self.config = config
        self.scout_config = config.get('scout', {})
        self.firecrawl_config = config.get('firecrawl', {})
        self.ollama_config = get_ollama_config(config)
        self.model = get_model_name(config, 'scout')
        self.output_dir = Path(self.scout_config.get('output_dir', 'outputs'))
        self.output_dir.mkdir(exist_ok=True)
        
        # Search manager (Brave → DuckDuckGo → SerpAPI fallback)
        self.search_manager = SearchManager(config)
        
        # Address resolver for company discovery from address (injected seam)
        self.address_resolver = address_resolver or AddressResolver(config)
        
        # HTTP client seam with 429 retry/backoff for Firecrawl calls
        self.http_client = HttpxClient(timeout=self.firecrawl_config.get('timeout_seconds', 30))
        
        # Rate limiting for Firecrawl API calls
        self._last_request_time = 0.0
        self._request_delay = self.firecrawl_config.get('request_delay_seconds', 1.0)
        
        # Load prompt
        with open('prompts/scout_prompt.txt', 'r') as f:
            self.prompt = f.read()
    
    async def _rate_limit(self) -> None:
        """Enforce minimum interval between Firecrawl API requests."""
        now = time.time()
        elapsed = now - self._last_request_time
        if elapsed < self._request_delay:
            await asyncio.sleep(self._request_delay - elapsed)
        self._last_request_time = time.time()
    
    def _log_failure(self, service: str, url: str, error: str) -> None:
        """Log operational failures for later analysis."""
        logger.warning(f"{service} API failure: {url} — {error}")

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
            self._log_failure("Jina", jina_url, f"HTTP {resp.status_code}")
            return {}
        except Exception as e:
            self._log_failure("Jina", jina_url, str(e))
            return {}

    async def scrape_firecrawl(self, url: str) -> Dict[str, Any]:
        """Scrape a single URL via Firecrawl (with retry/backoff via HttpClient seam)."""
        api_url = f"{self.firecrawl_config['base_url']}/scrape"
        headers = {
            "Authorization": f"Bearer {self.firecrawl_config['api_key']}",
            "Content-Type": "application/json"
        }
        payload = {
            "url": url,
            "formats": ["markdown"],
            "onlyMainContent": True
        }
        
        try:
            await self._rate_limit()
            resp = await self.http_client.post(api_url, headers=headers, json=payload)
            if resp.status_code == 429:
                # Try Jina fallback
                jina_result = await self._scrape_jina(url)
                if jina_result:
                    return jina_result
                self._log_failure("Firecrawl", url, "rate limited (429) after retries, Jina fallback failed")
                print(f"  [!] Scrape failed for {url}: rate limited (429) after retries, Jina fallback failed")
                return {}
            resp.raise_for_status()
            return resp.json().get('data', {})
        except Exception as e:
            self._log_failure("Firecrawl", url, str(e))
            print(f"  [!] Scrape failed for {url}: {e}")
            return {}
    
    def build_llm_input(self, search_results: List[Dict[str, Any]]) -> str:
        """Format search results for LLM processing (legacy method)."""
        content = "SEARCH RESULTS:\n\n"
        for i, result in enumerate(search_results):
            content += f"--- RESULT {i+1} ---\n"
            content += f"URL: {result.get('url', 'N/A')}\n"
            content += f"Title: {result.get('title', 'N/A')}\n"
            content += f"Content: {result.get('markdown', result.get('content', 'N/A'))[:3000]}\n\n"
        return content
    
    def format_search_results_for_llm(self, search_results: List[Dict[str, Any]]) -> str:
        """Format search results for the new prompt template."""
        content = ""
        for i, result in enumerate(search_results[:15]):  # Limit to 15 results
            url = result.get('url', 'N/A')
            title = result.get('title', 'N/A')
            content_text = result.get('markdown', result.get('content', 'N/A'))[:2000]
            content += f"--- RESULT {i+1} ---\n"
            content += f"URL: {url}\n"
            content += f"Title: {title}\n"
            content += f"Content: {content_text}\n\n"
        return content
    
    async def call_ollama(self, prompt: str) -> Dict[str, Any]:
        """Call Ollama with structured JSON output."""
        url = f"{self.ollama_config['base_url']}/api/generate"
        payload = {
            "model": self.model,
            "prompt": prompt,
            "format": "json",
            "options": {
                "temperature": self.ollama_config.get('temperature', 0.1),
                "num_ctx": 8192
            },
            "stream": False
        }
        
        async with httpx.AsyncClient(timeout=self.ollama_config['timeout_seconds']) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            result = resp.json()
            return json.loads(result['response'])
    
    async def run(self) -> Dict[str, Any]:
        """Run the Scout stage."""
        print(f"[*] Scout: Starting with model {self.model}")
        
        # Get search queries from config - new signal_categories structure
        signal_categories = self.config.get('search_queries', {}).get('signal_categories', {})
        verticals = self.config.get('search_queries', {}).get('verticals', [])
        cities = self.config.get('search_queries', {}).get('cities', [])
        
        all_results = []
        
        # Search for each query across all signal categories
        total_queries = 0
        for category_name, queries in signal_categories.items():
            print(f"  [CAT] {category_name}: {len(queries)} queries")
            for query in queries:
                total_queries += 1
                print(f"  Searching ({total_queries}): {query[:80]}...")
                try:
                    results = await self.search_manager.search(query, limit=10)
                    all_results.extend(results)
                except Exception as e:
                    print(f"  [!] Search failed: {e}")
        
        print(f"  Total queries executed: {total_queries}")
        print(f"  Found {len(all_results)} raw results")
        
        print(f"  Found {len(all_results)} raw results")
        
        if not all_results:
            return {"run_date": str(date.today()), "market": "United Kingdom", "signals": []}
        
        # Scrape top results for more content
        scraped_content = []
        for result in all_results[:8]:  # Limit to 8 URLs
            url = result.get('url')
            if url:
                try:
                    scraped = await self.scrape_firecrawl(url)
                    # Truncate markdown to 3000 chars per page
                    markdown = scraped.get('markdown', '')
                    if len(markdown) > 3000:
                        scraped['markdown'] = markdown[:3000] + "... [truncated]"
                    scraped_content.append(scraped)
                    print(f"    Scraped {url[:60]}... ({len(scraped.get('markdown', ''))} chars)")
                except Exception as e:
                    print(f"  [!] Scrape failed for {url}: {e}")
        
        # Combine for LLM - inject search results into prompt template
        search_results_text = self.format_search_results_for_llm(scraped_content if scraped_content else all_results)
        full_prompt = self.prompt.replace("{{SEARCH_RESULTS}}", search_results_text)
        print(f"  LLM input length: {len(full_prompt)} chars")
        
        # Call LLM
        print(f"  Calling {self.model} for signal extraction...")
        try:
            output = await self.call_ollama(full_prompt)
            print(f"  LLM raw response: {json.dumps(output, indent=2)[:500]}...")
            
            # Validate schema
            if 'signals' not in output:
                output = {"run_date": str(date.today()), "market": "United Kingdom", "signals": []}
            
            # Force correct run_date and market
            output['run_date'] = str(date.today())
            output['market'] = "United Kingdom"
            
            # Limit signals
            max_signals = self.scout_config.get('max_signals_per_query', 5)
            output['signals'] = output['signals'][:max_signals]
            
            print(f"  [OK] Extracted {len(output['signals'])} signals")
            
            # Enrich signals with address data using Address Resolver
            print(f"  [ADDR] Enriching signals with address data...")
            enriched_signals = await self._enrich_signals_with_addresses(output['signals'])
            output['signals'] = enriched_signals
            print(f"  [OK] Enriched {len(enriched_signals)} signals with address data")
            
        except Exception as e:
            print(f"  [X] LLM extraction failed: {e}")
            output = {"run_date": str(date.today()), "market": "United Kingdom", "signals": []}
        
        # Save output
        output_file = self.output_dir / f"{output['run_date']}_scout.json"
        with open(output_file, 'w') as f:
            json.dump(output, f, indent=2)
        print(f"  [>>] Saved to {output_file}")
        
        return output

    async def _enrich_signals_with_addresses(self, signals: List[Dict]) -> List[Dict]:
        """Enrich signals with address data using AddressResolver."""
        enriched = []
        
        for signal in signals:
            # Skip if no address mentioned
            address = signal.get('address_extracted')
            if not address:
                enriched.append(signal)
                continue
            
            print(f"  [ADDR] Resolving: {address[:80]}...")
            resolution = await self.address_resolver.resolve(address)
            
            if resolution and resolution.confidence >= 0.6:
                # Update signal with resolved data
                signal['address_resolved'] = resolution.formatted_address
                signal['city_resolved'] = resolution.city
                signal['postcode_resolved'] = resolution.postcode
                signal['company_number'] = resolution.company_number
                signal['website_resolved'] = resolution.website
                signal['phone_resolved'] = resolution.phone
                signal['address_confidence'] = resolution.confidence
                signal['address_sources'] = resolution.sources
                print(f"  [ADDR] Resolved: {resolution.company_name} ({resolution.confidence:.0%})")
            else:
                confidence = resolution.confidence if resolution else 0.0
                print(f"  [!] Could not resolve address (confidence: {confidence:.0%})")
            
            enriched.append(signal)
        
        return enriched


async def main():
    config = load_config()
    scout = Scout(config)
    result = await scout.run()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())