"""
Lead registry — persistent processed-leads store.

Deep module: hides the processed_leads.json file I/O and the
already-processed matching rule behind a simple seam. Both Researcher and
Coordinator depend on it, so the rule lives in one place instead of being
duplicated across modules.
"""
import json
import logging
from pathlib import Path
from typing import Dict, Any, List

logger = logging.getLogger(__name__)


class LeadRegistry:
    """Persistent registry of already-processed leads."""

    def __init__(self, registry_path: str = "leads/processed_leads.json"):
        self.registry_path = Path(registry_path)

    def _load(self) -> List[Dict[str, Any]]:
        try:
            if self.registry_path.exists():
                with open(self.registry_path, 'r') as f:
                    data = json.load(f)
                    return data.get("leads", [])
            return []
        except Exception as e:
            logger.warning(f"Failed to load processed leads registry: {e}")
            return []

    def _save(self, leads: List[Dict[str, Any]]) -> None:
        try:
            with open(self.registry_path, 'w') as f:
                json.dump({"leads": leads}, f, indent=2)
        except Exception as e:
            logger.warning(f"Failed to save processed leads registry: {e}")

    def is_processed(
        self,
        company_number: str = "",
        website: str = "",
        phone: str = "",
    ) -> bool:
        """Return True if a lead matching company_number / website / phone exists."""
        processed = self._load()
        for entry in processed:
            if company_number and entry.get("company_number") and company_number == entry["company_number"]:
                return True
            if website and entry.get("website") and website == entry["website"]:
                return True
            if phone and entry.get("phone") and phone == entry["phone"]:
                return True
        return False

    def mark_processed(self, lead: Dict[str, Any]) -> None:
        """Add a lead to the registry if not already present."""
        processed = self._load()
        entry = {
            "company_number": lead.get("company_number", ""),
            "website": lead.get("website", ""),
            "phone": lead.get("public_phone", ""),
            "company_name": lead.get("company_name", ""),
            "first_seen": lead.get("first_seen", ""),
            "last_seen": lead.get("last_seen", ""),
            "lead_id": lead.get("lead_id", ""),
        }
        existing = any(
            (e.get("company_number") == entry["company_number"] and entry["company_number"])
            or (e.get("website") == entry["website"] and entry["website"])
            for e in processed
        )
        if not existing:
            processed.append(entry)
        self._save(processed)
