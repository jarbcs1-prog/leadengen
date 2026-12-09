"""
Address Resolver - Resolves company info from physical address using Google APIs.
Uses Google Maps Places API (Text Search, Place Details) and Geocoding API.
"""
import asyncio
import httpx
import json
import logging
import re
import time
import urllib.parse
from typing import Dict, List, Optional, Any, Tuple, Protocol, runtime_checkable
from dataclasses import dataclass, field
from pathlib import Path
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


@dataclass
class CompanyResolution:
    """Resolved company information from address."""
    company_name: str
    company_number: Optional[str] = None
    address: str = ""
    formatted_address: str = ""
    city: str = ""
    postcode: str = ""
    country: str = "United Kingdom"
    phone: Optional[str] = None
    website: Optional[str] = None
    website_domain: Optional[str] = None
    place_id: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    place_types: List[str] = field(default_factory=list)
    business_status: Optional[str] = None
    confidence: float = 0.0  # 0-1
    sources: List[str] = field(default_factory=list)
    raw_place_data: Dict = field(default_factory=dict)


@runtime_checkable
class AddressResolverProtocol(Protocol):
    """Seam for resolving company info from a physical address.

    Stages depend on this protocol, not on the Google Maps implementation,
    so address enrichment can be tested with a fake resolver.
    """

    async def resolve(self, address: str) -> Optional[CompanyResolution]:
        """Resolve company information from a physical address."""
        ...


