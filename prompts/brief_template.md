# Daily Action Brief — {{run_date}}

## Run Summary
- **Signals found**: {{summary.signals_found}}
- **Leads verified**: {{summary.leads_verified}}
- **Tier A (Hot)**: {{summary.tier_a_count}}
- **Tier B (Warm)**: {{summary.tier_b_count}}
- **Tier C (Skip)**: {{summary.tier_c_count}}
- **Blockers/Missing**:
{% for blocker in summary.blockers %}
  - {{blocker}}
{% endfor %}

---

## [HOT] Top Priority Call Queue (Tier A)
| # | Index Key | Company | City | Vertical | Contact | Top Pain | Opener |
|---|-----------|---------|------|----------|---------|----------|--------|
{% for i, lead in enumerate(action_queue) if lead.labels.priority_tier == "A_HOT_FAST_CLOSE" %}
| {{loop.index}} | {{lead.index_key}} | {{lead.lead_id}} | {{lead.index_key.split('-')[1] if '-' in lead.index_key else 'Unknown'}} | {{lead.labels.vertical_tag}} | {{lead.outreach_kit.email_body.split('\n')[0] if lead.outreach_kit.email_body else 'N/A'}} | {{lead.quick_close_thesis[:60]}}... | {{lead.outreach_kit.cold_call_opener[:80]}}... |
{% endfor %}

---

## [WARM] Tier B Nurture Queue
| # | Index Key | Company | City | Contact | Next Step |
|---|-----------|---------|------|---------|-----------|
{% for i, lead in enumerate(action_queue) if lead.labels.priority_tier == "B_WARM_NURTURE" %}
| {{loop.index}} | {{lead.index_key}} | {{lead.lead_id}} | {{lead.index_key.split('-')[1] if '-' in lead.index_key else 'Unknown'}} | Email | {{lead.outreach_kit.email_subject}} |
{% endfor %}

---

## [!] System/Data Gaps to Fix Tomorrow
{% for gap in gaps_to_fix %}
- [ ] {{gap}}
{% endfor %}

---

## [STATS] Quick Stats
- **Total leads**: {{action_queue | length}}
- **Tier A**: {{summary.tier_a_count}}
- **Tier B**: {{summary.tier_b_count}}
- **Tier C**: {{summary.tier_c_count}}