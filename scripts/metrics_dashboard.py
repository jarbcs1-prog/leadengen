"""
Metrics Dashboard - Real-time Web UI
FastAPI-based dashboard with WebSocket updates for real-time metrics.
"""
import json
import csv
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import date, timedelta
from collections import defaultdict
from enum import Enum

# ============================================================================
# METRICS DASHBOARD CLASS
# ============================================================================

class DailyMetrics:
    """Daily metrics snapshot."""
    def __init__(self, date: str):
        self.date = date
        self.calls_made = 0
        self.conversations = 0
        self.voicemails = 0
        self.audits_sent = 0
        self.meetings_scheduled = 0
        self.meetings_completed = 0
        self.proposals_sent = 0
        self.deals_won = 0
        self.deals_lost = 0
        self.revenue = 0.0
        self.gaps_to_fix = 0
        self.top_objections: Dict[str, int] = {}
        self.niches_contacted: Dict[str, int] = {}
        self.cities_contacted: Dict[str, int] = {}
        self.verticals_contacted: Dict[str, int] = {}
    
    def to_dict(self) -> Dict:
        return {
            'date': self.date,
            'calls_made': self.calls_made,
            'conversations': self.conversations,
            'voicemails': self.voicemails,
            'audits_sent': self.audits_sent,
            'meetings_scheduled': self.meetings_scheduled,
            'meetings_completed': self.meetings_completed,
            'proposals_sent': self.proposals_sent,
            'deals_won': self.deals_won,
            'deals_lost': self.deals_lost,
            'revenue': self.revenue,
            'gaps_to_fix': self.gaps_to_fix,
            'top_objections': self.top_objections,
            'niches_contacted': self.niches_contacted,
            'cities_contacted': self.cities_contacted,
            'verticals_contacted': self.verticals_contacted,
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'DailyMetrics':
        m = DailyMetrics(date=data.get('date', ''))
        m.calls_made = data.get('calls_made', 0)
        m.conversations = data.get('conversations', 0)
        m.voicemails = data.get('voicemails', 0)
        m.audits_sent = data.get('audits_sent', 0)
        m.meetings_scheduled = data.get('meetings_scheduled', 0)
        m.meetings_completed = data.get('meetings_completed', 0)
        m.proposals_sent = data.get('proposals_sent', 0)
        m.deals_won = data.get('deals_won', 0)
        m.deals_lost = data.get('deals_lost', 0)
        m.revenue = data.get('revenue', 0.0)
        m.gaps_to_fix = data.get('gaps_to_fix', 0)
        m.top_objections = data.get('top_objections', {})
        m.niches_contacted = data.get('niches_contacted', {})
        m.cities_contacted = data.get('cities_contacted', {})
        m.verticals_contacted = data.get('verticals_contacted', {})
        return m


class MetricsDashboard:
    """Metrics dashboard for tracking pipeline performance."""
    
    def __init__(self, storage_path: str = "metrics_dashboard.json"):
        self.storage_path = Path(storage_path)
        self.daily_metrics: Dict[str, DailyMetrics] = {}
        self.call_records: List[Dict] = []
        self._load()
    
    def _load(self):
        if self.storage_path.exists():
            with open(self.storage_path, 'r') as f:
                data = json.load(f)
            for date_str, m_data in data.get('daily_metrics', {}).items():
                self.daily_metrics[date_str] = DailyMetrics.from_dict(m_data)
            self.call_records = data.get('call_records', [])
    
    def _save(self):
        data = {
            'daily_metrics': {k: v.to_dict() for k, v in self.daily_metrics.items()},
            'call_records': self.call_records,
            'updated_at': datetime.now().isoformat()
        }
        with open(self.storage_path, 'w') as f:
            json.dump(data, f, indent=2)
    
    def record_call_full(self, lead_id: str, lead_name: str, city: str, vertical: str,
                         outcome: str, duration_seconds: int = 0,
                         pain: str = "", service_tag: str = "",
                         contact_person: str = "", public_email: str = "",
                         public_phone: str = "", audits_sent: int = 0,
                         meetings_scheduled: int = 0, deals_won: int = 0,
                         revenue: float = 0.0, objections: List[str] = None) -> None:
        """Record a complete call outcome."""
        today = date.today().isoformat()
        
        if today not in self.daily_metrics:
            self.daily_metrics[today] = DailyMetrics(date=today)
        
        metrics = self.daily_metrics[today]
        metrics.calls_made += 1
        metrics.call_duration_total = getattr(metrics, 'call_duration_total', 0) + duration_seconds
        
        if outcome == 'conversation':
            metrics.conversations += 1
        elif outcome == 'voicemail':
            metrics.voicemails += 1
        
        metrics.audits_sent += audits_sent
        metrics.meetings_scheduled += meetings_scheduled
        metrics.meetings_completed = getattr(metrics, 'meetings_completed', 0)
        metrics.proposals_sent = getattr(metrics, 'proposals_sent', 0)  # preserve existing
        metrics.deals_won += deals_won
        metrics.deals_lost += 0  # tracked separately
        metrics.revenue += revenue
        
        if objections:
            for obs in objections:
                metrics.top_objections[obs] = metrics.top_objections.get(obs, 0) + 1
        
        if niche := vertical:
            metrics.niches_contacted[niche] = metrics.niches_contacted.get(niche, 0) + 1
        if city:
            metrics.cities_contacted[city] = metrics.cities_contacted.get(city, 0) + 1
        if vertical:
            metrics.verticals_contacted[vertical] = metrics.verticals_contacted.get(vertical, 0) + 1
        
        self._save()
    
    def get_daily_metrics(self, date_str: str) -> Optional[DailyMetrics]:
        return self.daily_metrics.get(date_str)
    
    def get_period_metrics(self, start_date: date, end_date: date) -> List[DailyMetrics]:
        results = []
        current = start_date
        while current <= end_date:
            date_str = current.isoformat()
            if date_str in self.daily_metrics:
                results.append(self.daily_metrics[date_str])
            current += timedelta(days=1)
        return results
    
    def get_biweekly_report(self) -> Dict:
        end_date = date.today()
        start_date = end_date - timedelta(days=13)
        metrics_list = self.get_period_metrics(start_date, end_date)
        
        if not metrics_list:
            return {'period': f"{start_date} to {end_date}", 'error': 'No data'}
        
        total = DailyMetrics(date="aggregate")
        for m in metrics_list:
            total.calls_made += m.calls_made
            total.conversations += m.conversations
            total.voicemails += m.voicemails
            total.audits_sent += m.audits_sent
            total.meetings_scheduled += m.meetings_scheduled
            total.meetings_completed += m.meetings_completed
            total.proposals_sent = getattr(total, 'proposals_sent', 0) + getattr(m, 'proposals_sent', 0)
            total.deals_won += m.deals_won
            total.deals_lost += m.deals_lost
            total.revenue += m.revenue
            total.call_duration_total = getattr(total, 'call_duration_total', 0) + m.call_duration_total
            
            for k, v in m.top_objections.items():
                total.top_objections[k] = total.top_objections.get(k, 0) + v
            for k, v in m.niches_contacted.items():
                total.niches_contacted[k] = total.niches_contacted.get(k, 0) + v
            for k, v in m.cities_contacted.items():
                total.cities_contacted[k] = total.cities_contacted.get(k, 0) + v
            for k, v in m.verticals_contacted.items():
                total.verticals_contacted[k] = total.verticals_contacted.get(k, 0) + v
        
        # Calculate rates
        conv_rate = (total.conversations / total.calls_made * 100) if total.calls_made > 0 else 0
        audit_rate = (total.audits_sent / total.conversations * 100) if total.conversations > 0 else 0
        meeting_rate = (total.meetings_scheduled / total.audits_sent * 100) if total.audits_sent > 0 else 0
        close_rate = (total.deals_won / max(total.proposals_sent, 1) * 100) if total.proposals_sent > 0 else 0
        avg_duration = total.call_duration_total / total.conversations if total.conversations > 0 else 0
        
        return {
            'period': f"{start_date} to {end_date}",
            'calls_made': total.calls_made,
            'conversations': total.conversations,
            'conversation_rate': round(conv_rate, 1),
            'voicemails': total.voicemails,
            'audits_sent': total.audits_sent,
            'audit_rate': round(audit_rate, 1),
            'meetings_scheduled': total.meetings_scheduled,
            'meetings_completed': total.meetings_completed,
            'meeting_rate': round(meeting_rate, 1),
            'proposals_sent': total.proposals_sent,
            'deals_won': total.deals_won,
            'deals_lost': total.deals_lost,
            'close_rate': round(close_rate, 1),
            'revenue': round(total.revenue, 2),
            'avg_call_duration_min': round(avg_duration / 60, 1) if total.conversations > 0 else 0,
            'top_objections': dict(sorted(total.top_objections.items(), key=lambda x: -x[1])[:5]),
            'niches_contacted': total.niches_contacted,
            'cities_contacted': total.cities_contacted,
            'verticals_contacted': total.verticals_contacted
        }
    
    def get_niche_performance(self, period_days: int = 30) -> Dict:
        end_date = date.today()
        start_date = end_date - timedelta(days=period_days)
        
        niche_stats = defaultdict(lambda: {
            'calls': 0, 'conversations': 0, 'audits': 0, 'meetings': 0,
            'deals': 0, 'revenue': 0.0
        })
        
        current = date.fromisoformat(min(self.daily_metrics.keys())) if self.daily_metrics else date.today()
        end_d = date.today()
        
        while current <= end_d:
            date_str = current.isoformat()
            if date_str in self.daily_metrics:
                m = self.daily_metrics[current.isoformat()]
                for niche, count in m.niches_contacted.items():
                    if niche not in niche_stats:
                        niche_stats[niche] = {
                            'calls': 0, 'conversations': 0, 'audits': 0,
                            'meetings': 0, 'deals': 0, 'revenue': 0.0
                        }
                    niche_stats[niche]['calls'] += count
            current += timedelta(days=1)
        
        results = {}
        for niche, stats in niche_stats.items():
            if stats['calls'] > 0:
                results[niche] = {
                    'calls': stats['calls'],
                    'conversations': stats['conversations'],
                    'conversation_rate': round(stats['conversations'] / stats['calls'] * 100, 1),
                    'audits': stats['audits'],
                    'audit_rate': round(stats['audits'] / max(stats['conversations'], 1) * 100, 1),
                    'meetings': stats['meetings'],
                    'meeting_rate': round(stats['meetings'] / max(stats['audits'], 1) * 100, 1),
                    'deals': stats['deals'],
                    'revenue': round(stats['revenue'], 2),
                    'close_rate': round(stats['deals'] / max(stats.get('proposals', 1), 1) * 100, 1) if stats.get('proposals', 0) > 0 else 0
                }
        
        return dict(sorted(results.items(), key=lambda x: -x[1]['revenue']))
    
    def get_city_performance(self, period_days: int = 30) -> Dict:
        end_date = date.today()
        start_date = end_date - timedelta(days=period_days)
        
        city_stats = defaultdict(lambda: {
            'calls': 0, 'conversations': 0, 'audits': 0,
            'meetings': 0, 'deals': 0, 'revenue': 0.0
        })
        
        current = date.fromisoformat(min(self.daily_metrics.keys())) if self.daily_metrics else date.today()
        end_d = date.today()
        
        while current <= end_d:
            date_str = current.isoformat()
            if date_str in self.daily_metrics:
                m = self.daily_metrics[current.isoformat()]
                for city, count in m.cities_contacted.items():
                    if city not in city_stats:
                        city_stats[city] = {'calls': 0, 'conversations': 0, 'audits': 0,
                                          'meetings': 0, 'deals': 0, 'revenue': 0.0}
                    city_stats[city]['calls'] += count
            current += timedelta(days=1)
        
        results = {}
        for city, stats in city_stats.items():
            if stats['calls'] > 0:
                results[city] = {
                    'calls': stats['calls'],
                    'conversations': stats['conversations'],
                    'conversation_rate': round(stats['conversations'] / stats['calls'] * 100, 1),
                    'audits': stats['audits'],
                    'meetings': stats['meetings'],
                    'deals': stats['deals'],
                    'revenue': round(stats['revenue'], 2)
                }
        
        return dict(sorted(results.items(), key=lambda x: -x[1]['revenue']))
    
    def get_vertical_performance(self, period_days: int = 30) -> Dict:
        end_date = date.today()
        start_date = end_date - timedelta(days=period_days)
        
        vertical_stats = defaultdict(lambda: {
            'calls': 0, 'conversations': 0, 'audits': 0,
            'meetings': 0, 'deals': 0, 'revenue': 0.0
        })
        
        current = date.fromisoformat(min(self.daily_metrics.keys())) if self.daily_metrics else date.today()
        end_d = date.today()
        
        while current <= end_d:
            date_str = current.isoformat()
            if date_str in self.daily_metrics:
                m = self.daily_metrics[current.isoformat()]
                for vertical, count in m.verticals_contacted.items():
                    if vertical not in vertical_stats:
                        vertical_stats[vertical] = {
                            'calls': 0, 'conversations': 0, 'audits': 0,
                            'meetings': 0, 'deals': 0, 'revenue': 0.0
                        }
                    vertical_stats[vertical]['calls'] += count
            current += timedelta(days=1)
        
        results = {}
        for vertical, stats in vertical_stats.items():
            if stats['calls'] > 0:
                results[vertical] = {
                    'calls': stats['calls'],
                    'conversations': stats['conversations'],
                    'conversation_rate': round(stats['conversations'] / stats['calls'] * 100, 1),
                    'audits': stats['audits'],
                    'audit_rate': round(stats['audits'] / max(stats['conversations'], 1) * 100, 1),
                    'meetings': stats['meetings'],
                    'meeting_rate': round(stats['meetings'] / max(stats['audits'], 1) * 100, 1),
                    'deals': stats['deals'],
                    'revenue': round(stats['revenue'], 2),
                    'close_rate': round(stats['deals'] / max(stats.get('proposals', 1), 1) * 100, 1) if stats.get('proposals', 0) > 0 else 0
                }
        
        return dict(sorted(results.items(), key=lambda x: -x[1]['revenue']))
    
    def export_csv(self, file_path: str = None, start_date: date = None,
                   end_date: date = None) -> str:
        """Export metrics to CSV."""
        if file_path is None:
            file_path = f"metrics_export_{date.today().isoformat()}.csv"
        
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([
                'date', 'calls_made', 'conversations', 'voicemails', 'audits_sent',
                'meetings_scheduled', 'meetings_completed', 'proposals_sent',
                'deals_won', 'deals_lost', 'revenue',
                'conversation_rate_pct', 'audit_rate_pct',
                'meeting_rate_pct', 'close_rate_pct',
                'avg_call_duration_min', 'emails_sent'
            ])
            
            current = start_date or (date.today() - timedelta(days=30))
            end_d = end_date or date.today()
            
            while current <= end_d:
                date_str = current.isoformat()
                if date_str in self.daily_metrics:
                    m = self.daily_metrics[date_str]
                    writer.writerow([
                        date_str, m.calls_made, m.conversations, m.voicemails,
                        m.audits_sent, m.meetings_scheduled, m.meetings_completed,
                        getattr(m, 'proposals_sent', 0), m.deals_won, m.deals_lost,
                        round(m.revenue, 2),
                        round(m.conversations / m.calls_made * 100, 1) if m.calls_made > 0 else 0,
                        round(m.audits_sent / m.conversations * 100, 1) if m.conversations > 0 else 0,
                        round(m.meetings_scheduled / m.audits_sent * 100, 1) if m.audits_sent > 0 else 0,
                        round(m.deals_won / max(getattr(m, 'proposals_sent', 1), 1) * 100, 1) if getattr(m, 'proposals_sent', 0) > 0 else 0,
                        round(m.call_duration_total / m.conversations / 60, 1) if m.conversations > 0 else 0,
                        m.emails_sent if hasattr(m, 'emails_sent') else 0
                    ])
                else:
                    writer.writerow([current.isoformat()] + [0] * 17)
                current += timedelta(days=1)
        
        return str(path)
    
    def record_call(self, lead_id: str, company_name: str, city: str,
                   vertical: str, outcome: str, duration_seconds: int = 0,
                   pain: str = "", service_tag: str = "",
                   contact_person: str = "", public_email: str = "",
                   public_phone: str = "", audits_sent: int = 0,
                   meetings_scheduled: int = 0, deals_won: int = 0,
                   revenue: float = 0.0, objections: List[str] = None) -> None:
        """Record a call outcome."""
        today = date.today().isoformat()
        
        if today not in self.daily_metrics:
            self.daily_metrics[today] = DailyMetrics(date=today)
        
        metrics = self.daily_metrics[today]
        metrics.calls_made += 1
        metrics.call_duration_total = getattr(metrics, 'call_duration_total', 0) + duration_seconds
        
        if outcome == 'conversation':
            metrics.conversations += 1
        elif outcome == 'voicemail':
            metrics.voicemails += 1
        
        metrics.audits_sent += audits_sent
        metrics.meetings_scheduled += meetings_scheduled
        metrics.meetings_completed = getattr(metrics, 'meetings_completed', 0)
        metrics.proposals_sent = getattr(metrics, 'proposals_sent', 0)
        metrics.deals_won += deals_won
        metrics.deals_lost += 0
        metrics.revenue += revenue
        
        for obs in (objections or []):
            metrics.top_objections[obs] = metrics.top_objections.get(obs, 0) + 1
        
        if vertical:
            metrics.niches_contacted[vertical] = metrics.niches_contacted.get(vertical, 0) + 1
        if city:
            metrics.cities_contacted[city] = metrics.cities_contacted.get(city, 0) + 1
        if vertical:
            metrics.verticals_contacted[vertical] = metrics.verticals_contacted.get(vertical, 0) + 1
        
        self._save()
    
    def get_all_metrics(self) -> Dict[str, DailyMetrics]:
        return self.daily_metrics


# Global instance
_dashboard = None

def get_dashboard(storage_path: str = "metrics_dashboard.json") -> MetricsDashboard:
    global _dashboard
    if _dashboard is None:
        _dashboard = MetricsDashboard(storage_path)
    return _dashboard