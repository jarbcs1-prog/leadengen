"""
Sales Call Prep Assistant - Stage: Pre-Call Research Briefs
Generates pre-call research briefs with company news, stakeholder backgrounds
and custom discovery question sets for sales calls.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any
from config_loader import load_config


class SalesCallPrepAssistant:
    """
    Generates pre-call research briefs with company news, stakeholder backgrounds
    and custom discovery question sets for sales calls.
    """

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or load_config()
        self.output_dir = Path("outputs/pre_call_briefs")
        self.output_dir.mkdir(exist_ok=True)

    async def generate_pre_call_brief(
        self,
        lead_id: str,
        company_name: str,
        city: str,
        vertical: str,
        contact_person: str = None,
        contact_email: str = None,
        public_phone: str = None,
        website: str = None,
        company_type: str = None,
        address: str = None,
        complaint_summary: str = "",
        likely_service_angles: List[str] = None,
        audit_findings: Dict = None,
        top_immediate_pains: List[str] = None,
        recommended_offer: str = "",
        additional_context: Dict = None
    ) -> Dict:
        """
        Generate a comprehensive pre-call research brief for a sales call.

        Args:
            lead_id: Unique lead identifier
            company_name: Business name
            city: City location
            vertical: Business vertical
            contact_person: Decision maker contact person
            contact_email: Contact email
            public_phone: Public phone number
            website: Company website
            company_type: Company type (Ltd, clinic, etc.)
            address: Physical address
            complaint_or_friction_summary: Summary of complaint/friction signal
            likely_service_angles: Service angles that match
            audit_findings: Audit findings from Researcher stage
            top_immediate_pains: Top immediate pains identified
            recommended_raw_ideas_offer: Recommended offer
            additional_context: Additional context from previous interactions

        Returns:
            Dict containing the complete pre-call brief
        """

        # Build comprehensive pre-call brief
        brief = {
            "lead_id": lead_id,
            "company_name": company_name,
            "city": city,
            "vertical": vertical,
            "contact_person": contact_person,
            "public_email": contact_email,
            "public_phone": public_phone,
            "website": website,
            "company_type": company_type,
            "address": address,
            "audit_date": datetime.now().isoformat(),
            "generated_at": datetime.now().isoformat(),
        }

        # 1. Company Profile & Background
        brief["company_profile"] = self._build_company_profile(
            company_name, city, vertical, company_type, address, website,
            complaint_summary, likely_service_angles
        )

        # 2. Decision Maker Profile
        brief["decision_maker"] = self._build_contact_profile(
            contact_person, contact_email, public_phone
        )

        # 3. Pain Points & Audit Findings
        brief["pain_points"] = self._build_pain_points(
            top_immediate_pains, complaint_summary,
            audit_findings
        )

        # 4. Recommended Offer & Value Prop
        brief["recommended_offer"] = recommended_offer
        brief["value_proposition"] = self._build_value_proposition(
            vertical, top_immediate_pains, likely_service_angles
        )

        # 5. Discovery Questions (customized per vertical & pains)
        brief["discovery_questions"] = self._build_discovery_questions(
            vertical, top_immediate_pains, likely_service_angles, company_type
        )

        # 6. Objection Handling Scripts
        brief["objection_handling"] = self._generate_objection_handling(
            vertical, top_immediate_pains, likely_service_angles
        )

        # 7. Conversation Flow
        brief["call_flow"] = self._build_call_flow(
            vertical, company_type, top_immediate_pains
        )

        # 8. Next Steps & Next Steps Options
        brief["next_steps"] = self._build_next_steps(
            vertical, top_immediate_pains, likely_service_angles
        )

        # 9. Risk Assessment
        brief["risk_assessment"] = self._build_risk_assessment(
            vertical, company_type, top_immediate_pains
        )

        # 10. Success Metrics & Follow-up
        brief["success_metrics"] = self._build_success_metrics(
            vertical, top_immediate_pains
        )

        # Save to file
        output_file = self.output_dir / f"{lead_id}_pre_call_brief.json"
        with open(output_file, "w") as f:
            json.dump(brief, f, indent=2)

        print(f"[OK] Pre-call brief generated: {output_file}")

        return brief

    def _build_company_profile(
        self, company_name: str, city: str, vertical: str,
        company_type: str, address: str, website: str,
        complaint_summary: str, service_angles: List[str]
    ) -> Dict:
        """Build company profile section of brief."""
        return {
            "company_name": company_name,
            "city": city,
            "vertical": vertical,
            "company_type": company_type or "Unknown",
            "address": address or "Not available",
            "website": website or "Not available",
            "complaint_summary": complaint_summary or "No specific complaint on file",
            "service_angles": service_angles or [],
            "key_insights": self._build_company_insights(
                company_name, city, vertical, company_type, complaint_summary
            )
        }

    def _build_company_insights(
        self, company_name: str, city: str, vertical: str,
        company_type: str, complaint_summary: str
    ) -> List[str]:
        """Generate insights about the company based on available data."""
        insights = []

        if vertical == "dental_practice":
            insights.append("Dental practices typically have high customer lifetime value")
            insights.append("Local SEO is critical for dental practices - patients search locally")
            insights.append("Online booking and patient acquisition are key pain points")
        elif vertical == "legal_solicitors":
            insights.append("Legal services have high customer lifetime value per case")
            insights.append("Local reputation and referrals are critical for solicitors")
            insights.append("Specialized services command premium pricing")
        elif vertical == "healthcare_clinic":
            insights.append("Healthcare clinics have recurring patient revenue"
                          if "clinic" in company_name.lower()
                else "Healthcare services have steady recurring revenue")
            insights.append("Local search visibility is critical for patient acquisition")
        elif vertical == "trades_construction":
            insights.append("Trades businesses rely heavily on local search and reviews")
            insights.append("Emergency services drive immediate conversion opportunities")
        elif vertical == "aesthetics_medspa":
            insights.append("Aesthetics medspas have high customer lifetime value")
            insights.append("Visual before/after content is important for marketing")
        elif vertical == "ecommerce_retail":
            insights.append("E-commerce businesses rely heavily on online visibility")
            insights.append("Local pickup and delivery options drive conversions")
        elif vertical == "hospitality_restaurant":
            insights.append("Hospitality businesses rely heavily on reviews and ratings")
            insights.append("Local search and map pack visibility is critical")
        elif vertical == "real_estate_lettings":
            insights.append("Real estate has high transaction values")
            insights.append("Local search visibility drives property inquiries")

        if complaint_summary:
            insights.append(f"Complaint signal: {complaint_summary[:100]}...")

        return insights

    def _build_contact_profile(
        self, contact_person: str, public_email: str, public_phone: str
    ) -> Dict:
        """Build contact person profile."""
        return {
            "name": contact_person or "Unknown",
            "email": public_email or "Not available",
            "phone": public_phone or "UNVERIFIED",
            "role": "Decision Maker" if contact_person else "Unknown",
            "contactability_score": self._score_contactability(
                public_email, public_phone, contact_person
            )
        }

    def _score_contactability(
        self, email: str, phone: str, contact_person: str
    ) -> str:
        """Score contactability based on available contact info."""
        score = 0
        if email and email != "UNVERIFIED":
            score += 40
        if phone and phone != "UNVERIFIED":
            score += 40
        if contact_person and contact_person != "UNVERIFIED":
            score += 20

        if score >= 80:
            return "High"
        elif score >= 40:
            return "Medium"
        else:
            return "Low"

    def _build_pain_points(
        self, top_immediate_pains: List[str], complaint_summary: str,
        audit_findings: Dict
    ) -> Dict:
        """Build pain points section."""
        return {
            "top_pains": top_immediate_pains or [],
            "complaint_summary": complaint_summary or "No specific complaint on file",
            "technical_issues": audit_findings.get("technical_and_site_notes", []) if audit_findings else [],
            "search_local_issues": audit_findings.get("search_local_ai_notes", []) if audit_findings else [],
            "tracking_issues": audit_findings.get("tracking_and_funnel_notes", []) if audit_findings else []
        }

    def _build_value_proposition(
        self, vertical: str, pains: List[str], service_angles: List[str]
    ) -> Dict:
        """Build value proposition based on vertical and pains."""
        value_props = {
            "healthcare_clinic": "Improve local visibility to attract more patients and increase patient lifetime value",
            "dental_practice": "Fix booking system and improve local SEO to capture more dental implant and cosmetic dentistry leads",
            "aesthetics_medspa": "Improve online visibility to attract high-value aesthetic clients",
            "legal_solicitors": "Improve local visibility to capture high-value legal cases",
            "accountants_tax": "Improve local visibility to attract tax and accounting clients",
            "trades_construction": "Improve local visibility to capture emergency and commercial trades leads",
            "home_services": "Improve local visibility to capture home service leads",
            "ecommerce_retail": "Improve online visibility to drive e-commerce sales",
            "hospitality_restaurant": "Improve local visibility and reviews to attract more diners",
            "real_estate_lettings": "Improve local visibility to attract property investors and renters"
        }

        return {
            "primary_value_prop": value_props.get(vertical, "Improve online visibility and conversion rates"),
            "service_angles": service_angles or [],
            "top_pains_addressed": pains or [],
            "value_proposition_summary": self._generate_value_proposition_summary(
                vertical, pains, service_angles
            )
        }

    def _generate_value_proposition_summary(
        self, vertical: str, pains: List[str], service_angles: List[str]
    ) -> str:
        """Generate a concise value proposition summary."""
        if not pains:
            return "Improve online visibility and conversion rates"

        primary_pain = pains[0] if pains else "conversion leaks"
        service = service_angles[0] if service_angles else "digital marketing"

        value_props = {
            "local_seo_gbp": "Get into the local map pack and capture more local customers",
            "server_side_tracking": "Fix server-side tracking to measure and optimize ad spend",
            "technical_seo_web_dev": "Fix technical SEO issues to improve search visibility",
            "ppc_google_ads": "Optimize PPC campaigns to reduce cost per lead",
            "geo_aeo": "Improve AI visibility to capture AI-driven search traffic"
        }

        return f"Fix {primary_pain.lower()} with {service.replace('_', ' ')} to increase leads and revenue"

    def _build_discovery_questions(
        self, vertical: str, pains: List[str], service_angles: List[str],
        company_type: str
    ) -> List[str]:
        """Build discovery questions based on vertical and pains."""
        base_questions = [
            "What are your current biggest challenges with lead generation?",
            "How are you currently measuring marketing ROI?",
            "What's your current customer acquisition cost?",
            "What's your ideal customer profile?",
            "What's your revenue goal for the next 12 months?"
        ]

        vertical_specific = {
            "dental_practice": [
                "How many new patient inquiries do you receive per month?",
                "What's your average patient lifetime value?",
                "Are you currently tracking where new patients come from?",
                "Do you have online booking on your website?",
                "Are you currently running any Google Ads campaigns?"
            ],
            "legal_solicitors": [
                "What types of cases do you specialize in?",
                "What's your average case value?",
                "How do you currently track case inquiries?",
                "Are you using any legal-specific marketing channels?",
                "What's your current client acquisition cost?"
            ],
            "trades_construction": [
                "How many leads do you receive per month?",
                "What's your average job value?",
                "Do you track where leads come from?",
                "Do you have emergency call-out tracking?",
                "What's your current lead-to-job conversion rate?"
            ],
            "healthcare_clinic": [
                "How many new patient inquiries do you receive per month?",
                "What's your average patient lifetime value?",
                "Do you track where patients find you?",
                "Do you have online booking?",
                "What's your current patient acquisition cost?"
            ]
        }

        if vertical in vertical_specific:
            base_questions.extend(vertical_specific[vertical])

        # Add pain-specific questions
        if "local map pack" in str(pains):
            base_questions.append("Have you claimed and optimized your Google Business Profile?")
        if "tracking" in str(pains).lower() or "server-side" in str(pains).lower():
            base_questions.append("Do you currently have GA4 and server-side tracking set up?")
        if "form" in str(pains).lower() or "booking" in str(pains).lower():
            base_questions.append("What's your current contact form conversion rate?")

        return list(set(base_questions))[:8]  # Limit to 8 questions, deduplicate

    def _generate_objection_handling(
        self, vertical: str, top_immediate_pains: List[str], service_angles: List[str]
    ) -> Dict[str, str]:
        """Generate objection handling responses for common sales objections."""
        vertical_display = vertical.replace("_", " ")
        service = service_angles[0] if service_angles else "digital marketing"
        primary_pain = top_immediate_pains[0] if top_immediate_pains else "conversion leaks"

        objections = {
            "I don't have time right now": (
                "I completely understand. Can I send a 2-minute video audit instead? "
                f"It covers exactly where {primary_pain} is happening and takes less time than this call."
            ),
            "We already have an agency": (
                "That's great. Most of our clients have an agency too — we plug the specific "
                f"tracking and technical gaps agencies often miss. Happy to show a quick audit of what's leaking."
            ),
            "Not interested, we're happy with our current marketing": (
                "I appreciate that. This isn't about replacing what works — it's about making sure "
                f"you're not losing leads to {primary_pain}. Worth a quick look either way?"
            ),
            "Just send me an email": (
                "Absolutely. I'll send a short overview with the audit findings and you can "
                "get back to me when you have 15 minutes."
            ),
            "We already have a marketing team": (
                "That's helpful — an in-house team makes this even easier. We give them the "
                f"tracking data and fixes they need for {service} without adding to their workload."
            ),
            "It's too expensive, no budget": (
                "The audit is free and the fixes we recommend typically pay for themselves "
                "by stopping the lead leaks we'll identify."
            ),
            "I need to ask my partner": (
                "Makes sense. I'll send everything you need to share and we can schedule a "
                "quick follow-up once you've both had a look."
            ),
            "Call me back tomorrow": (
                "No problem at all. What time tomorrow works best or should I send the audit "
                "ahead of time so you can review it first?"
            ),
        }

        return objections

    def _build_call_flow(
        self, vertical: str, company_type: str, top_immediate_pains: List[str]
    ) -> List[str]:
        """Build a structured sales call flow."""
        vertical_display = vertical.replace("_", " ")
        primary_pain = top_immediate_pains[0] if top_immediate_pains else "conversion leaks"

        return [
            "Opening: Introduce yourself and reference the specific pain signal (e.g. complaint or audit finding).",
            f"Hook: Mention {primary_pain} and the impact on {vertical_display} businesses in their area.",
            "Discovery: Ask about current lead sources, tracking and where leads drop off.",
            "Offer: Present the free audit and the specific service angle that matches their pain.",
            "Next Steps: Agree on a time to review the audit findings together.",
        ]

    def _build_next_steps(
        self, vertical: str, top_immediate_pains: List[str], service_angles: List[str]
    ) -> List[Dict[str, str]]:
        """Build suggested next steps with owners and timelines."""
        service = service_angles[0] if service_angles else "digital marketing"
        primary_pain = top_immediate_pains[0] if top_immediate_pains else "conversion leaks"

        return [
            {
                "step": "Send audit summary email",
                "owner": "Sales rep",
                "timeline": "Within 24 hours of call",
                "details": f"Include findings on {primary_pain} and recommended {service} fixes.",
            },
            {
                "step": "Schedule audit review meeting",
                "owner": "Sales rep + prospect",
                "timeline": "Within 3-5 business days",
                "details": "Walk through the 2-minute video audit and identify quick wins.",
            },
            {
                "step": "Propose fix engagement",
                "owner": "Sales rep",
                "timeline": "After audit review",
                "details": f"Outline scope for {service} implementation based on audit results.",
            },
        ]

    def _build_risk_assessment(
        self, vertical: str, company_type: str, top_immediate_pains: List[str]
    ) -> Dict[str, str]:
        """Identify sales risks and mitigations."""
        primary_pain = top_immediate_pains[0] if top_immediate_pains else "conversion leaks"

        return {
            "risk": f"Prospect may not perceive {primary_pain} as urgent",
            "severity": "Medium",
            "mitigation": "Use the audit data to quantify the lead loss and anchor on cost of inaction.",
            "secondary_risk": "Competitor or incumbent agency already in place",
            "secondary_severity": "Medium",
            "secondary_mitigation": "Position as a complement that fills tracking/technical gaps the agency misses.",
        }

    def _build_success_metrics(
        self, vertical: str, top_immediate_pains: List[str]
    ) -> Dict[str, str]:
        """Build key success metrics to track for this engagement."""
        primary_pain = top_immediate_pains[0] if top_immediate_pains else "conversion leaks"

        return {
            "primary_metric": "Lead conversion rate improvement",
            "target": "+20% within 90 days of fix implementation",
            "secondary_metric": "Cost per lead reduction",
            "target": f"Reduce waste from {primary_pain} by tracking and optimization",
            "measurement_method": "Compare GA4/GTM data before and after server-side tracking fix",
        }

    def generate_outreach_kit(self, lead: Dict[str, Any]) -> Dict:
        """Generate outreach kit for a lead.
        
        Args:
            lead: Lead data dictionary
            
        Returns:
            Outreach kit dictionary
        """
        company = lead.get('company_name', 'Business')
        city = lead.get('city', 'Unknown')
        contact_person = lead.get('contact_person', 'Business Owner')
        public_email = lead.get('public_email', 'UNVERIFIED')
        public_phone = lead.get('public_phone', 'UNVERIFIED')
        company_type = lead.get('company_type_note', 'Business')
        vertical = lead.get('vertical', 'business')
        service_angles = lead.get('service_angles', [])
        top_immediate_pains = lead.get('top_immediate_pains', [])

        return {
            "cold_call_opener": f"Hi {contact_person}, this is Alex from Raw Ideas. I noticed your {company_type} in {city} is missing from the local map pack for '{service_angles[0] if service_angles else 'local search'}'. We help clinics fix exactly that - tracking where leads drop off and getting the map pack working. Worth a quick 15-min look at what's leaking?",
            "email_subject": f"{company} - Improve Local Visibility & Conversion",
            "email_body": f"""Hi {contact_person},

Saw a few recent reviews noting the practice isn't showing in the local pack for '{service_angles[0] if service_angles else 'dental practice'}' in {city}.

We help clinics fix conversion leaks like this - server-side tracking to see where leads drop, GBP optimization to appear in map pack and form/funnel repairs.

Open to a 15-min diagnostic? I'll record a 2-min walkthrough of what I find either way.

Best,
Alex
Raw Ideas - rawideas.ro""",
            "objection_counter": "Great - most of our clients do too. We plug the specific tracking/technical gaps agencies often miss. Happy to show you a 2-3-minute audit of what's leaking."
        }