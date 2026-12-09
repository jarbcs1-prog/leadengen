"""
STAGE 2: RESEARCHER — Entity Resolution, Contact Enrichment & Initial Audit
Takes Scout signals, verifies businesses via Companies House, audits web presence.
"""
import json
import asyncio
import re
import logging
import time
from datetime import date, datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from urllib.parse import urlparse
from config_loader import load_config, get_model_name, get_ollama_config
from stages.search import SearchManager
from stages.address_resolver import AddressResolver, AddressResolverProtocol
from stages.company_house import CompanyHouseClient
from stages.contact_extractor import ContactExtractor
from stages.http_client import HttpxClient
from stages.lead_registry import LeadRegistry
from stages.tps_ctps import TPSCTPSService, ExclusionList

logger = logging.getLogger(__name__)


class Researcher:
    def __init__(
        self,
        config: Dict[str, Any],
        address_resolver: Optional[AddressResolverProtocol] = None,
    ):
        self.config = config
        self.researcher_config = config.get('researcher', {})
        self.ollama_config = get_ollama_config(config)
        self.model = get_model_name(config, 'researcher')
        self.output_dir = Path(self.researcher_config.get('output_dir', 'outputs'))
        self.output_dir.mkdir(exist_ok=True)
        
        # Search manager for website discovery (Brave → DuckDuckGo → SerpAPI)
        self.search_manager = SearchManager(config)
        
        # HTTP client seam (shared across API callers)
        ch_config = config.get('companies_house', {})
        self.http_client = HttpxClient(timeout=ch_config.get('timeout_seconds', 30))
        
        # Companies House client (injected seam — entity resolution)
        self.ch_client = CompanyHouseClient(
            api_key=ch_config.get('api_key', ''),
            base_url=ch_config.get('base_url', 'https://api.company-information.service.gov.uk'),
            http=self.http_client,
            timeout_seconds=ch_config.get('timeout_seconds', 30),
        )
        
        # Contact extractor (pure seam — regex over scraped text)
        self.contact_extractor = ContactExtractor()
        
        # TPS/CTPS compliance service
        self.tps_ctps_service = TPSCTPSService(config)
        
        # Exclusion list (do-not-call)
        self.exclusion_list = ExclusionList(config)
        
        # Processed-leads registry (injected seam)
        self.registry = LeadRegistry()
        
        # Address resolver for address-based lead enrichment (injected seam)
        self.address_resolver = address_resolver or AddressResolver(config)
        
        # Rate limiting for Firecrawl API calls
        self._last_request_time = 0.0
        self._request_delay = self.researcher_config.get('request_delay_seconds', 1.0)
        
        with open('prompts/researcher_prompt.txt', 'r') as f:
            self.prompt = f.read()
    

    async def discover_website(self, company_name: str, city: str) -> Optional[str]:
        """Discover company website via search."""
        # Try multiple search strategies
        queries = [
            f'"{company_name}" website',
            f'"{company_name}" site:',
            f'{company_name} {city} website',
        ]
        
        for query in queries:
            try:
                results = await self.search_manager.search(query, limit=5)
                for result in results:
                    url = result.get('url', '')
                    if not url:
                        continue
                    
                    # Extract domain
                    parsed = urlparse(url)
                    domain = parsed.netloc.lower().replace('www.', '')
                    
                    # Skip known non-business domains (directories, review sites, social, regulators, etc.)
                    skip_domains = [
                        'trustpilot.com', 'checkatrade.com', 'yell.com', 'yelp.com',
                        'facebook.com', 'linkedin.com', 'twitter.com', 'instagram.com',
                        'companieshouse.gov.uk', 'gov.uk', 'wikipedia.org',
                        'endole.co.uk', 'opencorporates.com', 'companycheck.co.uk',
                        'duedil.com', 'creditsafe.com', 'experian.co.uk', 'equifax.co.uk',
                        'zoominfo.com', 'apollo.io', 'rocketreach.co', 'hunter.io',
                        'cylex-uk.co.uk', 'cylex.co.uk', 'cqc.org.uk', 'cqc.org',
                        'pinterest.com', 'pinterest.co.uk', 'facebook.com', 'twitter.com',
                        'companieslist.co.uk', 'companieslist.com', 'companylist.co.uk',
                        'companyinformation.co.uk', 'company-data.co.uk', 'bizdb.co.uk',
                        'datagardener.com', 'checkcompany.co.uk', 'companiesintheuk.co.uk',
                        'review.', 'reviews.', 'directory.', 'listing.', 'business.',
                        'companies.', 'corporate.', 'registry.', 'register.', 'data.',
                        'nhs.uk', 'nice.org.uk', 'gdc-uk.org', 'gmc-uk.org', 'nmc.org.uk'
                    ]
                    if any(skip in domain for skip in skip_domains):
                        continue
                    
                    # Proactive directory detection: check title/snippet for directory patterns
                    title = result.get('title', '').lower()
                    snippet = result.get('content', '').lower()
                    directory_indicators = [
                        'company profile', 'business profile', 'company directory',
                        'business directory', 'company listing', 'business listing',
                        'company search', 'business search', 'company information',
                        'business information', 'company details', 'business details',
                        'company registry', 'business registry', 'company register',
                        'business register', 'official company', 'official business',
                        'company house', 'companies house', 'incorporated', 'ltd ',
                        'limited ', 'plc ', 'llp ', 'company number', 'registration number'
                    ]
                    if any(indicator in title or indicator in snippet for indicator in directory_indicators):
                        continue
                    
                    # Verify company name appears in title/snippet (basic relevance check)
                    title = result.get('title', '').lower()
                    snippet = result.get('content', '').lower()
                    company_words = [w for w in company_name.lower().split() if len(w) > 3]
                    if any(word in title or word in snippet for word in company_words):
                        # Additional check: skip if URL path suggests a listing/directory page
                        path = parsed.path.lower()
                        # Skip deep paths that look like business listings
                        if path.count('/') > 2 or any(x in path for x in ['/company/', '/business/', '/profile/', '/listing/', '/details/', '/practice/', '/clinic/', '/dentist/']):
                            continue
                        # Construct clean homepage URL
                        return f"https://{domain}"
                        
            except Exception as e:
                print(f"  [!] Website discovery failed for query '{query}': {e}")
                continue
        
        return None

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

    async def scrape_website(self, url: str) -> Dict[str, Any]:
        """Scrape website for audit data + contact info (full HTML) via HttpClient seam."""
        firecrawl_config = self.config.get('firecrawl', {})
        api_url = f"{firecrawl_config['base_url']}/scrape"
        headers = {
            "Authorization": f"Bearer {firecrawl_config['api_key']}",
            "Content-Type": "application/json"
        }
        # Get FULL HTML (not just main content) for contact extraction
        payload = {
            "url": url,
            "formats": ["markdown", "html"],
            "onlyMainContent": False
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
                print(f"  [!] Website scrape failed for {url}: rate limited (429) after retries, Jina fallback failed")
                return {}
            resp.raise_for_status()
            return resp.json().get('data', {})
        except Exception as e:
            self._log_failure("Firecrawl", url, str(e))
            print(f"  [!] Website scrape failed for {url}: {e}")
            return {}
    
    async def scrape_contact_page(self, base_url: str) -> Dict[str, Any]:
        """Scrape ALL contact pages for additional contact info (tries multiple paths) via HttpClient seam."""
        contact_paths = [
            '/contact/', '/contact-us/', '/get-in-touch/', '/book-appointment/', '/appointments/',
            '/about/', '/team/', '/footer/', '/privacy/', '/about-us/', '/meet-the-team/'
        ]
        
        all_data = {"markdown": "", "html": ""}
        found_any = False
        
        for path in contact_paths:
            contact_url = base_url.rstrip('/') + path
            try:
                await self._rate_limit()
                firecrawl_config = self.config.get('firecrawl', {})
                api_url = f"{firecrawl_config['base_url']}/scrape"
                headers = {
                    "Authorization": f"Bearer {firecrawl_config['api_key']}",
                    "Content-Type": "application/json"
                }
                payload = {
                    "url": contact_url,
                    "formats": ["markdown", "html"],
                    "onlyMainContent": False
                }
                resp = await self.http_client.post(api_url, headers=headers, json=payload)
                if resp.status_code == 200:
                    data = resp.json().get('data', {})
                    md = data.get('markdown', '')
                    html = data.get('html', '')
                    if md or html:
                        print(f"    [OK] Scraped contact page: {contact_url}")
                        all_data["markdown"] += "\n\n" + md
                        all_data["html"] += "\n\n" + html
                        found_any = True
                elif resp.status_code == 429:
                    # Try Jina fallback
                    jina_result = await self._scrape_jina(contact_url)
                    if jina_result and jina_result.get('markdown'):
                        print(f"    [OK] Scraped contact page via Jina: {contact_url}")
                        all_data["markdown"] += "\n\n" + jina_result['markdown']
                        all_data["html"] += "\n\n" + jina_result.get('html', '')
                        found_any = True
                    else:
                        self._log_failure("Firecrawl", contact_url, "rate limited (429) after retries, Jina fallback failed")
                        print(f"  [!] Rate limited on contact page: {contact_url}, Jina fallback failed")
                else:
                    self._log_failure("Firecrawl", contact_url, f"HTTP {resp.status_code}")
                    print(f"  [!] Failed to scrape {contact_url}: HTTP {resp.status_code}")
            except Exception as e:
                self._log_failure("Firecrawl", contact_url, str(e))
                print(f"  [!] Failed to scrape {contact_url}: {e}")
                continue
        
        if found_any:
            print(f"    [OK] Combined {len(all_data['markdown'])} chars markdown, {len(all_data['html'])} chars HTML from contact pages")
        return all_data
    

    def check_technical_health(self, markdown: str, html: str) -> List[str]:
        """Quick technical audit from scraped content."""
        findings = []
        
        # HTTPS check
        if 'http://' in html and 'https://' not in html:
            findings.append("[!] Mixed HTTP/HTTPS content")
        
        # Mobile viewport
        if 'viewport' not in html:
            findings.append("[!] No mobile viewport meta tag")
        
        # Contact form
        if 'form' not in html.lower():
            findings.append("[!] No contact form detected")
        elif 'action=' not in html:
            findings.append("[!] Contact form may lack action handler")
        
        # Schema.org
        if 'schema.org' not in html and 'json-ld' not in html.lower():
            findings.append("[!] No Schema.org structured data detected")
        
        # GA4/GTM
        if 'GTM-' not in html and 'G-' not in html:
            findings.append("[!] No GA4/GTM detected")
        
        # Console errors (can't detect from static scrape)
        findings.append("[i] Console errors: cannot detect from static scrape")
        
        return findings
    
    def check_search_local(self, company_name: str, city: str, markdown: str) -> List[str]:
        """Check search/local presence indicators."""
        findings = []
        
        # GBP indicators
        if 'google.com/maps' in markdown or 'Google Maps' in markdown:
            findings.append("[OK] Google Maps embed found")
        else:
            findings.append("[!] No Google Maps embed on site")
        
        # NAP consistency
        findings.append("[i] NAP consistency: manual check needed")
        
        # Reviews
        if 'review' in markdown.lower():
            findings.append("[OK] Reviews/testimonials present on site")
        else:
            findings.append("[!] No reviews/testimonials on site")
        
        # Local pack / AI readiness
        if 'schema.org/LocalBusiness' in markdown or '"@type": "LocalBusiness"' in markdown:
            findings.append("[OK] LocalBusiness schema present")
        else:
            findings.append("[!] No LocalBusiness schema - poor AI/GEO readiness")
        
        return findings
    
    def check_tracking_funnel(self, markdown: str, html: str) -> List[str]:
        """Check tracking/funnel readiness."""
        findings = []
        
        if 'GTM-' in html:
            findings.append("[OK] GTM container present")
        else:
            findings.append("[!] No GTM - server-side tracking unlikely")
        
        if 'G-' in html:
            findings.append("[OK] GA4 measurement ID present")
        else:
            findings.append("[!] No GA4 detected")
        
        # Enhanced conversions / server-side
        if 'conversion_api' in html.lower() or 'server_side' in html.lower():
            findings.append("[OK] Server-side tracking indicators found")
        else:
            findings.append("[!] No server-side tracking indicators")
        
        # Form events
        if 'form' in html.lower() and ('gtag' in html.lower() or 'dataLayer' in html.lower()):
            findings.append("[OK] Form tracking likely configured")
        else:
            findings.append("[!] Form submission tracking not detected")
        
        # Phone click tracking
        if 'tel:' in html and ('gtag' in html or 'dataLayer' in html):
            findings.append("[OK] Phone click tracking likely")
        else:
            findings.append("[!] Phone click tracking not detected")
        
        return findings
    

    async def enrich_lead(self, signal: Dict[str, Any]) -> Dict[str, Any]:
        """Enrich a single signal into a researched lead."""
        business_name = signal.get('business_name_mentioned')
        city = signal.get('city_or_area')
        vertical = signal.get('vertical')
        signal_id = signal.get('signal_id')
        
        print(f"  [*] Researching: {business_name or 'Unknown'} in {city}")
        
        # Search Companies House
        search_query = f"{business_name} {city}" if business_name else f"{vertical} {city}"
        ch_results = await self.ch_client.search_companies(search_query)
        
        if not ch_results:
            print(f"    [X] No Companies House match")
            return None
        
        # Take first match (could improve with fuzzy matching)
        company = ch_results[0]
        company_number = company.get('company_number')
        company_name = company.get('title', business_name)
        company_status = company.get('company_status', '')
        
        # Check if already processed in a previous run
        if company_number and self.registry.is_processed(company_number=company_number):
            print(f"    [>] Lead already processed: {company_name} ({company_number})")
            return None
        
        # Skip dissolved/liquidated
        if company_status in ['dissolved', 'liquidation', 'receivership']:
            print(f"    [>] Company status: {company_status}")
            return None
        
        # Get details
        details = await self.ch_client.get_company_details(company_number)
        officers = await self.ch_client.get_company_officers(company_number)
        
        # Extract address
        address_parts = []
        reg_address = details.get('registered_office_address', {})
        for key in ['address_line_1', 'address_line_2', 'locality', 'postal_code']:
            if reg_address.get(key):
                address_parts.append(reg_address[key])
        address = ', '.join(address_parts) if address_parts else "UNVERIFIED"
        
        # Contact person (first director)
        contact_person = None
        for officer in officers:
            if officer.get('officer_role') == 'director':
                contact_person = officer.get('name')
                break
        
        # Website discovery
        print(f"    Discovering website for {company_name}...")
        website = await self.discover_website(company_name, city)
        if website:
            print(f"    [OK] Discovered website: {website}")
        else:
            print(f"    [!] Could not discover website")
        
        # Scrape website if found
        technical_notes = []
        search_local_notes = []
        tracking_notes = []
        public_email = "UNVERIFIED"
        public_phone = "UNVERIFIED"
        
        if website:
            # First, try contact pages (more reliable for contact info)
            print(f"    Checking contact pages for contact info...")
            contact_page = await self.scrape_contact_page(website)
            cp_markdown = contact_page.get('markdown', '')
            cp_html = contact_page.get('html', '')
            cp_contact = self.contact_extractor.extract(cp_markdown, cp_html) if (cp_markdown or cp_html) else {"email": None, "phone": None}
            
            # Then scrape main page for audit
            scraped = await self.scrape_website(website)
            markdown = scraped.get('markdown', '')
            html = scraped.get('html', '')
            main_contact = self.contact_extractor.extract(markdown, html)
            
            # PRIORITIZE contact page results over main page
            public_email = cp_contact['email'] or main_contact['email'] or "UNVERIFIED"
            public_phone = cp_contact['phone'] or main_contact['phone'] or "UNVERIFIED"
            
            # Final artifact check - reject any remaining artifacts
            if public_email != "UNVERIFIED":
                artifact_checks = [
                    'mhtml.blink', 'mhtml.', 'frame-', 'cid:', '@example.', '@test.', '@localhost', '@local.'
                ]
                if any(check in public_email.lower() for check in artifact_checks):
                    print(f"    [!] Rejected artifact email: {public_email}")
                    public_email = "UNVERIFIED"
                else:
                    print(f"    [OK] Found email: {public_email}")
            if public_phone != "UNVERIFIED":
                print(f"    [OK] Found phone: {public_phone}")
            
            technical_notes = self.check_technical_health(markdown, html)
            search_local_notes = self.check_search_local(company_name, city, markdown)
            tracking_notes = self.check_tracking_funnel(markdown, html)
        
        # Fallback enrichment: if contact info is still UNVERIFIED, try address-based resolution
        if public_email == "UNVERIFIED" or public_phone == "UNVERIFIED":
            address_extracted = signal.get('address_extracted')
            
            # Fallback 1: Address resolution via Google Maps API
            if address_extracted:
                print(f"    [*] Contact info incomplete, trying address resolution: {address_extracted[:80]}...")
                resolution = await self.address_resolver.resolve(address_extracted)
                if resolution and resolution.confidence >= 0.6:
                    print(f"    [OK] Address resolved: {resolution.company_name} ({resolution.confidence:.0%})")
                    # Use resolved website if we don't have one
                    if not website and resolution.website:
                        website = resolution.website
                        print(f"    [OK] Website from address resolution: {website}")
                    # Use resolved phone
                    if public_phone == "UNVERIFIED" and resolution.phone:
                        public_phone = resolution.phone
                        print(f"    [OK] Phone from address resolution: {public_phone}")
                    # If we got a new website, scrape it for contact info
                    if website and (public_email == "UNVERIFIED" or public_phone == "UNVERIFIED"):
                        scraped = await self.scrape_website(website)
                        markdown = scraped.get('markdown', '')
                        html = scraped.get('html', '')
                        contact_page = await self.scrape_contact_page(website)
                        cp_markdown = contact_page.get('markdown', '')
                        cp_html = contact_page.get('html', '')
                        cp_contact = self.contact_extractor.extract(cp_markdown, cp_html) if (cp_markdown or cp_html) else {"email": None, "phone": None}
                        main_contact = self.contact_extractor.extract(markdown, html)
                        public_email = cp_contact['email'] or main_contact['email'] or public_email
                        public_phone = cp_contact['phone'] or main_contact['phone'] or public_phone
                        # Re-validate email artifact
                        if public_email != "UNVERIFIED":
                            artifact_checks = ['mhtml.blink', 'mhtml.', 'frame-', 'cid:', '@example.', '@test.', '@localhost', '@local.']
                            if any(check in public_email.lower() for check in artifact_checks):
                                public_email = "UNVERIFIED"
                else:
                    print(f"    [!] Address resolution failed or low confidence")
            
            # Fallback 2: Address-based web search
            if public_email == "UNVERIFIED" or public_phone == "UNVERIFIED":
                if address_extracted:
                    print(f"    [*] Trying web search for address: {address_extracted[:80]}...")
                    search_results = await self.search_manager.search(f"{address_extracted} {company_name}", limit=5)
                    for result in search_results:
                        result_url = result.get('url', '')
                        if result_url and result_url != website:
                            try:
                                scraped = await self.scrape_website(result_url)
                                markdown = scraped.get('markdown', '')
                                html = scraped.get('html', '')
                                contact_page = await self.scrape_contact_page(result_url)
                                cp_markdown = contact_page.get('markdown', '')
                                cp_html = contact_page.get('html', '')
                                cp_contact = self.contact_extractor.extract(cp_markdown, cp_html) if (cp_markdown or cp_html) else {"email": None, "phone": None}
                                main_contact = self.contact_extractor.extract(markdown, html)
                                contact_email = cp_contact['email'] or main_contact['email']
                                contact_phone = cp_contact['phone'] or main_contact['phone']
                                if contact_email or contact_phone:
                                    print(f"    [OK] Found contact info from search: {result_url}")
                                    website = result_url
                                    public_email = contact_email or public_email
                                    public_phone = contact_phone or public_phone
                                    break
                            except Exception as e:
                                print(f"    [!] Failed to scrape {result_url}: {e}")
                                continue
        
        # Determine company type
        company_type = "Ltd"
        if 'llp' in company_name.lower():
            company_type = "LLP"
        elif 'clinic' in company_name.lower() or 'practice' in company_name.lower():
            company_type = "clinic"
        
        # Build complaint tie-in
        complaint = signal.get('complaint_or_friction_summary', '')
        complaint_tie_in = f"Complaint: '{complaint[:100]}...' Audit: {technical_notes[0] if technical_notes else 'No site data'}"
        
        # Top pains
        top_pains = []
        if any('form' in n.lower() and ('500' in n or 'error' in n or 'broken' in n) for n in technical_notes):
            top_pains.append("Contact/booking form broken - losing leads")
        if any('map pack' in n.lower() or 'local pack' in n.lower() or 'schema' in n.lower() for n in search_local_notes):
            top_pains.append("Missing from local map pack - invisible to local searchers")
        if any('gtm' in n.lower() or 'ga4' in n.lower() or 'tracking' in n.lower() for n in tracking_notes):
            top_pains.append("No GA4/GTM/server-side tracking - ad spend unmeasurable")
        if any('phone' in n.lower() and ('missing' in n.lower() or 'not' in n.lower()) for n in technical_notes):
            top_pains.append("Phone number not clickable/trackable on mobile")
        if not top_pains:
            top_pains = ["Technical debt slowing conversions", "Low local visibility"]
        
        # Recommended offer
        service_angles = signal.get('likely_service_angles', [])
        city_for_offer = city if city else "UK"
        vertical_for_offer = vertical if vertical else "business"
        if 'local_seo_gbp' in service_angles:
            offer = f"Free GBP Optimization Check — get into {city_for_offer} map pack for '{vertical_for_offer.replace('_', ' ')}'"
        elif 'server_side_tracking' in service_angles:
            offer = "Free 15-min Server-Side Tracking Audit — fix GA4/Ads attribution leaks"
        elif 'technical_seo_web_dev' in service_angles:
            offer = "Free Technical SEO Crawl — find why forms/submissions drop"
        elif 'ppc_google_ads' in service_angles:
            offer = "Free PPC Waste Audit — find where ad spend leaks"
        else:
            offer = "Free 15-min Digital Leak Audit — tracking + local + technical"
        
        # Check exclusion list before creating lead
        if public_phone != "UNVERIFIED" and public_phone:
            if self.exclusion_list.is_excluded(public_phone):
                print(f"    [X] Phone {public_phone} is on exclusion list, skipping lead")
                return None
        
        # Check TPS/CTPS for the phone number
        tps_ctps_blocked = False
        tps_ctps_register_type = None
        if public_phone != "UNVERIFIED" and public_phone:
            # TPS/CTPS check will be done in batch after all leads are enriched
            pass
        
        lead = {
            "lead_id": f"L{signal_id[1:]}" if signal_id else "L001",
            "from_signal_id": signal_id,
            "company_name": company_name,
            "company_type_note": company_type,
            "company_number": company_number,  # For deduplication
            "website": website or "UNVERIFIED",
            "address": address,
            "city": city,
            "vertical": vertical,  # Pass through signal's vertical for correct classification
            "contact_person": contact_person or "UNVERIFIED",
            "public_email": public_email,
            "public_phone": public_phone,
            "audit_findings": {
                "complaint_tie_in": complaint_tie_in,
                "technical_and_site_notes": technical_notes,
                "search_local_ai_notes": search_local_notes,
                "tracking_and_funnel_notes": tracking_notes
            },
            "top_immediate_pains": top_pains[:2],
            "recommended_raw_ideas_offer": offer,
            "first_seen": datetime.now().strftime("%Y-%m-%d"),
            "last_seen": datetime.now().strftime("%Y-%m-%d"),
        }
        
        # Mark lead as processed in registry
        self.registry.mark_processed(lead)
        
        return lead
    
    async def run(self, scout_output: Dict[str, Any]) -> Dict[str, Any]:
        """Run the Researcher stage."""
        print(f"[*] Researcher: Starting with model {self.model}")
        
        signals = scout_output.get('signals', [])
        max_leads = self.researcher_config.get('max_leads_to_research', 15)
        
        researched_leads = []
        
        for signal in signals[:max_leads]:
            lead = await self.enrich_lead(signal)
            if lead:
                researched_leads.append(lead)
                print(f"    [OK] Enriched: {lead['company_name']}")
            else:
                print(f"    [>] Skipped: {signal.get('business_name_mentioned', 'Unknown')}")
        
        # Run TPS/CTPS check on all leads
        print("  [TPS/CTPS] Checking phone numbers against TPS/CTPS registers...")
        allowed_leads, blocked_leads = await self.tps_ctps_service.filter_leads(researched_leads)
        
        # Check exclusion list
        final_leads = []
        for lead in allowed_leads:
            phone = lead.get('public_phone', 'UNVERIFIED')
            if phone != 'UNVERIFIED' and phone:
                if self.exclusion_list.is_excluded(phone):
                    print(f"  [EXCLUSION] Phone {phone} is on exclusion list, skipping lead")
                    continue
            final_leads.append(lead)
        
        if blocked_leads:
            print(f"  [TPS/CTPS] Blocked {len(blocked_leads)} leads (registered on TPS/CTPS)")
        
        output = {
            "researched_leads": final_leads,
            "signals_found": scout_output.get('signals_found', len(signals))
        }
        
        # Save
        run_date = scout_output.get('run_date', str(date.today()))
        output_file = self.output_dir / f"{run_date}_researcher.json"
        with open(output_file, 'w') as f:
            json.dump(output, f, indent=2)
        print(f"  [>>] Saved {len(final_leads)} leads to {output_file}")
        
        return output


async def main():
    config = load_config()
    # Load scout output
    scout_file = Path("outputs") / "2026-12-08_scout.json"
    if scout_file.exists():
        with open(scout_file) as f:
            scout_output = json.load(f)
    else:
        print("[X] No scout output found")
        return
    
    researcher = Researcher(config)
    result = await researcher.run(scout_output)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())