class AddressResolver:
    """Resolves company information from physical address using Google APIs."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config.get('address_resolver', {})
        self.google_config = config.get('google_maps', {})
        self.api_key = self.google_config.get('api_key', '')
        self.enabled = self.config.get('enabled', True) and bool(self.api_key)
        
        # API endpoints
        self.places_text_search_url = "https://maps.googleapis.com/maps/api/place/textsearch/json"
        self.place_details_url = "https://maps.googleapis.com/maps/api/place/details/json"
        self.geocode_url = "https://maps.googleapis.com/maps/api/geocode/json"
        self.timeout = self.config.get('timeout_seconds', 30)
        
        # Cache
        self._cache: Dict[str, Tuple[datetime, CompanyResolution]] = {}
        self._cache_ttl = timedelta(hours=self.config.get('cache_ttl_hours', 24))
        self._cache_file = Path("address_resolver_cache.json")
        self._load_cache()
        
        # Rate limiting
        self._semaphore = asyncio.Semaphore(self.config.get('max_concurrent', 1))
        self._last_request_time = 0.0
        self.min_request_interval = self.config.get('min_request_interval', 0.5)  # 500ms
    
    def _load_cache(self) -> None:
        """Load cached resolutions from disk."""
        try:
            if self._cache_file.exists():
                with open(self._cache_file, 'r') as f:
                    data = json.load(f)
                    for addr, entry in data.items():
                        checked_at = datetime.fromisoformat(entry['checked_at'])
                        if datetime.now() - checked_at < self._cache_ttl:
                            result = CompanyResolution(**entry['result'])
                            self._cache[addr] = (datetime.fromisoformat(entry['checked_at']), result)
        except Exception as e:
            print(f"  [!] Failed to load address cache: {e}")
    
    def _save_cache(self) -> None:
        """Save cache to disk."""
        try:
            data = {}
            for addr, (timestamp, result) in self._cache.items():
                data[addr] = {
                    'checked_at': timestamp.isoformat(),
                    'result': {
                        'company_name': result.company_name,
                        'company_number': result.company_number,
                        'address': result.address,
                        'formatted_address': result.formatted_address,
                        'city': result.city,
                        'postcode': result.postcode,
                        'country': result.country,
                        'phone': result.phone,
                        'website': result.website,
                        'website_domain': result.website_domain,
                        'place_id': result.place_id,
                        'latitude': result.latitude,
                        'longitude': result.longitude,
                        'place_types': result.place_types,
                        'business_status': result.business_status,
                        'confidence': result.confidence,
                        'sources': result.sources,
                        'raw_place_data': result.raw_place_data,
                    }
                }
            with open(self._cache_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"  [!] Failed to save address cache: {e}")
    
    def _normalize_address(self, address: str) -> str:
        """Normalize address for cache key."""
        # Remove extra whitespace, normalize case
        normalized = re.sub(r'\s+', ' ', address.strip()).lower()
        return normalized
    
    def _extract_postcode(self, address: str) -> Optional[str]:
        """Extract UK postcode from address."""
        # UK postcode regex
        postcode_pattern = r'\b([A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2})\b'
        match = re.search(postcode_pattern, address.upper())
        return match.group(1).replace(' ', '') if match else None
    
    def _extract_city_from_address(self, address: str, components: List[Dict]) -> str:
        """Extract city from address components."""
        # Try to find locality/postal_town in address components
        for component in components:
            types = component.get('types', [])
            if 'locality' in types or 'postal_town' in types:
                return component.get('long_name', '')
            if 'administrative_area_level_2' in types:
                return component.get('long_name', '')
        return ""
    
    async def _rate_limit(self) -> None:
        """Enforce minimum interval between requests."""
        async with self._semaphore:
            now = time.time()
            elapsed = time.time() - self._last_request_time
            if elapsed < self.min_request_interval:
                await asyncio.sleep(self.min_request_interval - elapsed)
            self._last_request_time = time.time()
    
    async def _make_request(self, url: str, params: Dict) -> Optional[Dict]:
        """Make HTTP request with rate limiting and error handling."""
        await self._rate_limit()
        
        params['key'] = self.api_key
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(url, params=params)
                if resp.status_code == 429:
                    # Rate limited
                    logger.warning(f"Google Maps API rate limited: {url}")
                    print(f"  [!] Google Maps API rate limited")
                    return None
                resp.raise_for_status()
                return resp.json()
        except httpx.TimeoutException:
            logger.warning(f"Google Maps API timeout: {url}")
            print(f"  [!] Google Maps API timeout")
            return None
        except httpx.HTTPStatusError as e:
            logger.warning(f"Google Maps API HTTP error {e.response.status_code}: {url}")
            print(f"  [!] Google Maps API error: {e.response.status_code}")
            return None
        except Exception as e:
            logger.warning(f"Google Maps API request failed: {url} — {e}")
            print(f"  [!] Request failed: {e}")
            return None
    
    async def search_by_address(self, address: str) -> List[Dict]:
        """Search for places by address text."""
        params = {
            'query': address,
            'language': 'en',
            'region': 'uk',
        }
        data = await self._make_request(self.places_text_search_url, params)
        if not data:
            return []
        return data.get('results', [])
    
    async def get_place_details(self, place_id: str) -> Optional[Dict]:
        """Get detailed place information."""
        params = {
            'place_id': place_id,
            'fields': 'place_id,name,formatted_address,formatted_phone_number,website,url,types,geometry,address_components,business_status,rating,user_ratings_total,opening_hours,photos,reviews,address_component,place_id,plus_code',
            'language': 'en',
            'region': 'uk',
        }
        return await self._make_request(self.place_details_url, params)
    
    async def geocode_address(self, address: str) -> List[Dict]:
        """Geocode address to get coordinates and address components."""
        params = {
            'address': address,
            'region': 'uk',
            'language': 'en',
        }
        data = await self._make_request(self.geocode_url, params)
        if not data:
            return []
        return data.get('results', [])
    
    async def resolve(self, address: str) -> Optional[CompanyResolution]:
        """Main entry point: resolve company info from address."""
        normalized = self._normalize_address(address)
        
        # Check cache
        if normalized in self._cache:
            cached_time, cached_result = self._cache[normalized]
            if datetime.now() - cached_time < self._cache_ttl:
                print(f"  [CACHE] Address resolved from cache")
                return cached_result
        
        if not self.enabled:
            print(f"  [!] Address resolver disabled (no API key)")
            return None
        
        print(f"  [SEARCH] Resolving address: {address[:80]}...")
        
        try:
            places = []
            
            # Strategy 1: Try Geocoding API first (may work without Places API)
            print(f"  [GEOCODE] Trying Geocoding API...")
            geocode_results = await self.geocode_address(address)
            
            if geocode_results:
                # Use first result's place_id to get details
                place_id = geocode_results[0].get('place_id')
                if place_id:
                    place_details = await self.get_place_details(place_id)
                    if place_details and 'result' in place_details:
                        places = [geocode_results[0]]
                        places[0]['place_id'] = place_id
                        places[0].update(place_details['result'])
                        print(f"  [OK] Found place via Geocoding API")
            
            # Strategy 2: Try Places Text Search (may not work without Places API enabled)
            if not places:
                print(f"  [FALLBACK] Trying Places Text Search...")
                places = await self.search_by_address(address)
            
            if not places:
                return None
            
            # Get detailed info for top candidates
            best_result = None
            best_confidence = 0.0
            
            for place in places[:3]:  # Check top 3
                place_id = place.get('place_id')
                if not place_id:
                    continue
                
                details = await self.get_place_details(place_id)
                if not details or 'result' not in details:
                    continue
                
                result = details['result']
                resolution = self._build_resolution(result, address)
                
                # Score confidence
                confidence = self._calculate_confidence(result, address)
                resolution.confidence = confidence
                
                if confidence > best_confidence:
                    best_confidence = confidence
                    best_result = resolution
        
            if best_result:
                # Cache result
                self._cache[normalized] = (datetime.now(), best_result)
                self._save_cache()
                print(f"  [OK] Resolved: {best_result.company_name} ({best_result.confidence:.0%})")
                return best_result
            
            return None
            
        except Exception as e:
            print(f"  [X] Address resolution failed: {e}")
            return None
    
    def _build_resolution(self, place: Dict, original_address: str) -> CompanyResolution:
        """Build CompanyResolution from Google Places result."""
        # Extract address components
        components = place.get('address_components', [])
        formatted = place.get('formatted_address', '')
        
        # Extract components
        postcode = ""
        city = ""
        street = ""
        for comp in components:
            types = comp.get('types', [])
            if 'postal_code' in types:
                postcode = comp['long_name']
            elif 'locality' in types or 'postal_town' in types:
                city = comp['long_name']
            elif 'route' in types:
                street = comp['long_name']
        
        # Extract website domain
        website = place.get('website')
        website_domain = None
        if website:
            try:
                parsed = urllib.parse.urlparse(website)
                website_domain = parsed.netloc.replace('www.', '')
            except Exception:
                pass
        
        # Build formatted address
        formatted = place.get('formatted_address', '')
        
        return CompanyResolution(
            company_name=place.get('name', ''),
            company_number=None,  # Will be filled by Companies House later
            address=street,
            formatted_address=formatted,
            city=city,
            postcode=postcode,
            country="United Kingdom",
            phone=place.get('formatted_phone_number'),
            website=place.get('website'),
            website_domain=website_domain,
            place_id=place.get('place_id'),
            latitude=place.get('geometry', {}).get('location', {}).get('lat'),
            longitude=place.get('geometry', {}).get('location', {}).get('lng'),
            place_types=place.get('types', []),
            business_status=place.get('business_status'),
            confidence=0.0,  # Will be set by caller
            sources=['google_places'],
            raw_place_data=place,
        )
    
    def _calculate_confidence(self, place: Dict, original_address: str) -> float:
        """Calculate confidence score for the match."""
        confidence = 0.0
        
        # Name match with original address
        place_name = place.get('name', '').lower()
        orig_lower = original_address.lower()
        
        # Check if business name appears in address
        name_words = set(re.findall(r'\b\w+\b', place.get('name', '').lower()))
        addr_words = set(re.findall(r'\b\w+\b', original_address.lower()))
        name_overlap = len(name_words & addr_words) / max(len(name_words), 1)
        confidence += name_overlap * 0.3
        
        # Address component match
        formatted = place.get('formatted_address', '').lower()
        if any(word in formatted for word in original_address.lower().split() if len(word) > 3):
            confidence += 0.2
        
        # Place type relevance
        types = place.get('types', [])
        business_types = ['establishment', 'point_of_interest', 'health', 'dentist', 'doctor', 'lawyer', 'accountant', 'real_estate_agency', 'plumber', 'electrician', 'roofing_contractor', 'hvac_contractor']
        if any(t in types for t in business_types):
            confidence += 0.2
        
        # Business status
        if place.get('business_status') == 'OPERATIONAL':
            confidence += 0.1
        
        # Has website/phone
        if place.get('website') or place.get('formatted_phone_number'):
            confidence += 0.1
        
        # Has reviews
        if place.get('user_ratings_total', 0) > 0:
            confidence += 0.1
        
        return min(confidence, 1.0)
    
    async def resolve_batch(self, addresses: List[str]) -> Dict[str, Optional[CompanyResolution]]:
        """Resolve multiple addresses concurrently."""
        tasks = [self.resolve(addr) for addr in addresses]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        return {addr: (res if not isinstance(res, Exception) else None) 
                for addr, res in zip(addresses, results)}
    
    def get_cached(self, address: str) -> Optional[CompanyResolution]:
        """Get cached result without API call."""
        normalized = self._normalize_address(address)
        if normalized in self._cache:
            cached_time, cached_result = self._cache[normalized]
            if datetime.now() - cached_time < self._cache_ttl:
                return cached_result
        return None


# Convenience function for pipeline integration
async def resolve_addresses(addresses: List[str], config: Dict) -> Dict[str, Optional[CompanyResolution]]:
    """Resolve multiple addresses concurrently."""
    resolver = AddressResolver(config)
    return await resolver.resolve_batch(addresses)