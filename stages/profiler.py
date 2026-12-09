"""
STAGE 3: PROFILER — Categorization, Indexing & First-Touch Outreach Prep
Takes researched leads, assigns labels, creates outreach kits.
"""
import json
import asyncio
from datetime import date
from pathlib import Path
from typing import Dict, Any, List
from config_loader import load_config, get_model_name, get_ollama_config


class Profiler:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.profiler_config = config.get('profiler', {})
        self.ollama_config = get_ollama_config(config)
        self.model = get_model_name(config, 'profiler')
        self.output_dir = Path(self.profiler_config.get('output_dir', 'outputs'))
        self.output_dir.mkdir(exist_ok=True)
        
        with open('prompts/profiler_prompt.txt', 'r') as f:
            self.prompt = f.read()
        
        # City and vertical codes for index keys
        self.city_codes = {
            # England
            'London': 'LON', 'Manchester': 'MAN', 'Birmingham': 'BIR',
            'Leeds': 'LEE', 'Liverpool': 'LIV', 'Bristol': 'BRI',
            'Sheffield': 'SHE', 'Newcastle': 'NEW', 'Nottingham': 'NOT',
            'Leicester': 'LEI', 'Brighton': 'BRT', 'St Albans': 'STA',
            'Bromsgrove': 'BRM', 'Bromley': 'BRL', 'Bolton': 'BOL',
            'Bradford': 'BRD', 'Blackburn': 'BBN', 'Bournemouth': 'BHM',
            'Bracknell': 'BRK', 'Basildon': 'BSD', 'Barnsley': 'BNS',
            'Burnley': 'BNY', 'Burton': 'BUT', 'Bury': 'BUR',
            'Cambridge': 'CAM', 'Canterbury': 'CBR', 'Carlisle': 'CL',
            'Chelmsford': 'CHL', 'Chester': 'CTR', 'Chichester': 'CST',
            'Colchester': 'CLS', 'Coventry': 'COV', 'Crawley': 'CRW',
            'Croydon': 'CRD', 'Derby': 'DBY', 'Doncaster': 'DNC',
            'Dudley': 'DUD', 'Durham': 'DHM', 'Ealing': 'EAL',
            'Enfield': 'ENF', 'Exeter': 'EXE', 'Gateshead': 'GAT',
            'Gloucester': 'GLS', 'Greenwich': 'GRW', 'Guildford': 'GLD',
            'Halifax': 'HLF', 'Harrow': 'HRW', 'Hartlepool': 'HRT',
            'Hemel Hempstead': 'HMH', 'Hereford': 'HRD', 'High Wycombe': 'HWY',
            'Huddersfield': 'HUD', 'Hull': 'HUL', 'Ilford': 'ILF',
            'Ipswich': 'IPS', 'Kingston': 'KNG', 'Kirklees': 'KRK',
            'Knowsley': 'KNW', 'Lambeth': 'LMB', 'Lancaster': 'LAN',
            'Leeds': 'LEE', 'Leicester': 'LEI', 'Lewisham': 'LSH',
            'Lichfield': 'LCH', 'Lincoln': 'LNC', 'Liverpool': 'LIV',
            'Luton': 'LTN', 'Maidstone': 'MDS', 'Medway': 'MDW',
            'Merton': 'MRT', 'Middlesbrough': 'MDB', 'Milton Keynes': 'MK',
            'Newcastle': 'NEW', 'Newham': 'NWH', 'Northampton': 'NMP',
            'Norwich': 'NRW', 'Nottingham': 'NOT', 'Oldham': 'OLD',
            'Oxford': 'OXF', 'Peterborough': 'PTE', 'Plymouth': 'PLY',
            'Portsmouth': 'PMS', 'Preston': 'PRS', 'Reading': 'RDG',
            'Redbridge': 'RDB', 'Richmond': 'RCH', 'Rochdale': 'RCD',
            'Rotherham': 'RTM', 'Salford': 'SLF', 'Salisbury': 'SLY',
            'Sandwell': 'SDW', 'Sefton': 'SFT', 'Sheffield': 'SHE',
            'Shropshire': 'SHR', 'Slough': 'SLO', 'Solihull': 'SOL',
            'Southampton': 'STH', 'Southend': 'SDN', 'St Albans': 'STA',
            'St Helens': 'SHL', 'Stockport': 'SPT', 'Stockton': 'STK',
            'Stoke': 'STK', 'Suffolk': 'SFK', 'Sunderland': 'SUN',
            'Surrey': 'SRY', 'Sutton': 'SUT', 'Swindon': 'SWD',
            'Tameside': 'TMS', 'Telford': 'TLF', 'Thurrock': 'THR',
            'Torquay': 'TQY', 'Tower Hamlets': 'THM', 'Trafford': 'TRF',
            'Wakefield': 'WKF', 'Walsall': 'WSL', 'Waltham Forest': 'WLF',
            'Wandsworth': 'WND', 'Warrington': 'WRT', 'Warwick': 'WRW',
            'Watford': 'WFD', 'Waveney': 'WVN', 'Westminster': 'WSM',
            'Wigan': 'WGN', 'Wirral': 'WRL', 'Wokingham': 'WOK',
            'Wolverhampton': 'WLV', 'Worcester': 'WOR', 'York': 'YRK',
            # Scotland
            'Glasgow': 'GLS', 'Edinburgh': 'EDI', 'Aberdeen': 'ABD',
            'Dundee': 'DND', 'Inverness': 'INV',
            # Wales
            'Cardiff': 'CDF', 'Swansea': 'SWA', 'Newport': 'NPT',
            # Northern Ireland
            'Belfast': 'BFS', 'Derry': 'DRY'
        }
        self.vertical_codes = {
            'healthcare_clinic': 'CLN', 'dental_practice': 'DEN',
            'aesthetics_medspa': 'AES', 'legal_solicitors': 'LEG',
            'accountants_tax': 'ACC', 'trades_construction': 'TRD',
            'home_services': 'HOM', 'ecommerce_retail': 'ECO',
            'hospitality_restaurant': 'HOS', 'real_estate_lettings': 'REA'
        }
        self.seq_counters = {}
    
    def generate_index_key(self, city: str, vertical: str) -> str:
        """Generate UK-[CITY]-[VERTICAL]-[SEQ] index key."""
        city_code = self.city_codes.get(city, 'XXX')
        vertical_code = self.vertical_codes.get(vertical, 'GEN')
        key = f"{city_code}-{vertical_code}"
        
        if key not in self.seq_counters:
            self.seq_counters[key] = 0
        self.seq_counters[key] += 1
        
        return f"UK-{key}-{self.seq_counters[key]:03d}"
    
    def build_llm_input(self, leads: List[Dict[str, Any]]) -> str:
        """Format leads for LLM processing."""
        content = "RESEARCHED LEADS:\n\n"
        for lead in leads:
            content += f"--- LEAD {lead['lead_id']} ---\n"
            content += f"Company: {lead['company_name']}\n"
            content += f"City: {lead['city']}\n"
            content += f"Vertical: {lead.get('vertical', 'unknown')}\n"
            content += f"Type: {lead['company_type_note']}\n"
            content += f"Website: {lead['website']}\n"
            content += f"Contact: {lead['contact_person']} | {lead['public_email']} | {lead['public_phone']}\n"
            content += f"Pains: {', '.join(lead['top_immediate_pains'])}\n"
            content += f"Recommended Offer: {lead['recommended_raw_ideas_offer']}\n"
            content += f"Audit Tie-in: {lead['audit_findings']['complaint_tie_in']}\n\n"
        return content
    
    async def call_ollama(self, prompt: str) -> Dict[str, Any]:
        """Call Ollama with structured JSON output."""
        url = f"{self.ollama_config['base_url']}/api/generate"
        payload = {
            "model": self.model,
            "prompt": prompt,
            "format": "json",
            "options": {
                "temperature": 0.05,  # Lower temperature for more deterministic output
                "num_ctx": 8192,
                "repeat_penalty": 1.1,
            },
            "stream": False
        }
        
        import httpx
        async with httpx.AsyncClient(timeout=self.ollama_config['timeout_seconds']) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            result = resp.json()
            response_text = result.get('response', '{}')
            # Try to parse, with fallback for malformed JSON
            try:
                return json.loads(response_text)
            except json.JSONDecodeError as e:
                # Try to extract JSON from response if it has extra text
                import re
                json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
                if json_match:
                    try:
                        return json.loads(json_match.group(0))
                    except json.JSONDecodeError:
                        pass
                raise e
    
    def assign_labels_locally(self, lead: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback local labeling if LLM fails."""
        pains = lead['top_immediate_pains']
        pains_str = ' '.join(pains).lower()
        
        # Priority tier
        has_phone = lead['public_phone'] != 'UNVERIFIED'
        has_email = lead['public_email'] != 'UNVERIFIED'
        has_contact = has_phone or has_email
        has_decision_maker = lead['contact_person'] != 'UNVERIFIED'
        high_value_vertical = lead.get('vertical') in ['healthcare_clinic', 'dental_practice', 'legal_solicitors', 'aesthetics_medspa']
        
        if has_contact and has_decision_maker and high_value_vertical:
            priority = "A_HOT_FAST_CLOSE"
        elif has_contact:
            priority = "B_WARM_NURTURE"
        else:
            priority = "C_LOW_FIT_SKIP"
        
        # Primary service tag
        service_angles = ['local_seo_gbp', 'server_side_tracking', 'technical_seo_web_dev', 'ppc_google_ads', 'geo_aeo']
        primary_service = 'local_seo_gbp'
        for angle in service_angles:
            if any(angle.replace('_', ' ') in p for p in pains):
                primary_service = angle
                break
        
        # Outreach channel
        if has_phone and priority == "A_HOT_FAST_CLOSE":
            channel = "phone_first"
        elif has_email:
            channel = "email_first"
        else:
            channel = "multi_channel"
        
        return {
            "priority_tier": priority,
            "primary_service_tag": primary_service,
            "vertical_tag": lead.get('vertical', 'healthcare_clinic'),
            "outreach_channel_primary": channel
        }
    
    def _validate_profiled_leads(self, profiled_leads: List[Dict[str, Any]], expected_count: int) -> bool:
        """Validate LLM output has minimum acceptable leads with required fields."""
        # Accept if we have at least 80% of expected leads with basic structure
        if len(profiled_leads) < max(1, int(expected_count * 0.8)):
            return False
        for lead in profiled_leads:
            # Must have at least labels and some outreach content
            if not isinstance(lead.get('labels'), dict) or 'priority_tier' not in lead['labels']:
                return False
            if 'outreach_kit' not in lead and 'cold_call_opener' not in lead:
                return False
        return True
    
    async def run(self, researcher_output: Dict[str, Any]) -> Dict[str, Any]:
        """Run the Profiler stage with LLM output validation and retry."""
        print(f"[*] Profiler: Starting with model {self.model}")
        
        leads = researcher_output.get('researched_leads', [])
        
        if not leads:
            return {"profiled_leads": []}
        
        # Build LLM input
        llm_input = self.build_llm_input(leads)
        full_prompt = f"{self.prompt}\n\n{llm_input}"
        
        # Retry loop for LLM output validation (max 2 retries)
        max_retries = 2
        profiled_leads = []
        
        for attempt in range(max_retries + 1):
            # Call LLM
            if attempt == 0:
                print(f"  Calling {self.model} for profiling...")
            else:
                print(f"  Retry {attempt}/{max_retries}: Calling {self.model} with stricter prompt...")
            
            try:
                # Add stricter instruction on retries
                retry_prompt = full_prompt
                if attempt > 0:
                    retry_prompt += f"\n\nIMPORTANT: You MUST return exactly {len(leads)} profiled leads in the 'profiled_leads' array. Every input lead must have a corresponding output with index_key, labels and outreach_kit. Do not omit any leads."
                
                llm_output = await self.call_ollama(retry_prompt)
                profiled_leads = llm_output.get('profiled_leads', [])
            except Exception as e:
                print(f"  [!] LLM profiling failed: {e}")
                profiled_leads = []
            
            # Validate output
            if self._validate_profiled_leads(profiled_leads, len(leads)):
                print(f"  [OK] LLM returned {len(profiled_leads)} of {len(leads)} leads - validation passed")
                break
            else:
                print(f"  [!] LLM output invalid (got {len(profiled_leads)}/{len(leads)} valid leads)")
                if attempt < max_retries:
                    await asyncio.sleep(1)  # Brief pause before retry
                    continue
                else:
                    print(f"  [!] All retries exhausted, using local fallback")
                    profiled_leads = []
        
        # If LLM output is empty or malformed after retries, use local fallback for all
        if not profiled_leads:
            print("  Using local fallback labeling...")
            profiled_leads = []
            for lead in leads:
                labels = self.assign_labels_locally(lead)
                index_key = self.generate_index_key(lead['city'], lead.get('vertical', 'healthcare_clinic'))
                
                # Generate basic outreach kit
                outreach_kit = self.generate_outreach_kit(lead, labels)
                
                # Preserve all researcher fields for downstream stages
                profiled_lead = {
                    "index_key": index_key,
                    "lead_id": lead['lead_id'],
                    "company_name": lead['company_name'],
                    "company_type_note": lead.get('company_type_note'),
                    "website": lead.get('website'),
                    "address": lead.get('address'),
                    "city": lead.get('city'),
                    "contact_person": lead.get('contact_person'),
                    "public_email": lead.get('public_email'),
                    "public_phone": lead.get('public_phone'),
                    "audit_findings": lead.get('audit_findings'),
                    "top_immediate_pains": lead.get('top_immediate_pains'),
                    "recommended_raw_ideas_offer": lead.get('recommended_raw_ideas_offer'),
                    "from_signal_id": lead.get('from_signal_id'),
                    "labels": labels,
                    "quick_close_thesis": f"{lead['company_name']} has {lead['top_immediate_pains'][0]} — fixable in 15 min audit",
                    "outreach_kit": outreach_kit
                }
                profiled_leads.append(profiled_lead)
        else:
            # LLM returned some leads - process them and fill missing with local fallback
            print(f"  LLM returned {len(profiled_leads)} of {len(leads)} leads, filling {len(leads) - len(profiled_leads)} with local fallback")
            final_leads = []
            
            # Process LLM leads with merge
            for i, profiled in enumerate(profiled_leads):
                labels = profiled.get('labels', {})
                # Fix priority_tier format - handle LLM variations
                tier = labels.get('priority_tier', 'C_LOW_FIT_SKIP')
                tier_normalized = tier.replace(' ', '_').upper()
                if tier_normalized in ['A_HOT_FAST_CLOSE', 'A_HOT_FASTCLOSE']:
                    labels['priority_tier'] = 'A_HOT_FAST_CLOSE'
                elif tier_normalized in ['B_WARM_NURTURE', 'B_WARM_NURTURE']:
                    labels['priority_tier'] = 'B_WARM_NURTURE'
                elif tier_normalized in ['C_LOW_FIT_SKIP', 'C_LOW_FITSKIP']:
                    labels['priority_tier'] = 'C_LOW_FIT_SKIP'
                else:
                    labels['priority_tier'] = 'C_LOW_FIT_SKIP'
                # Ensure valid service tag
                valid_services = ['server_side_tracking', 'ppc_google_ads', 'local_seo_gbp', 'geo_aeo', 'technical_seo_web_dev']
                if labels.get('primary_service_tag') not in valid_services:
                    labels['primary_service_tag'] = 'local_seo_gbp'
                # Ensure valid vertical tag
                valid_verticals = ['healthcare_clinic', 'dental_practice', 'aesthetics_medspa', 'legal_solicitors', 'accountants_tax', 'trades_construction', 'home_services', 'ecommerce_retail', 'hospitality_restaurant', 'real_estate_lettings']
                if labels.get('vertical_tag') not in valid_verticals:
                    labels['vertical_tag'] = leads[i].get('vertical', 'healthcare_clinic') if i < len(leads) else 'healthcare_clinic'
                # Ensure valid channel
                valid_channels = ['phone_first', 'email_first', 'multi_channel']
                if labels.get('outreach_channel_primary') not in valid_channels:
                    labels['outreach_channel_primary'] = 'phone_first'
                profiled['labels'] = labels
                
                # Fix LLM hallucination: "Random Ideas" → "Raw Ideas" in outreach kit fields
                outreach_kit = profiled.get('outreach_kit', {})
                if outreach_kit:
                    for kit_field in ['cold_call_opener', 'email_subject', 'email_body', 'objection_counter']:
                        if outreach_kit.get(kit_field):
                            outreach_kit[kit_field] = outreach_kit[kit_field].replace('Random Ideas', 'Raw Ideas')
                
                # Merge researcher fields that LLM output may not include
                if i < len(leads):
                    researcher_lead = leads[i]
                    for field in ['company_type_note', 'website', 'address', 'city', 'contact_person', 
                                  'public_email', 'public_phone', 'audit_findings', 
                                  'top_immediate_pains', 'recommended_raw_ideas_offer', 'from_signal_id', 'vertical']:
                        if field not in profiled and field in researcher_lead:
                            profiled[field] = researcher_lead[field]
                
                # Always regenerate index key using merged researcher data (correct vertical)
                if i < len(leads):
                    researcher_lead = leads[i]
                    city = profiled.get('city') or researcher_lead.get('city', 'Unknown')
                    vertical = profiled.get('vertical') or researcher_lead.get('vertical', 'healthcare_clinic')
                    profiled['index_key'] = self.generate_index_key(city, vertical)
                
                final_leads.append(profiled)
            
            # Fill remaining leads with local fallback
            for i in range(len(profiled_leads), len(leads)):
                lead = leads[i]
                labels = self.assign_labels_locally(lead)
                index_key = self.generate_index_key(lead['city'], lead.get('vertical', 'healthcare_clinic'))
                
                outreach_kit = self.generate_outreach_kit(lead, labels)
                
                profiled_lead = {
                    "index_key": index_key,
                    "lead_id": lead['lead_id'],
                    "company_name": lead['company_name'],
                    "company_type_note": lead.get('company_type_note'),
                    "website": lead.get('website'),
                    "address": lead.get('address'),
                    "city": lead.get('city'),
                    "contact_person": lead.get('contact_person'),
                    "public_email": lead.get('public_email'),
                    "public_phone": lead.get('public_phone'),
                    "audit_findings": lead.get('audit_findings'),
                    "top_immediate_pains": lead.get('top_immediate_pains'),
                    "recommended_raw_ideas_offer": lead.get('recommended_raw_ideas_offer'),
                    "from_signal_id": lead.get('from_signal_id'),
                    "vertical": lead.get('vertical'),
                    "labels": labels,
                    "quick_close_thesis": f"{lead['company_name']} has {lead['top_immediate_pains'][0]} — fixable in 15 min audit",
                    "outreach_kit": outreach_kit
                }
                final_leads.append(profiled_lead)
            
            profiled_leads = final_leads
        
        output = {
            "profiled_leads": profiled_leads,
            "signals_found": researcher_output.get('signals_found', 0)
        }
        
        # Save
        run_date = str(date.today())
        output_file = self.output_dir / f"{run_date}_profiler.json"
        with open(output_file, 'w') as f:
            json.dump(output, f, indent=2)
        print(f"  [>>] Saved {len(profiled_leads)} profiled leads to {output_file}")
        
        return output
    
    def generate_outreach_kit(self, lead: Dict[str, Any], labels: Dict[str, str]) -> Dict[str, str]:
        """Generate outreach kit locally."""
        company = lead['company_name']
        city = lead['city']
        pain = lead['top_immediate_pains'][0] if lead['top_immediate_pains'] else "conversion leaks"
        contact = lead['contact_person']
        service = labels['primary_service_tag'].replace('_', ' ')
        channel = labels['outreach_channel_primary']
        
        # Cold call opener
        if channel == "phone_first":
            opener = f"Hi {contact or 'there'} — calling from Raw Ideas. I noticed {company} in {city} has a few recent reviews mentioning {pain.lower()}. We help {labels['vertical_tag'].replace('_', ' ')}s fix exactly that — tracking where leads drop off and getting the map pack working. Worth a quick 15-min look at what's leaking? Happy to share a 2-min screen-record of what I see if that's easier."
        else:
            opener = f"Hi {contact or 'there'} — from Raw Ideas. Saw {company}'s {pain.lower()} and thought you'd want to know. We fix this for {labels['vertical_tag'].replace('_', ' ')}s. Open to a 15-min diagnostic?"
        
        # Email
        email_subject = f"{company} {city} — {pain[:40]}"
        email_body = f"""Hi {contact or 'there'},

Saw a few recent reviews noting {pain.lower()} at {company}.

We help {labels['vertical_tag'].replace('_', ' ')}s fix conversion leaks like this — {service} to see where leads drop, GBP optimization to appear in map pack and form/funnel repairs.

Open to a 15-min diagnostic? I'll record a 2-min walkthrough of what I find either way.

Best,
[Your Name]
Raw Ideas — rawideas.ro

PS — If not relevant, just reply "remove" and I'll take you off my list."""
        
        # Objection counter
        objection = "Great — most clients have an agency too. We plug the specific tracking/technical gaps agencies often miss. Happy to show a 2-min audit of what's leaking."
        
        return {
            "cold_call_opener": opener,
            "email_subject": email_subject,
            "email_body": email_body,
            "objection_counter": objection
        }


async def main():
    config = load_config()
    researcher_file = Path("outputs") / "2026-12-08_researcher.json"
    if researcher_file.exists():
        with open(researcher_file) as f:
            researcher_output = json.load(f)
    else:
        print("[X] No researcher output found")
        return
    
    profiler = Profiler(config)
    result = await profiler.run(researcher_output)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())