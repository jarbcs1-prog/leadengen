"""
Video Audit Template Generator
Generates 2-3 minute video audit scripts comparing business to top 3 competitors.
"""
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime
from jinja2 import Template


@dataclass
class CompetitorData:
    name: str
    gbp_rating: float
    review_count: int
    categories: List[str]
    has_photos: bool
    photo_count: int
    has_posts: bool
    post_frequency: str
    website_url: str
    has_booking: bool
    services_listed: List[str]
    description_length: int
    gbp_completeness_score: int  # 0-100


@dataclass
class BusinessAuditData:
    business_name: str
    city: str
    vertical: str
    service_keywords: List[str]
    gbp_rating: Optional[float]
    review_count: int
    categories: List[str]
    has_photos: bool
    photo_count: int
    has_posts: bool
    post_frequency: str
    website_url: str
    has_booking: bool
    services_listed: List[str]
    description: str
    description_length: int
    gbp_completeness_score: int
    missing_elements: List[str]
    top_competitors: List[CompetitorData]
    audit_date: str
    signal_category: str
    pain_points: List[str]


class VideoAuditGenerator:
    """Generates 2-3 minute video audit scripts comparing business to top 3 competitors."""
    
    def __init__(self, template_path: Optional[str] = None):
        self.template_path = Path(template_path) if template_path else Path("scripts/video_audit_template.j2")
        self.template = self._load_template()
    
    def _load_template(self) -> Template:
        if self.template_path.exists():
            with open(self.template_path, 'r', encoding='utf-8') as f:
                return Template(f.read())
        return self._get_default_template()
    
    def _get_default_template(self) -> Template:
        # Load from file to avoid Python string formatting issues with Jinja2 syntax
        template_file = Path("scripts/video_audit_template.j2")
        if template_file.exists():
            with open(template_file, 'r', encoding='utf-8') as f:
                return Template(f.read())
        # Minimal fallback
        return Template("{{ business_name }} - {{ city }}")
    
    def generate_audit_script(self, data: BusinessAuditData) -> str:
        """Generate video audit script from audit data."""
        # Prepare template variables
        business = {
            'name': data.business_name,
            'city': data.city,
            'vertical': data.vertical,
            'gbp_rating': data.gbp_rating or 0,
            'review_count': data.review_count,
            'categories': data.categories,
            'has_photos': data.has_photos,
            'photo_count': data.photo_count,
            'has_posts': data.has_posts,
            'post_frequency': data.post_frequency,
            'gbp_completeness_score': data.gbp_completeness_score,
            'missing_elements': data.missing_elements
        }
        
        # Prepare template variables
        template_vars = {
            'business_name': data.business_name,
            'city': data.city,
            'vertical': data.vertical,
            'primary_service': data.service_keywords[0] if data.service_keywords else data.vertical,
            'contact_name': 'Business Owner',
            'phone': '020-xxxx-xxxx',
            'email': 'audit@rawideas.ro',
            'enumerate': enumerate,
        }
        
        # Add competitor data directly for template access
        competitors = data.top_competitors[:3]
        for i, comp in enumerate(competitors):
            template_vars[f'comp{i+1}'] = comp
            template_vars[f'comp{i+1}_advantage'] = getattr(comp, 'advantage', 'Better optimization')
            template_vars[f'comp{i+1}_better'] = ', '.join(getattr(comp, 'better_aspects', ['Complete profile', 'More reviews', 'Active posts']))
        
        # Add business data for template
        business_data = {
            'name': data.business_name,
            'city': data.city,
            'vertical': data.vertical,
            'gbp_rating': data.gbp_rating or 0,
            'review_count': data.review_count,
            'categories': data.categories,
            'has_photos': data.has_photos,
            'photo_count': data.photo_count,
            'has_posts': data.has_posts,
            'post_frequency': data.post_frequency,
            'gbp_completeness_score': data.gbp_completeness_score,
            'missing_elements': data.missing_elements,
        }
        
        # Add missing_elements for template (used in gaps section)
        template_vars['missing_elements'] = data.missing_elements
        
        # Generate business_missing_details, competitor_comparison, impact, fix_suggestion for gaps section
        missing = data.missing_elements[:3]
        template_vars['business_missing_details'] = ['Missing ' + m for m in missing]
        template_vars['competitor_comparison'] = ['All top 3 have this optimized'] * len(missing)
        template_vars['impact'] = ['Lower map pack visibility', 'Lower trust signals', 'Lower conversion'][:len(missing)]
        template_vars['fix_suggestion'] = ['Add missing info', 'Upload photos', 'Create posts'][:len(missing)]
        
        # Add business object for template (used in scorecard)
        template_vars['business'] = {
            'name': data.business_name,
            'city': data.city,
            'vertical': data.vertical,
            'gbp_rating': data.gbp_rating or 0,
            'review_count': data.review_count,
            'categories': data.categories,
            'has_photos': data.has_photos,
            'photo_count': data.photo_count,
            'has_posts': data.has_posts,
            'post_frequency': data.post_frequency,
            'gbp_completeness_score': data.gbp_completeness_score,
        }
        
        # Add competitor data directly for template access (comp1, comp2, comp3)
        competitors = data.top_competitors[:3]
        print(f"DEBUG: Found {len(competitors)} competitors in data.top_competitors")
        for i, comp in enumerate(competitors):
            template_vars[f'comp{i+1}'] = comp
            template_vars[f'comp{i+1}_advantage'] = getattr(comp, 'advantage', 'Better optimization')
            template_vars[f'comp{i+1}_better'] = ', '.join(getattr(comp, 'better_aspects', ['Complete profile', 'More reviews', 'Active posts']))
            print(f"  Added comp{i+1}: {comp.name}")
        
        # Debug: print what we're passing to template
        print(f"DEBUG: template_vars keys: {list(template_vars.keys())}")
        for i in range(1, 4):
            key = f'comp{i}'
            if key in template_vars:
                comp = template_vars[key]
                print(f"  comp{i}: {comp.name if hasattr(comp, 'name') else comp}")
            else:
                print(f"  comp{i}: MISSING")
        
        return self.template.render(**template_vars)
    
    def generate_audit_json(self, data: BusinessAuditData) -> Dict:
        """Generate structured JSON for video production."""
        return {
            'business_name': data.business_name,
            'city': data.city,
            'vertical': data.vertical,
            'audit_date': data.audit_date,
            'signal_category': data.signal_category,
            'missing_elements': data.missing_elements,
            'gbp_completeness_score': data.gbp_completeness_score,
            'top_competitors': [
                {
                    'name': c.name,
                    'rating': c.gbp_rating,
                    'reviews': c.review_count,
                    'photo_count': c.photo_count,
                    'has_posts': c.has_posts,
                    'completeness_score': c.gbp_completeness_score,
                    'advantage': getattr(c, 'advantage', 'Better optimization')
                }
                for c in data.top_competitors[:3]
            ],
            'missing_elements': data.missing_elements,
            'pain_points': data.pain_points,
            'recommended_actions': [
                "Claim/verify GBP listing",
                "Add missing categories & services",
                "Upload 10+ high-quality photos",
                "Create first Google Post",
                "Set up review response templates",
                "Set up review monitoring"
            ]
        }


