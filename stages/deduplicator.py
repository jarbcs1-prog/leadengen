"""
Lead deduplicator — merge duplicate leads into one.

Deep module: hides the dedup rule (company_number > website > fuzzy name)
behind a simple seam. Researcher and Coordinator both use it, so the rule
lives in one place instead of being duplicated across modules.
"""
from difflib import SequenceMatcher
from typing import Dict, Any, List


class Deduplicator:
    """Deduplicate leads using company_number, then website, then fuzzy name.

    On collision, keeps the lead with the higher priority tier.
    """

    def __init__(self, threshold: float = 0.85):
        self.threshold = threshold

    def fuzzy_match(self, a: str, b: str) -> float:
        """Fuzzy string match ratio (0..1)."""
        return SequenceMatcher(None, a.lower(), b.lower()).ratio()

    def deduplicate(self, leads: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Return unique leads, preferring higher priority tier on collision."""
        unique: List[Dict[str, Any]] = []
        seen: List[Dict[str, Any]] = []

        for lead in leads:
            company = lead.get('company_name', '')
            website = lead.get('website', '')
            company_number = lead.get('company_number', '')

            is_dup = False
            for seen_lead in seen:
                seen_company = seen_lead.get('company_name', '')
                seen_website = seen_lead.get('website', '')
                seen_company_number = seen_lead.get('company_number', '')

                company_number_match = (
                    company_number and seen_company_number
                    and company_number == seen_company_number
                )
                website_match = (
                    website and seen_website and website == seen_website
                )
                name_match = 0.0
                if not company_number and not seen_company_number:
                    if company and seen_company and len(company) > 3 and len(seen_company) > 3:
                        name_match = self.fuzzy_match(company, seen_company)

                if company_number_match:
                    is_dup = True
                elif website_match:
                    is_dup = True
                elif (
                    name_match > self.threshold
                    and not company_number
                    and not seen_company_number
                ):
                    is_dup = True

                if is_dup:
                    lead_tier = lead.get('labels', {}).get('priority_tier', '')
                    seen_tier = seen_lead.get('labels', {}).get('priority_tier', '')
                    if lead_tier == 'A_HOT_FAST_CLOSE' and seen_tier != 'A_HOT_FAST_CLOSE':
                        seen.remove(seen_lead)
                        seen.append(lead)
                    break

            if not is_dup:
                seen.append(lead)

        return seen
