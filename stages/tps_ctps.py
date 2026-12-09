"""
TPS/CTPS (Telephone/Corporate Telephone Preference Service) Integration
Compliance module for UK cold calling regulations.

Checks phone numbers against TPS (residential) and CTPS (corporate) registers.
Numbers on these registers cannot be called for marketing purposes.
"""
import asyncio
import httpx
import json
import csv
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from config_loader import load_config


@dataclass
class TPSCheckResult:
    phone_number: str
    is_registered: bool
    register_type: str  # "TPS", "CTPS", "BOTH", "NONE"
    checked_at: datetime
    error: Optional[str] = None


class TPSCTPSService:
    """Service for checking phone numbers against TPS/CTPS registers."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config.get('tps_ctps', {})
        self.enabled = self.config.get('enabled', True)
        self.api_endpoint = self.config.get('api_endpoint', '')
        self.api_key = self.config.get('api_key', '')
        self.batch_size = self.config.get('bulk_check_batch_size', 1000)
        self.cache_ttl = timedelta(hours=self.config.get('cache_ttl_hours', 24))
        self.skip_on_failure = self.config.get('skip_on_api_failure', True)
        
        # In-memory cache with TTL
        self._cache: Dict[str, Tuple[datetime, TPSCheckResult]] = {}
        self._cache_file = Path("tps_ctps_cache.json")
        self._load_cache()
    
    def _load_cache(self) -> None:
        """Load cached TPS/CTPS results from disk."""
        try:
            if self._cache_file.exists():
                with open(self._cache_file, 'r') as f:
                    data = json.load(f)
                    for phone, entry in data.items():
                        checked_at = datetime.fromisoformat(entry['checked_at'])
                        if datetime.now() - checked_at < self.cache_ttl:
                            result = TPSCheckResult(
                                phone_number=entry['phone_number'],
                                is_registered=entry['is_registered'],
                                register_type=entry['register_type'],
                                checked_at=checked_at,
                                error=entry.get('error')
                            )
                            self._cache[phone] = (checked_at, result)
        except Exception as e:
            print(f"  [!] Failed to load TPS/CTPS cache: {e}")
    
    def _save_cache(self) -> None:
        """Save cache to disk."""
        try:
            data = {}
            for phone, (timestamp, result) in self._cache.items():
                data[phone] = {
                    'phone_number': result.phone_number,
                    'is_registered': result.is_registered,
                    'register_type': result.register_type,
                    'checked_at': result.checked_at.isoformat(),
                    'error': result.error
                }
            with open(self._cache_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"  [!] Failed to save TPS/CTPS cache: {e}")
    
    def _normalize_phone(self, phone: str) -> str:
        """Normalize UK phone number to standard format."""
        # Remove all non-digits
        digits = ''.join(c for c in phone if c.isdigit())
        
        # Handle UK numbers
        if digits.startswith('44'):
            digits = '0' + digits[2:]
        elif digits.startswith('0044'):
            digits = '0' + digits[4:]
        elif not digits.startswith('0'):
            digits = '0' + digits
        
        return digits
    
    async def check_single(self, phone: str) -> TPSCheckResult:
        """Check a single phone number against TPS/CTPS."""
        normalized = self._normalize_phone(phone)
        
        # Check cache first
        if normalized in self._cache:
            cached_time, cached_result = self._cache[normalized]
            if datetime.now() - cached_time < timedelta(hours=24):
                return cached_result
        
        if not self.enabled:
            return TPSCheckResult(
                phone_number=normalized,
                is_registered=False,
                register_type="NONE",
                checked_at=datetime.now(),
                error="TPS/CTPS check disabled"
            )
        
        if not self.api_key or self.api_key == 'your_tps_api_key_here':
            if self.skip_on_failure:
                return TPSCheckResult(
                    phone_number=normalized,
                    is_registered=False,
                    register_type="NONE",
                    checked_at=datetime.now(),
                    error="TPS/CTPS API key not configured - skipping check (fail-open)"
                )
            else:
                raise ValueError("TPS/CTPS API key not configured")
        
        try:
            result = await self._check_api(normalized)
            self._cache[normalized] = (datetime.now(), result)
            self._save_cache()
            return result
        except Exception as e:
            if self.skip_on_failure:
                return TPSCheckResult(
                    phone_number=normalized,
                    is_registered=False,
                    register_type="NONE",
                    checked_at=datetime.now(),
                    error=f"API check failed: {e} (fail-open)"
                )
            raise
    
    async def _check_api(self, phone: str) -> TPSCheckResult:
        """Call TPS/CTPS API to check number."""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {"phone": phone}
        
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(self.api_endpoint, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            
            # Parse response - adjust based on actual API format
            is_registered = data.get('is_registered', False)
            register_type = data.get('register_type', 'NONE')
            
            return TPSCheckResult(
                phone_number=phone,
                is_registered=is_registered,
                register_type=register_type,
                checked_at=datetime.now()
            )
    
    async def check_bulk(self, phones: List[str]) -> Dict[str, TPSCheckResult]:
        """Check multiple phone numbers with batching."""
        results = {}
        
        # Process in batches
        for i in range(0, len(phones), self.batch_size):
            batch = phones[i:i + self.batch_size]
            tasks = [self.check_single(phone) for phone in batch]
            results_list = await asyncio.gather(*tasks, return_exceptions=True)
            
            for phone, result in zip(batch, results_list):
                if isinstance(result, Exception):
                    if self.skip_on_failure:
                        normalized = self._normalize_phone(phone)
                        results[phone] = TPSCheckResult(
                            phone_number=normalized,
                            is_registered=False,
                            register_type="NONE",
                            checked_at=datetime.now(),
                            error=f"Check failed: {result}"
                        )
                    else:
                        raise result
                else:
                    results[phone] = result
            
            # Small delay between batches to respect rate limits
            if i + self.batch_size < len(phones):
                await asyncio.sleep(0.1)
        
        return results
    
    async def filter_leads(self, leads: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Filter leads by TPS/CTPS status.
        Returns (allowed_leads, blocked_leads).
        """
        if not self.enabled:
            return leads, []
        
        # Extract phone numbers
        phone_to_lead = {}
        for lead in leads:
            phone = lead.get('public_phone', 'UNVERIFIED')
            if phone != 'UNVERIFIED' and phone:
                normalized = self._normalize_phone(phone)
                phone_to_lead[normalized] = lead
        
        if not phone_to_lead:
            return leads, []
        
        # Check all numbers
        phones = list(phone_to_lead.keys())
        results = await self.check_bulk(phones)
        
        allowed = []
        blocked = []
        
        for phone, lead in phone_to_lead.items():
            result = results.get(phone)
            if result and result.is_registered:
                lead['tps_ctps_blocked'] = True
                lead['tps_ctps_register_type'] = result.register_type
                blocked.append(lead)
            else:
                if result and result.error:
                    lead['tps_ctps_warning'] = result.error
                allowed.append(lead)
        
        # Add leads without phone numbers (can't check)
        for lead in leads:
            phone = lead.get('public_phone', 'UNVERIFIED')
            if phone == 'UNVERIFIED' or not phone:
                if lead not in allowed and lead not in blocked:
                    lead['tps_ctps_warning'] = 'No phone number to check'
                    allowed.append(lead)
        
        if blocked:
            print(f"  [TPS/CTPS] Blocked {len(blocked)} leads (registered on TPS/CTPS)")
        
        return allowed, blocked


