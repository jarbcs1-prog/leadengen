#!/usr/bin/env python3
"""
Export leads from daily pipeline outputs to organized human-readable format.
Creates date-organized lead files in E:\\Work\\leads\\
"""
import json
import shutil
from datetime import date
from pathlib import Path
import sys

# Force UTF-8 output on Windows
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

OUTPUTS_DIR = Path("outputs")
LEADS_DIR = Path("leads")

def export_daily_leads(run_date: str = None):
    """Export leads for a specific date to organized format."""
    if run_date is None:
        run_date = str(date.today())
    
    # Create date-based directory
    date_dir = LEADS_DIR / run_date
    date_dir.mkdir(parents=True, exist_ok=True)
    
    # Load archive (complete data)
    archive_file = OUTPUTS_DIR / run_date / f"{run_date}_archive.json"
    brief_file = OUTPUTS_DIR / run_date / f"{run_date}_brief.md"
    profiler_file = OUTPUTS_DIR / run_date / f"{run_date}_profiler.json"
    researcher_file = OUTPUTS_DIR / run_date / f"{run_date}_researcher.json"
    
    if not archive_file.exists():
        print(f"No archive found for {run_date}")
        return
    
    with open(archive_file) as f:
        archive = json.load(f)
    
    # Copy brief as-is (already human-readable)
    if brief_file.exists():
        shutil.copy2(brief_file, date_dir / "DAILY_BRIEF.md")
    
    # Create detailed lead cards (one per lead)
    leads = archive.get("action_queue", [])
    
    for i, lead in enumerate(leads, 1):
        lead_file = date_dir / f"LEAD_{i:02d}_{lead.get('index_key', 'UNKNOWN')}.md"
        
        content = f"""# Lead {i}: {lead.get('company_name', 'Unknown')}
**Index Key:** {lead.get('index_key', 'N/A')}
**Lead ID:** {lead.get('lead_id', 'N/A')}
**Date:** {run_date}

## Company Info
- **Company:** {lead.get('company_name', 'Unknown')}
- **Type:** {lead.get('company_type_note', 'Unknown')}
- **Website:** {lead.get('website', 'UNVERIFIED')}
- **Address:** {lead.get('address', 'UNVERIFIED')}
- **City:** {lead.get('city', 'UNVERIFIED')}

## Contact
- **Decision Maker:** {lead.get('contact_person', 'UNVERIFIED')}
- **Email:** {lead.get('public_email', 'UNVERIFIED')}
- **Phone:** {lead.get('public_phone', 'UNVERIFIED')}

## Classification
- **Vertical:** {lead.get('labels', {}).get('vertical_tag', 'Unknown')}
- **Primary Service:** {lead.get('labels', {}).get('primary_service_tag', 'Unknown')}
- **Priority Tier:** {lead.get('labels', {}).get('priority_tier', 'Unknown')}
- **Outreach Channel:** {lead.get('labels', {}).get('outreach_channel_primary', 'Unknown')}

## Pain Points
"""
        pains = lead.get('top_immediate_pains', [])
        if pains:
            for pain in pains:
                content += f"- {pain}\n"
        else:
            content += "- None identified\n"
        
        content += f"""

## Quick Close Thesis
{lead.get('quick_close_thesis', 'Not available')}

## Recommended Offer
{lead.get('recommended_raw_ideas_offer', 'Not specified')}

## Outreach Kit
### Cold Call Opener
```
{lead.get('outreach_kit', {}).get('cold_call_opener', 'Not available')}
```

### Email Subject
{lead.get('outreach_kit', {}).get('email_subject', 'Not available')}

### Email Body
```
{lead.get('outreach_kit', {}).get('email_body', 'Not available')}
```

### Objection Counter
{lead.get('outreach_kit', {}).get('objection_counter', 'Not available')}

## Audit Findings
### Complaint Tie-in
{lead.get('audit_findings', {}).get('complaint_tie_in', 'Not available')}

### Technical Issues
"""
        tech_notes = lead.get('audit_findings', {}).get('technical_and_site_notes', [])
        if tech_notes:
            for note in tech_notes:
                content += f"- {note}\n"
        else:
            content += "- None\n"
        
        content += "\n### Search/Local/AI Issues\n"
        search_notes = lead.get('audit_findings', {}).get('search_local_ai_notes', [])
        if search_notes:
            for note in search_notes:
                content += f"- {note}\n"
        else:
            content += "- None\n"
        
        content += "\n### Tracking/Funnel Issues\n"
        tracking_notes = lead.get('audit_findings', {}).get('tracking_and_funnel_notes', [])
        if tracking_notes:
            for note in tracking_notes:
                content += f"- {note}\n"
        else:
            content += "- None\n"
        
        content += f"""

## Validation Flags
"""
        flags = lead.get('validation_flags', [])
        if flags:
            for flag in flags:
                content += f"- ⚠️ {flag}\n"
        else:
            content += "- None\n"
        
        with open(lead_file, 'w', encoding='utf-8') as f:
            f.write(content)
    
    # Create summary CSV for quick import
    csv_file = date_dir / "LEADS_SUMMARY.csv"
    with open(csv_file, 'w', encoding='utf-8') as f:
        f.write("Index,IndexKey,Company,City,Vertical,Priority,Service,ContactPerson,Email,Phone,TopPain,OutreachChannel\n")
        for lead in leads:
            labels = lead.get('labels', {})
            pains = lead.get('top_immediate_pains', [])
            top_pain = pains[0] if pains else ""
            f.write(f"{lead.get('lead_id','')},{lead.get('index_key','')},{lead.get('company_name','')},{lead.get('city','')},{labels.get('vertical_tag','')},{labels.get('priority_tier','')},{labels.get('primary_service_tag','')},{lead.get('contact_person','')},{lead.get('public_email','')},{lead.get('public_phone','')},\"{top_pain}\",{labels.get('outreach_channel_primary','')}\n")
    
    print(f"Exported {len(leads)} leads to {date_dir}")

def export_all_dates():
    """Export all dates found in outputs directory."""
    for file in OUTPUTS_DIR.glob("*_archive.json"):
        run_date = file.stem.replace("_archive", "")
        export_daily_leads(run_date)

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        export_daily_leads(sys.argv[1])
    else:
        export_all_dates()