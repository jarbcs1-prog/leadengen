"""
Search providers: Brave Search API (primary) + DuckDuckGo HTML scraping (fallback)
"""
import asyncio
import httpx
import re
import time
import json
import logging
import os
from typing import List, Dict, Any, Optional
from config_loader import load_config

logger = logging.getLogger(__name__)


class SearchProvider:
    """Base search provider."""
    async def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        raise NotImplementedError


class BraveSearch(SearchProvider):
    """Brave Search API - free tier 2000 queries/month with rate-limit resilience and disk-persistent cache."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config.get('brave', {})
        self.api_key = self.config.get('api_key')
        self.base_url = self.config.get('base_url', 'https://api.search.brave.com/res/v1/web/search')
        self.timeout = self.config.get('timeout_seconds', 30)
        
        # Rate-limit resilience settings
        self.request_delay = self.config.get('request_delay_seconds', 1.5)  # delay between requests
        self.max_retries = self.config.get('max_retries', 3)
        self.backoff_base = self.config.get('backoff_base_seconds', 2.0)
        
        # Cache settings
        self._cache_ttl = self.config.get('cache_ttl_seconds', 86400)  # 24h
        self._cache_file = self.config.get('cache_file', 'search_cache.json')
        self._max_cache_entries = self.config.get('max_cache_entries', 1000)
        
        # Load persistent cache
        self._cache: Dict[str, tuple] = self._load_cache()  # query -> (timestamp, results)
        
        # Semaphore for concurrent request limiting
        self._semaphore = asyncio.Semaphore(self.config.get('max_concurrent', 1))
        self._last_request_time = 0.0
        self.request_delay = self.config.get('request_delay_seconds', 1.5)
        self.max_retries = self.config.get('max_retries', 3)
        self.backoff_base = self.config.get('backoff_base_seconds', 2.0)
    
    def _log_failure(self, url: str, error: str) -> None:
        """Log operational failures for later analysis."""
        logger.warning(f"Brave Search API failure: {url} — {error}")

    def _load_cache(self) -> Dict[str, tuple]:
        """Load cache from disk."""
        try:
            if os.path.exists(self._cache_file):
                with open(self._cache_file, 'r') as f:
                    data = json.load(f)
                    # Convert lists back to tuples
                    cache = {}
                    for k, v in data.items():
                        if isinstance(v, list) and len(v) == 2:
                            cache[k] = (v[0], v[1])
                    # Filter expired entries
                    now = time.time()
                    cache = {k: v for k, v in cache.items() if now - v[0] < 86400}
                    print(f"  [OK] Loaded search cache: {len(cache)} entries from {self._cache_file}")
                    return cache
        except Exception as e:
            print(f"  [!] Failed to load search cache: {e}")
        return {}
    
    def _save_cache(self) -> None:
        """Save cache to disk."""
        try:
            # Prune expired and limit size
            now = time.time()
            cache = {k: v for k, v in self._cache.items() if now - v[0] < 86400}
            if len(cache) > self._max_cache_entries:
                # Keep most recent entries
                sorted_items = sorted(cache.items(), key=lambda x: x[1][0], reverse=True)
                cache = dict(sorted_items[:self._max_cache_entries])
            
            # Convert tuples to lists for JSON serialization
            data = {k: list(v) for k, v in cache.items()}
            with open(self._cache_file, 'w') as f:
                json.dump(data, f)
            self._cache = cache
        except Exception as e:
            print(f"  [!] Failed to save search cache: {e}")

    def cleanup_expired_cache(self) -> int:
        """Remove expired entries from the in-memory cache and persist to disk.

        Returns:
            Number of entries removed.
        """
        now = time.time()
        expired_keys = [
            k for k, v in self._cache.items()
            if now - v[0] >= self._cache_ttl
        ]
        for k in expired_keys:
            del self._cache[k]
        removed_count = len(expired_keys)
        if removed_count > 0:
            try:
                data = {k: list(v) for k, v in self._cache.items()}
                with open(self._cache_file, 'w') as f:
                    json.dump(data, f)
                print(f"  [OK] Search cache cleanup: removed {removed_count} expired entries, {len(self._cache)} remaining")
            except Exception as e:
                print(f"  [!] Failed to save search cache after cleanup: {e}")
        return removed_count
    
    def _get_cache_key(self, query: str, limit: int) -> str:
        """Generate cache key for query."""
        return f"{query}:{limit}"
    
    def _get_cached(self, query: str, limit: int) -> Optional[List[Dict[str, Any]]]:
        """Get cached results if not expired."""
        key = self._get_cache_key(query, limit)
        if key in self._cache:
            timestamp, results = self._cache[key]
            if time.time() - timestamp < self._cache_ttl:
                print(f"  [OK] Brave Search cache hit for: {query[:50]}...")
                return results
            else:
                del self._cache[key]
        return None
    
    def _set_cache(self, query: str, limit: int, results: List[Dict[str, Any]]) -> None:
        """Cache results with timestamp and persist to disk."""
        key = self._get_cache_key(query, limit)
        self._cache[key] = (time.time(), results)
        self._save_cache()
    
    async def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        if not self.api_key or self.api_key == 'your_brave_key_here':
            return []
        
        # Check cache first
        cached = self._get_cached(query, limit)
        if cached is not None:
            return cached
        
        headers = {
            "Accept": "application/json",
            "X-Subscription-Token": self.api_key
        }
        params = {
            "q": query,
            "count": min(limit, 20),
            "country": "gb",
            "search_lang": "en",
            "ui_lang": "en-GB",
            "safesearch": "moderate"
        }
        
        async with self._semaphore:
            # Request spacing: ensure minimum delay since last request
            elapsed = time.time() - self._last_request_time
            if elapsed < self.request_delay:
                await asyncio.sleep(self.request_delay - elapsed)
            
            for attempt in range(self.max_retries):
                try:
                    self._last_request_time = time.time()
                    async with httpx.AsyncClient(timeout=self.timeout) as client:
                        resp = await client.get(self.base_url, headers=headers, params=params)
                        
                        if resp.status_code == 429:
                            if attempt < self.max_retries - 1:
                                backoff = self.backoff_base * (2 ** attempt)
                                logger.warning(f"Brave Search rate limited: {self.base_url} — retrying in {backoff:.1f}s (attempt {attempt + 1}/{self.max_retries})")
                                print(f"  [!] Brave Search rate limited, retrying in {backoff:.1f}s (attempt {attempt + 1}/{self.max_retries})")
                                await asyncio.sleep(backoff)
                                continue
                            else:
                                logger.warning(f"Brave Search rate limited after {self.max_retries} retries: {self.base_url}")
                                print(f"  [!] Brave Search rate limited after {self.max_retries} retries")
                                return []
                        
                        resp.raise_for_status()
                        data = resp.json()
                        
                        results = []
                        for item in data.get('web', {}).get('results', [])[:limit]:
                            results.append({
                                "url": item.get('url'),
                                "title": item.get('title'),
                                "content": item.get('description'),
                                "source": "brave"
                            })
                        
                        # Cache successful results
                        self._set_cache(query, limit, results)
                        return results
                        
                except httpx.TimeoutException:
                    self._log_failure("Brave Search", self.base_url, "timeout")
                    if attempt < self.max_retries - 1:
                        print(f"  [!] Brave Search timeout, retrying (attempt {attempt + 1}/{self.max_retries})")
                        await asyncio.sleep(self.backoff_base)
                        continue
                    else:
                        print(f"  [!] Brave Search timeout after {self.max_retries} retries")
                        return []
                except Exception as e:
                    self._log_failure("Brave Search", self.base_url, str(e))
                    print(f"  [!] Brave Search error: {e}")
                    return []
        
        return []


class DuckDuckGoSearch(SearchProvider):
    """DuckDuckGo HTML scraping - no API key, but less reliable."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config.get('duckduckgo', {})
        self.base_url = self.config.get('base_url', 'https://html.duckduckgo.com/html/')
        self.timeout = self.config.get('timeout_seconds', 30)
    
    def _log_failure(self, url: str, error: str) -> None:
        """Log operational failures for later analysis."""
        logger.warning(f"DuckDuckGo API failure: {url} — {error}")

    async def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        params = {"q": query, "kl": "uk-en"}
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(self.base_url, headers=headers, data=params)
                resp.raise_for_status()
                
                # Parse HTML results
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(resp.text, 'html.parser')
                
                results = []
                for result in soup.select('.result__body')[:limit]:
                    title_elem = result.select_one('.result__title a')
                    snippet_elem = result.select_one('.result__snippet')
                    url_elem = result.select_one('.result__url')
                    
                    if title_elem:
                        title = title_elem.get_text(strip=True)
                        url = title_elem.get('href', '')
                        snippet = snippet_elem.get_text(strip=True) if snippet_elem else ''
                        
                        # Clean DuckDuckGo redirect URLs
                        if url.startswith('/'):
                            url = 'https://duckduckgo.com' + url
                        elif 'uddg=' in url:
                            # Extract actual URL from redirect
                            match = re.search(r'uddg=([^&]+)', url)
                            if match:
                                import urllib.parse
                                url = urllib.parse.unquote(match.group(1))
                        
                        results.append({
                            "url": url,
                            "title": title,
                            "content": snippet,
                            "source": "duckduckgo"
                        })
                return results
        except Exception as e:
            self._log_failure("DuckDuckGo", self.base_url, str(e))
            print(f"  [!] DuckDuckGo search error: {e}")
            return []