def create_audit_from_lead(lead: Dict, competitor_data: List[Dict]) -> BusinessAuditData:
    """Create audit data from lead and competitor research."""
    missing = []
    audit = lead.get('audit_findings', {})
    
    # Determine missing elements from audit
    tech = audit.get('technical_and_site_notes', [])
    local = audit.get('search_local_ai_notes', [])
    tracking = audit.get('tracking_and_funnel_notes', [])
    
    for note in tech + local + tracking:
        if '[!]' in note:
            if 'viewport' in note.lower():
                missing.append('Mobile viewport meta tag')
            elif 'contact form' in note.lower():
                missing.append('Functional contact form')
            elif 'schema' in note.lower():
                missing.append('Schema.org structured data')
            elif 'ga4' in note.lower() or 'gtm' in note.lower():
                missing.append('GA4/GTM tracking')
            elif 'maps' in note.lower():
                missing.append('Google Maps embed')
            elif 'localbusiness' in note.lower():
                missing.append('LocalBusiness schema')
            elif 'reviews' in note.lower() or 'testimonials' in note.lower():
                missing.append('Reviews/testimonials display')
    
    # Deduplicate
    missing = list(dict.fromkeys(missing))
    
    # Map competitors
    competitors = []
    for comp in lead.get('top_competitors', []):
        competitors.append(CompetitorData(
            name=comp.get('name', 'Competitor'),
            gbp_rating=comp.get('gbp_rating', 0),
            review_count=comp.get('review_count', 0),
            categories=comp.get('categories', []),
            has_photos=comp.get('has_photos', False),
            photo_count=comp.get('photo_count', 0),
            has_posts=comp.get('has_posts', False),
            post_frequency=comp.get('post_frequency', 'none'),
            website_url=comp.get('website', ''),
            has_booking=comp.get('has_booking', False),
            services_listed=comp.get('services_listed', []),
            description_length=comp.get('description_length', 0),
            gbp_completeness_score=comp.get('completeness_score', 0)
        ))
    
    return BusinessAuditData(
        business_name=lead.get('company_name', 'Business'),
        city=lead.get('city', 'Unknown'),
        vertical=lead.get('vertical', 'business'),
        service_keywords=[],
        gbp_rating=None,
        review_count=0,
        categories=[],
        has_photos=False,
        photo_count=0,
        has_posts=False,
        post_frequency='none',
        website_url=lead.get('website', ''),
        has_booking=False,
        services_listed=[],
        description='',
        description_length=0,
        gbp_completeness_score=0,
        missing_elements=list(set([m for m in missing if m])),
        top_competitors=competitors,
        audit_date=datetime.now().strftime('%Y-%m-%d'),
        signal_category='',
        pain_points=[]
    )