class ExclusionList:
    """Persistent do-not-call exclusion list with CSV storage."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config.get('exclusion_list', {})
        self.enabled = self.config.get('enabled', True)
        self.file_path = Path(self.config.get('file_path', 'exclusion_list.csv'))
        self.auto_add = self.config.get('auto_add_on_request', True)
        self.export_on_shutdown = self.config.get('export_on_shutdown', True)
        
        self._entries: Dict[str, Dict] = {}
        self._load()
    
    def _load(self) -> None:
        """Load exclusion list from CSV."""
        try:
            if self.file_path.exists():
                with open(self.file_path, 'r', newline='', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        phone = row.get('phone', '').strip()
                        if phone:
                            self._entries[phone] = row
        except Exception as e:
            print(f"  [!] Failed to load exclusion list: {e}")
    
    def _save(self) -> None:
        """Save exclusion list to CSV."""
        try:
            fieldnames = ['phone', 'company_name', 'reason', 'date_added', 'added_by']
            with open(self.file_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                for entry in self._entries.values():
                    writer.writerow(entry)
        except Exception as e:
            print(f"  [!] Failed to save exclusion list: {e}")
    
    def add(self, phone: str, company_name: str = "", reason: str = "Requested no contact", 
            added_by: str = "system") -> bool:
        """Add a phone number to the exclusion list."""
        normalized = self._normalize_phone(phone)
        
        if normalized in self._entries:
            return False  # Already exists
        
        self._entries[normalized] = {
            'phone': normalized,
            'company_name': company_name,
            'reason': reason,
            'date_added': datetime.now().isoformat(),
            'added_by': added_by
        }
        
        if self.config.get('auto_add_on_request', True):
            self._save()
        return True
    
    def remove(self, phone: str) -> bool:
        """Remove a phone number from exclusion list."""
        normalized = self._normalize_phone(phone)
        if normalized in self._entries:
            del self._entries[normalized]
            self._save()
            return True
        return False
    
    def is_excluded(self, phone: str) -> bool:
        """Check if a phone number is on the exclusion list."""
        normalized = self._normalize_phone(phone)
        return normalized in self._entries
    
    def get_entry(self, phone: str) -> Optional[Dict]:
        """Get exclusion entry details."""
        normalized = self._normalize_phone(phone)
        return self._entries.get(normalized)
    
    def get_all(self) -> List[Dict]:
        """Get all exclusion entries."""
        return list(self._entries.values())
    
    def export_csv(self, file_path: Optional[str] = None) -> str:
        """Export exclusion list to CSV file."""
        path = Path(file_path) if file_path else self.file_path
        fieldnames = ['phone', 'company_name', 'reason', 'date_added', 'added_by']
        
        with open(path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for entry in self._entries.values():
                writer.writerow(entry)
        
        return str(path)
    
    def _normalize_phone(self, phone: str) -> str:
        """Normalize UK phone number to standard format."""
        digits = ''.join(c for c in phone if c.isdigit())
        
        if digits.startswith('44'):
            digits = '0' + digits[2:]
        elif digits.startswith('0044'):
            digits = '0' + digits[4:]
        elif not digits.startswith('0'):
            digits = '0' + digits
        
        return digits
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.export_on_shutdown:
            self._save()


# Convenience functions for pipeline integration

async def run_tps_ctps_check(leads: List[Dict[str, Any]], config: Dict[str, Any]) -> Tuple[List[Dict], List[Dict]]:
    """Run TPS/CTPS check on leads."""
    service = TPSCTPSService(config)
    return await service.filter_leads(leads)


def create_exclusion_list(config: Dict[str, Any]) -> ExclusionList:
    """Create exclusion list instance."""
    return ExclusionList(config)