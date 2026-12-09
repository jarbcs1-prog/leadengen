"""
STAGE 4: COORDINATOR — Daily Run Control, QA & Action Queue
Produces the Daily Action Brief (Markdown + JSON archive).
"""
import json
import asyncio
from datetime import date
from pathlib import Path
from typing import Dict, Any, List
from config_loader import load_config, get_model_name, get_ollama_config

from stages.competitor_analysis import CompetitorAnalysis
from stages.search import BraveSearch
from stages.lead_registry import LeadRegistry
from stages.deduplicator import Deduplicator


class Coordinator:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.coordinator_config = config.get('coordinator', {})
        self.compliance_config = config.get('compliance', {})
        self.ollama_config = get_ollama_config(config)
        self.model = get_model_name(config, 'coordinator')
        self.output_dir = Path(self.coordinator_config.get('output_dir', 'outputs'))
        self.output_dir.mkdir(exist_ok=True)
        
        with open('prompts/coordinator_prompt.txt', 'r') as f:
            self.prompt = f.read()
        
        with open('prompts/brief_template.md', 'r') as f:
            self.brief_template = f.read()
        
        self.dedup_threshold = self.coordinator_config.get('dedup_threshold', 0.85)
        
        # Processed-leads registry + deduplicator (injected seams)
        self.registry = LeadRegistry()
        self.deduplicator = Deduplicator(self.dedup_threshold)
    

    def validate_lead(self, lead: Dict[str, Any]) -> Dict[str, Any]:
        """Validate lead quality and compliance."""
        flags = []
        
        # Check Companies House verified (implied by having lead_id from researcher)
        if not lead.get('lead_id'):
            flags.append("NO_LEAD_ID")
        
        # Check contact
        phone = lead.get('public_phone', 'UNVERIFIED')
        email = lead.get('public_email', 'UNVERIFIED')
        if phone == 'UNVERIFIED' and email == 'UNVERIFIED':
            flags.append("CONTACT_GAP")
        
        # Check PECR compliance
        if self.compliance_config.get('pecr_mode'):
            company_type = lead.get('company_type_note', '').lower()
            allowed = self.compliance_config.get('allowed_company_types', [])
            if not any(t in company_type for t in allowed):
                flags.append("PECR_RISK")
        
        # Check complaint tie-in
        if not lead.get('audit_findings', {}).get('complaint_tie_in'):
            flags.append("WEAK_COMPLAINT_TIE_IN")
        
        lead['validation_flags'] = flags
        return lead
    
    def rank_leads(self, leads: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Rank leads: Tier A first, then by urgency, value, contactability."""
        def score(lead):
            labels = lead.get('labels', {})
            tier = labels.get('priority_tier', 'C_LOW_FIT_SKIP')
            
            # Tier score
            tier_score = {'A_HOT_FAST_CLOSE': 1000, 'B_WARM_NURTURE': 100, 'C_LOW_FIT_SKIP': 0}.get(tier, 0)
            
            # Urgency: quantified pain
            pain = lead.get('top_pain', '') or (lead.get('top_immediate_pains', [''])[0] if lead.get('top_immediate_pains') else '')
            urgency = 0
            if any(kw in pain.lower() for kw in ['losing', '£', 'dropped', 'broken', '500', 'error', 'leak']):
                urgency = 50
            
            # Deal value proxy (vertical)
            vertical = labels.get('vertical_tag', '')
            value_map = {
                'healthcare_clinic': 40, 'dental_practice': 40, 'aesthetics_medspa': 35,
                'legal_solicitors': 35, 'accountants_tax': 30, 'trades_construction': 25,
                'home_services': 20, 'ecommerce_retail': 25, 'hospitality_restaurant': 15,
                'real_estate_lettings': 20
            }
            value = value_map.get(vertical, 10)
            
            # Contactability
            phone = lead.get('public_phone', 'UNVERIFIED')
            email = lead.get('public_email', 'UNVERIFIED')
            contact_score = 30 if phone != 'UNVERIFIED' else (15 if email != 'UNVERIFIED' else 0)
            
            # Decision maker
            dm = lead.get('contact_person', 'UNVERIFIED')
            dm_score = 20 if dm != 'UNVERIFIED' else 0
            
            return tier_score + urgency + value + contact_score + dm_score
        
        return sorted(leads, key=score, reverse=True)
    
    def generate_brief_markdown(self, summary: Dict, action_queue: List, gaps: List) -> str:
        """Generate Markdown brief from template."""
        from jinja2 import Template
        
        template = Template(self.brief_template)
        
        # Prepare tier A and B leads with index
        tier_a = [l for l in action_queue if l['labels']['priority_tier'] == 'A_HOT_FAST_CLOSE']
        tier_b = [l for l in action_queue if l['labels']['priority_tier'] == 'B_WARM_NURTURE']
        
        return template.render(
            run_date=summary['run_date'],
            summary=summary,
            action_queue=action_queue,
            tier_a=tier_a,
            tier_b=tier_b,
            gaps_to_fix=gaps,
            enumerate=enumerate  # Add enumerate to template context
        )
    
    async def run(self, profiler_output: Dict[str, Any]) -> Dict[str, Any]:
        """Run the Coordinator stage."""
        print(f"[*] Coordinator: Starting with model {self.model}")
        
        leads = profiler_output.get('profiled_leads', [])
        
        if not leads:
            print("  [!] No leads to process")
            return {}
        
        # Validate each lead
        print("  Validating leads...")
        validated = [self.validate_lead(lead) for lead in leads]
        
        # Deduplicate
        print("  Deduplicating...")
        unique = self.deduplicator.deduplicate(validated)
        print(f"  {len(leads)} -> {len(unique)} after dedup")
        
        # Rank
        print("  Ranking...")
        ranked = self.rank_leads(unique)
        
        # Competitor analysis for each lead
        print("  Running competitor analysis...")
        try:
            ca = CompetitorAnalysis(self.config)
            search_provider = None
            try:
                search_provider = BraveSearch(self.config)
            except Exception:
                print("    [!] No search provider available for competitor analysis")
            
            ranked = await ca.attach_competitors_to_leads(ranked, search_provider=search_provider)
        except Exception as e:
            print(f"  [!] Competitor analysis skipped: {e}")
            for lead in ranked:
                lead['competitors'] = []
                lead['competitor_count'] = 0
        
        # Count tiers
        tier_a = sum(1 for l in ranked if l['labels']['priority_tier'] == 'A_HOT_FAST_CLOSE')
        tier_b = sum(1 for l in ranked if l['labels']['priority_tier'] == 'B_WARM_NURTURE')
        tier_c = sum(1 for l in ranked if l['labels']['priority_tier'] == 'C_LOW_FIT_SKIP')
        
        # Mark all ranked leads as processed in registry
        for lead in ranked:
            self.registry.mark_processed(lead)
        
        # Build summary
        run_date = str(date.today())
        signals_found = profiler_output.get('signals_found', 0)
        summary = {
            "run_date": run_date,
            "signals_found": signals_found,
            "leads_verified": len(ranked),
            "tier_a_count": tier_a,
            "tier_b_count": tier_b,
            "tier_c_count": tier_c,
            "blockers": []
        }
        
        # Identify gaps
        gaps = []
        contact_gaps = sum(1 for l in ranked if 'CONTACT_GAP' in l.get('validation_flags', []))
        if contact_gaps:
            gaps.append(f"{contact_gaps} leads missing public contact (phone/email)")
        pepcr = sum(1 for l in ranked if 'PECR_RISK' in l.get('validation_flags', []))
        if pepcr:
            gaps.append(f"{pepcr} leads with PECR compliance risk")
        weak_tie = sum(1 for l in ranked if 'WEAK_COMPLAINT_TIE_IN' in l.get('validation_flags', []))
        if weak_tie:
            gaps.append(f"{weak_tie} leads with weak complaint-to-audit connection")
        
        # Build archive JSON
        archive = {
            "run_date": run_date,
            "market": "United Kingdom",
            "summary": summary,
            "action_queue": ranked,
            "gaps_to_fix": gaps
        }
        
        # Save JSON archive
        archive_file = self.output_dir / f"{run_date}_archive.json"
        with open(archive_file, 'w') as f:
            json.dump(archive, f, indent=2)
        print(f"  [>>] Saved archive to {archive_file}")
        
        # Generate Markdown brief
        brief_md = self.generate_brief_markdown(summary, ranked, gaps)
        brief_file = self.output_dir / f"{run_date}_brief.md"
        with open(brief_file, 'w') as f:
            f.write(brief_md)
        print(f"  [>>] Saved brief to {brief_file}")
        
        # Print summary
        print(f"\n[===] RUN SUMMARY -- {run_date}")
        print(f"  Leads verified: {summary['leads_verified']}")
        print(f"  Tier A (Hot): {tier_a}")
        print(f"  Tier B (Warm): {tier_b}")
        print(f"  Tier C (Skip): {tier_c}")
        print(f"  Gaps to fix: {len(gaps)}")
        
        if tier_a > 0:
            print(f"\n[>>] TOP TIER A LEADS:")
            for i, lead in enumerate([l for l in ranked if l['labels']['priority_tier'] == 'A_HOT_FAST_CLOSE'][:5]):
                # Extract company name from index_key or use lead_id
                company = lead.get('company_name', lead.get('lead_id', 'Unknown'))
                city = lead.get('city', lead['index_key'].split('-')[1] if '-' in lead['index_key'] else 'Unknown')
                contact = lead.get('public_phone') or lead.get('public_email') or 'N/A'
                print(f"  {i+1}. {lead['index_key']} | {company} | {city} | {contact}")
                print(f"     Pain: {lead.get('top_pain', lead.get('top_immediate_pains', [''])[0])}")
                print(f"     Opener: {lead['outreach_kit']['cold_call_opener'][:80]}...")
        
        return archive


async def main():
    config = load_config()
    profiler_file = Path("outputs") / "2026-12-08_profiler.json"
    if profiler_file.exists():
        with open(profiler_file) as f:
            profiler_output = json.load(f)
    else:
        print("[X] No profiler output found")
        return
    
    coordinator = Coordinator(config)
    result = await coordinator.run(profiler_output)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())