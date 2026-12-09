"""
Competitor Analysis - Find direct competitors for businesses converted to leads.
For each lead, finds direct competitors in the same city/vertical within a
configurable radius, audits their websites for SEO/GEO readiness and saves
competitor data + 1-3 competitive improvements as part of the lead record.
"""
import json
import math
import asyncio
from typing import Dict, List, Any, Optional
from pathlib import Path
from config_loader import load_config

from stages.address_resolver import AddressResolver, AddressResolverProtocol
from stages.seo_audit import SEOAuditor
from stages.search import SearchProvider

EARTH_RADIUS_MILES = 3958.8


def _haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate the great-circle distance between two points in miles."""
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))
    return EARTH_RADIUS_MILES * c


class CompetitorAnalysis:
    """
    Identifies direct competitors for businesses within a geographic radius,
    audits their websites for SEO/GEO readiness and saves competitor data
    + 1-3 competitive improvements as part of the lead record.
    """

    def __init__(
        self,
        config: Dict[str, Any] = None,
        address_resolver: Optional[AddressResolverProtocol] = None,
    ):
        self.config = config or load_config()
        self.output_dir = Path("outputs")
        self.output_dir.mkdir(exist_ok=True)
        self.firecrawl_api_key = self.config.get('firecrawl', {}).get('api_key', '')
        self.search_radius_miles = self.config.get('competitor_analysis', {}).get('search_radius_miles', 10)
        # Address resolver (injected seam)
        self.address_resolver = address_resolver or AddressResolver(self.config)
        self.seo_auditor = SEOAuditor(config)

    async def find_competitors_for_lead(
        self,
        lead: Dict[str, Any],
        search_provider: Optional[SearchProvider] = None,
        max_competitors: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Find direct competitors for a lead business within search_radius_miles.

        Args:
            lead: Lead data dictionary with company_name, city, vertical, address
            search_provider: SearchProvider instance for web search
            max_competitors: Maximum number of competitors to return

        Returns:
            List of competitor dicts sorted by distance (closest first), each with
            name, website, rating, review_count, address, distance_miles,
            competitive_advantages (1-3 improvements over the lead) and seo_audit.
        """
        company_name = lead.get('company_name', '')
        city = lead.get('city', '')
        vertical = lead.get('vertical', '')
        lead_address = lead.get('address', '')

        if not company_name or not city:
            return []

        # Geocode lead's address for proximity filtering
        lead_lat, lead_lon = None, None
        if lead_address:
            resolution = await self.address_resolver.resolve(lead_address)
            if resolution and resolution.latitude is not None:
                lead_lat, lead_lon = resolution.latitude, resolution.longitude

        # Build search queries to find competitors
        vertical_display = vertical.replace('_', ' ')
        search_queries = [
            f"{vertical_display} {city} best rated",
            f"{vertical_display} near {city}",
            f"{company_name} competitors {city}",
            f"{vertical_display} {city} Google Business Profile",
        ]

        all_results = []
        if search_provider:
            for query in search_queries:
                try:
                    results = await search_provider.search(query, limit=10)
                    all_results.extend(results)
                except Exception as e:
                    print(f"  [!] Competitor search failed for '{query}': {e}")

        # Deduplicate and filter competitors by distance
        competitors = []
        seen_urls = set()
        seen_names = set()

        for result in all_results:
            name = result.get('title', '') or result.get('name', '')
            url = result.get('url', '') or result.get('website', '')

            if not name or not url:
                continue

            # Skip the lead's own website
            lead_website = lead.get('website', '')
            if url == lead_website or url in seen_urls:
                continue

            # Skip if name too similar to lead (likely the same business)
            if name.lower() == company_name.lower() or name in seen_names:
                continue

            # Geocode competitor address for distance filtering
            comp_lat, comp_lon = None, None
            comp_address = result.get('address', '')
            if comp_address:
                comp_resolution = await self.address_resolver.resolve(comp_address)
                if comp_resolution and comp_resolution.latitude is not None:
                    comp_lat, comp_lon = comp_resolution.latitude, comp_resolution.longitude

            # Filter by distance if we have both coordinates
            if lead_lat is not None and lead_lon is not None and comp_lat is not None and comp_lon is not None:
                distance = _haversine_miles(lead_lat, lead_lon, comp_lat, comp_lon)
                if distance > self.search_radius_miles:
                    continue

            seen_urls.add(url)
            seen_names.add(name)

            competitor = {
                'name': name,
                'website': url,
                'city': city,
                'vertical': vertical,
                'address': result.get('address', ''),
                'rating': result.get('rating', 0),
                'review_count': result.get('review_count', 0),
                'source_url': url,
                'snippet': result.get('snippet', ''),
                'distance_miles': round(distance, 1) if (lead_lat is not None and comp_lat is not None) else None,
            }

            # SEO audit the competitor's website
            if url:
                try:
                    audit = await self.seo_auditor.audit_website(url)
                    competitor['seo_audit'] = audit
                except Exception as e:
                    print(f"  [!] SEO audit failed for {url}: {e}")
                    competitor['seo_audit'] = {"error": str(e)}

            # Generate 1-3 competitive improvements over the lead
            competitor['competitive_advantages'] = self._generate_competitive_advantages(
                lead, competitor
            )

            competitors.append(competitor)

            if len(competitors) >= max_competitors:
                break

        # Sort by distance (closest first), then by rating (highest first)
        competitors.sort(key=lambda c: (c.get('distance_miles') or 999, -(c.get('rating') or 0)))

        return competitors

    def _generate_competitive_advantages(
        self,
        lead: Dict[str, Any],
        competitor: Dict[str, Any]
    ) -> List[str]:
        """
        Generate 1-3 competitive improvements that the competitor has over the lead.
        Based on comparing lead data with competitor search result data and SEO audit.
        """
        advantages = []

        lead_rating = lead.get('gbp_rating', 0) or 0
        comp_rating = competitor.get('rating', 0) or 0

        lead_reviews = lead.get('review_count', 0) or 0
        comp_reviews = competitor.get('review_count', 0) or 0

        lead_has_website = bool(lead.get('website') and lead.get('website') != 'UNVERIFIED')
        comp_has_website = bool(competitor.get('website'))

        lead_has_booking = lead.get('has_booking', False)
        comp_has_booking = competitor.get('has_booking', False)

        lead_has_photos = lead.get('has_photos', False)
        comp_has_photos = competitor.get('has_photos', False)

        lead_has_posts = lead.get('has_posts', False)
        comp_has_posts = competitor.get('has_posts', False)

        # Rating advantage
        if comp_rating > lead_rating and comp_rating > 0:
            advantages.append(f"Higher Google rating ({comp_rating} vs {lead_rating or 'unlisted'})")

        # Review count advantage
        if comp_reviews > lead_reviews and comp_reviews > 0:
            advantages.append(f"More customer reviews ({comp_reviews} vs {lead_reviews or 'none'})")

        # Website advantage
        if comp_has_website and not lead_has_website:
            advantages.append("Professional website presence")

        # Booking advantage
        if comp_has_booking and not lead_has_booking:
            advantages.append("Online booking system available")

        # Photos advantage
        if comp_has_photos and not lead_has_photos:
            advantages.append("Photo gallery on business profile")

        # Posts advantage
        if comp_has_posts and not lead_has_posts:
            advantages.append("Regular posts/updates on business profile")

        # SEO audit advantages
        seo_audit = competitor.get('seo_audit', {})
        if seo_audit and seo_audit.get('audit_successful'):
            checks = seo_audit.get('checks', {})
            # Competitor has schema markup but lead doesn't
            if checks.get('schema_org_present') and not lead.get('has_schema'):
                advantages.append("Schema.org structured data for better AI/GEO visibility")
            # Competitor has GA4/GTM but lead doesn't
            if checks.get('ga4_gtm_present') and not lead.get('has_gtm'):
                advantages.append("GA4/GTM server-side tracking for measurable ad spend")
            # Competitor has Google Maps embed but lead doesn't
            if checks.get('google_maps_embed') and not lead.get('has_maps_embed'):
                advantages.append("Google Maps embed for local visibility")
            # Competitor has mobile viewport but lead doesn't
            if checks.get('mobile_viewport') and not lead.get('has_mobile_viewport'):
                advantages.append("Mobile-responsive website design")

        # Fallback: generic advantages if no specific ones found
        if not advantages:
            advantages = [
                "Established local presence in the area",
                "Strong customer review profile",
                "Complete business listing with photos and details"
            ]

        # Return top 3
        return advantages[:3]

    def attach_competitors_to_leads(
        self,
        leads: List[Dict[str, Any]],
        search_provider=None
    ) -> List[Dict[str, Any]]:
        """
        Attach competitor data to each lead in the list.

        Args:
            leads: List of lead dictionaries
            search_provider: SearchProvider instance for web search

        Returns:
            List of leads with 'competitors' field attached
        """
        for lead in leads:
            company = lead.get('company_name', 'Unknown')
            city = lead.get('city', 'Unknown')

            print(f"  [COMPETITOR] Finding competitors for {company} ({city})...")

            try:
                competitors = self.find_competitors_for_lead(
                    lead,
                    search_provider=search_provider,
                    max_competitors=5
                )
                lead['competitors'] = competitors
                lead['competitor_count'] = len(competitors)

                if competitors:
                    comp_names = ', '.join(c['name'] for c in competitors[:3])
                    print(f"    Found {len(competitors)} competitors: {comp_names}")
                else:
                    print(f"    No competitors found")

            except Exception as e:
                print(f"  [!] Competitor analysis failed for {company}: {e}")
                lead['competitors'] = []
                lead['competitor_count'] = 0

        return leads

    def generate_competitor_summary_for_outreach(self, lead: Dict[str, Any]) -> str:
        """
        Generate a brief text summary of competitors for use in sales conversations.

        Returns:
            Formatted string suitable for including in call scripts/emails
        """
        competitors = lead.get('competitors', [])
        if not competitors:
            return "No direct competitors identified in the area."

        lines = [f"Direct competitors for {lead.get('company_name', 'this business')}:"]
        for comp in competitors[:3]:
            name = comp.get('name', 'Unknown')
            rating = comp.get('rating', 0)
            reviews = comp.get('review_count', 0)
            distance = comp.get('distance_miles')
            distance_text = f", {distance} mi away" if distance is not None else ""
            advantages = comp.get('competitive_advantages', [])
            adv_text = '; '.join(advantages) if advantages else 'Strong local presence'
            seo_audit = comp.get('seo_audit', {})
            seo_score = seo_audit.get('overall_score', 0) if seo_audit.get('audit_successful') else None
            seo_text = f", SEO score: {seo_score}/100" if seo_score else ""
            lines.append(
                f"  • {name} ({rating}/5.0, {reviews} reviews{distance_text}{seo_text}) — Advantages: {adv_text}"
            )

        return '\n'.join(lines)


# Global instance
_competitor_analyzer = None


def get_competitor_analyzer(config: Dict[str, Any] = None) -> CompetitorAnalysis:
    global _competitor_analyzer
    if _competitor_analyzer is None:
        _competitor_analyzer = CompetitorAnalysis(config)
    return _competitor_analyzer