class SearchManager:
    """Manages multiple search providers with fallback."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.providers = []
        
        # Primary: Brave Search
        brave = BraveSearch(config)
        if brave.api_key and brave.api_key != 'your_brave_key_here':
            self.providers.append(('brave', brave))
        
        # Fallback: DuckDuckGo
        self.providers.append(('duckduckgo', DuckDuckGoSearch(config)))
        
        # SerpAPI if available
        serpapi_key = config.get('serpapi', {}).get('api_key')
        if serpapi_key and serpapi_key != 'your_serpapi_key_here':
            self.providers.append(('serpapi', SerpAPISearch(config)))
    
    async def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Try providers in order until we get results."""
        for name, provider in self.providers:
            print(f"  [*] Searching via {name}...")
            results = await provider.search(query, limit)
            if results:
                print(f"    [OK] {name}: {len(results)} results")
                return results
            else:
                print(f"    [!] {name}: no results")
        
        print(f"  [X] All search providers failed")
        return []


class SerpAPISearch(SearchProvider):
    """SerpAPI - paid but reliable."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config.get('serpapi', {})
        self.api_key = self.config.get('api_key')
        self.base_url = self.config.get('base_url', 'https://serpapi.com/search')
        self.timeout = self.config.get('timeout_seconds', 30)
    
    async def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        if not self.api_key or self.api_key == 'your_serpapi_key_here':
            return []
        
        params = {
            "q": query,
            "api_key": self.api_key,
            "num": limit,
            "gl": "uk",
            "hl": "en"
        }
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(self.base_url, params=params)
                resp.raise_for_status()
                data = resp.json()
                
                results = []
                for item in data.get('organic_results', [])[:limit]:
                    results.append({
                        "url": item.get('link'),
                        "title": item.get('title'),
                        "content": item.get('snippet'),
                        "source": "serpapi"
                    })
                return results
        except Exception as e:
            print(f"  [!] SerpAPI error: {e}")
            return []


async def test_search():
    """Test search providers."""
    config = load_config()
    manager = SearchManager(config)
    
    query = "site:trustpilot.com UK dentist complaints never replied"
    results = await manager.search(query, limit=5)
    
    for r in results:
        print(f"  - {r['title'][:60]}... ({r['source']})")
        print(f"    {r['url']}")


if __name__ == "__main__":
    asyncio.run(test_search())