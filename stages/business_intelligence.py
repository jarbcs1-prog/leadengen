"""
Business Intelligence & Analytics Module
Provides business intelligence, performance tracking and ROI analysis for the lead pipeline.
"""
import json
from pathlib import Path
from datetime import date, datetime, timedelta
from typing import Dict, List, Any

from config_loader import load_config


class BusinessIntelligence:
    """Business intelligence and analytics engine for lead pipeline performance."""
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or load_config()
        self.output_dir = Path("analytics")
        self.output_dir.mkdir(exist_ok=True)
        
    def analyze_pipeline_performance(self, scout_output: Dict, researcher_output: Dict, 
                                     profiler_output: Dict, coordinator_output: Dict) -> Dict:
        """Analyze pipeline performance across all stages."""
        metrics = {
            "run_date": datetime.now().isoformat(),
            "scout": self._analyze_scout(scout_output),
            "researcher": self._analyze_researcher(researcher_output),
            "profiler": self._analyze_profiler(profiler_output),
            "coordinator": self._analyze_coordinator(coordinator_output),
            "overall_conversion_rate": self._calculate_conversion_rate(scout_output, coordinator_output),
            "overall_cost_per_lead": self._calculate_cost_per_lead(scout_output, coordinator_output),
            "top_verticals": self._analyze_vertical_performance(profiler_output),
            "top_cities": self._analyze_city_performance(profiler_output),
            "recommendations": []
        }
        
        # Generate recommendations
        metrics["recommendations"] = self._generate_recommendations(metrics)
        
        return metrics
    
    def _analyze_scout(self, scout_output: Dict) -> Dict:
        """Analyze Scout stage performance."""
        signals = scout_output.get("signals", [])
        verticals = {}
        cities = {}
        service_angles = {}
        service_angles = {}
        
        for signal in signals:
            city = signal.get("city_or_area", "unknown")
            vertical = signal.get("vertical", "unknown")
            service_angles_list = signal.get("likely_service_angles", [])
            
            verticals[vertical] = verticals.get(vertical, 0) + 1
            cities[city] = cities.get(city, 0) + 1
            
            for angle in service_angles:
                service_angles[angle] = service_angles.get(angle, 0) + 1
        
        return {
            "total_signals": len(signals),
            "by_city": dict(sorted(cities.items(), key=lambda x: -x[1])[:10]),
            "by_vertical": dict(sorted(verticals.items(), key=lambda x: -x[1])[:10]),
            "by_service_angle": dict(sorted(service_angles.items(), key=lambda x: -x[1])[:10]),
            "signals": signals[:5]  # Sample for review
        }
    
    def _analyze_researcher(self, researcher_output: Dict) -> Dict:
        """Analyze Researcher stage performance."""
        leads = researcher_output.get("researched_leads", [])
        
        websites_found = sum(1 for l in leads if l.get("website") and l.get("website") != "UNVERIFIED")
        phones_found = sum(1 for l in leads if l.get("public_phone") and l.get("public_phone") != "UNVERIFIED")
        emails_found = sum(1 for l in leads if l.get("public_email") and l.get("public_email") != "UNVERIFIED")
        contacts_found = sum(1 for l in leads if l.get("contact_person") and l.get("contact_person") != "UNVERIFIED")
        
        return {
            "leads_enriched": len(leads),
            "websites_found": websites_found,
            "phones_found": phones_found,
            "emails_found": emails_found,
            "contacts_found": contacts_found,
            "contact_completion_rate": round((contacts_found / max(len(leads), 1)) * 100, 1) if leads else 0
        }
    
    def _analyze_profiler(self, profiler_output: Dict) -> Dict:
        """Analyze Profiler stage performance."""
        leads = profiler_output.get("profiled_leads", [])
        
        tiers = {}
        verticals = {}
        service_tags = {}
        cities = {}
        
        for lead in leads:
            labels = lead.get("labels", {})
            tier = labels.get("priority_tier", "unknown")
            vertical = labels.get("vertical_tag", "unknown")
            service = labels.get("primary_service_tag", "unknown")
            city = lead.get("city", "unknown")
            
            tiers[tier] = tiers.get(tier, 0) + 1
            verticals[vertical] = verticals.get(vertical, 0) + 1
            service_tags[service] = service_tags.get(service, 0) + 1
            cities[city] = cities.get(city, 0) + 1
        
        return {
            "leads_profiled": len(leads),
            "by_priority": tiers,
            "by_vertical": verticals,
            "by_service": service_tags,
            "by_city": cities,
            "hot_leads": tiers.get("A_HOT_FAST_CLOSE", 0)
        }
    
    def _analyze_coordinator(self, coordinator_output: Dict) -> Dict:
        """Analyze Coordinator stage performance."""
        leads = coordinator_output.get("action_queue", [])
        
        return {
            "leads_finalized": len(leads),
            "tier_distribution": {tier: sum(1 for l in leads if l.get("labels", {}).get("priority_tier") == tier) for tier in ["A_HOT_FAST_CLOSE", "B_WARM_NURTURE", "C_LOW_FIT_SKIP"]},
            "deduplication_rate": "N/A"  # pre-dedup input count not stored in archive
        }
    
    def _calculate_conversion_rate(self, scout_output: Dict, coordinator_output: Dict) -> float:
        """Calculate overall pipeline conversion rate."""
        signals_found = len(scout_output.get("signals", []))
        leads_verified = len(coordinator_output.get("action_queue", []))
        
        if signals_found == 0:
            return 0.0
        
        return round((leads_verified / signals_found) * 100, 1)
    
    def _calculate_cost_per_lead(self, scout_output: Dict, coordinator_output: Dict) -> float:
        """Calculate cost per lead based on estimated costs."""
        # Placeholder - in production this would use actual cost data
        signals_found = len(scout_output.get("signals", []))
        leads_verified = len(coordinator_output.get("action_queue", []))
        
        if signals_found == 0:
            return 0.0
        
        # Estimate: $0.50 per search, $0.10 per research, $0.05 per profile
        estimated_cost = signals_found * 0.05 + leads_verified * 0.10
        return round(estimated_cost / max(leads_verified, 1), 2)
    
    def _analyze_vertical_performance(self, profiler_output: Dict) -> Dict:
        """Analyze performance by vertical."""
        leads = profiler_output.get("profiled_leads", [])
        vertical_stats = {}
        
        for lead in leads:
            vertical = lead.get("labels", {}).get("vertical_tag", "unknown")
            tier = lead.get("labels", {}).get("priority_tier", "unknown")
            
            if vertical not in vertical_stats:
                vertical_stats[vertical] = {"calls": 0, "tier_a": 0, "tier_b": 0, "tier_c": 0}
            
            vertical_stats[vertical]["calls"] += 1
            if tier == "A_HOT_FAST_CLOSE":
                vertical_stats[vertical]["tier_a"] += 1
            elif tier == "B_WARM_NURTURE":
                vertical_stats[vertical]["tier_b"] += 1
            elif tier == "C_LOW_FIT_SKIP":
                vertical_stats[vertical]["tier_c"] += 1
        
        # Calculate conversion rates
        for vertical, stats in vertical_stats.items():
            if stats["calls"] > 0:
                stats["tier_a_rate"] = round(stats["tier_a"] / stats["calls"] * 100, 1)
        
        return dict(sorted(vertical_stats.items(), key=lambda x: -x[1]["calls"]))
    
    def _analyze_city_performance(self, profiler_output: Dict) -> Dict:
        """Analyze performance by city."""
        leads = profiler_output.get("profiled_leads", [])
        city_stats = {}
        
        for lead in leads:
            city = lead.get("city", "unknown")
            labels = lead.get("labels", {})
            tier = labels.get("priority_tier", "unknown")
            
            if city not in city_stats:
                city_stats[city] = {"calls": 0, "tier_a": 0, "tier_b": 0, "tier_c": 0}
            
            city_stats[city]["calls"] += 1
            if tier == "A_HOT_FAST_CLOSE":
                city_stats[city]["tier_a"] += 1
            elif tier == "B_WARM_NURTURE":
                city_stats[city]["tier_b"] += 1
            elif tier == "C_LOW_FIT_SKIP":
                city_stats[city]["tier_c"] += 1
        
        return dict(sorted(city_stats.items(), key=lambda x: -x[1]["calls"]))
    
    def _generate_recommendations(self, summary: Dict) -> List[str]:
        """Generate recommendations based on pipeline performance."""
        recommendations = []
        
        # Scout recommendations
        signals_found = summary["scout"]["total_signals"]
        if signals_found < 10:
            recommendations.append("Increase search volume - current signal count is low. Consider expanding search queries or cities.")
        
        # Researcher recommendations
        researcher = summary.get("researcher", {})
        contact_rate = researcher.get("contact_completion_rate", 0)
        if contact_rate < 50:
            recommendations.append(f"Contact enrichment rate is low ({contact_rate}%). Consider improving contact enrichment process.")
        
        # Profiler recommendations
        profiler = summary.get("profiler", {})
        tier_a_rate = profiler.get("by_priority", {}).get("A_HOT_FAST_CLOSE", 0)
        tier_a_rate = round(tier_a_rate / max(profiler.get("leads_profiled", 0), 1) * 100, 1)
        if tier_a_rate < 30:
            recommendations.append(f"Tier A conversion rate is low ({tier_a_rate}%). Review profiling criteria and search criteria.")
        
        # Coordinator recommendations
        coordinator = summary.get("coordinator", {})
        dedup_rate = coordinator.get("deduplication_rate", "0%")
        try:
            dedup_value = float(dedup_rate.replace("%", "")) if "%" in dedup_rate else 0.0
        except (ValueError, AttributeError):
            dedup_value = 0.0
        if "85%" in dedup_rate or dedup_value > 30:
            recommendations.append(f"High deduplication rate ({dedup_rate}). Review deduplication logic to avoid losing valid leads.")
        
        # Overall recommendations
        overall_conversion = summary.get("overall_conversion_rate", 0)
        if overall_conversion < 10:
            recommendations.append(f"Overall conversion rate is low ({overall_conversion}%). Focus on improving signal quality and lead qualification.")
        elif overall_conversion > 50:
            recommendations.append("Excellent conversion rate! Consider scaling up search volume.")
        
        return recommendations
    
    def generate_report(self, run_date: str = None) -> Dict:
        """Generate a complete daily pipeline report."""
        run_date = run_date or datetime.now().strftime("%Y-%m-%d")
        
        # Load stage outputs
        outputs_dir = Path("outputs")
        scout_file = outputs_dir / f"{run_date}_scout.json"
        researcher_file = outputs_dir / f"{run_date}_researcher.json"
        profiler_file = outputs_dir / f"{run_date}_profiler.json"
        coordinator_file = outputs_dir / f"{run_date}_archive.json"
        
        scout_output = {}
        researcher_output = {}
        profiler_output = {}
        coordinator_output = {}
        
        for filepath, var_name in [(scout_file, "scout_output"), (researcher_file, "researcher_output"), 
                                   (profiler_file, "profiler_output"), (coordinator_file, "coordinator_output")]:
            if Path(filepath).exists():
                with open(filepath) as f:
                    data = json.load(f)
                    if var_name == "scout_output":
                        scout_output = data
                    elif var_name == "researcher_output":
                        researcher_output = data
                    elif var_name == "profiler_output":
                        profiler_output = data
                    elif var_name == "coordinator_output":
                        coordinator_output = data
        
        # Run analysis
        report = self.analyze_pipeline_performance(scout_output, researcher_output, profiler_output, coordinator_output)
        report["run_date"] = run_date
        
        # Save report
        report_file = self.output_dir / f"daily_report_{run_date}.json"
        with open(report_file, "w") as f:
            json.dump(report, f, indent=2)
        
        return report
    
    def generate_weekly_report(self, start_date: date = None) -> Dict:
        """Generate weekly performance report."""
        end_date = date.today()
        if start_date is None:
            start_date = end_date - timedelta(days=7)
        
        # Collect data from all daily reports
        outputs_dir = Path("outputs")
        all_reports = []
        
        current = start_date
        while current <= end_date:
            date_str = current.isoformat()
            report_file = outputs_dir / f"{date_str}_archive.json"
            if report_file.exists():
                with open(report_file) as f:
                    data = json.load(f)
                    all_reports.append(data)
            current += timedelta(days=1)
        
        # Aggregate metrics
        total_signals = sum(r.get("summary", {}).get("signals_found", 0) for r in all_reports)
        total_leads = sum(r.get("summary", {}).get("leads_verified", 0) for r in all_reports)
        total_profiled = sum(len(r.get("action_queue", [])) for r in all_reports)
        total_tier_a = sum(r.get("summary", {}).get("tier_a_count", 0) for r in all_reports)
        
        weekly_report = {
            "period": f"{start_date} to {end_date}",
            "total_signals": total_signals,
            "total_leads": total_leads,
            "total_profiled": total_profiled,
            "total_tier_a": total_tier_a,
            "overall_conversion_rate": round((total_leads / max(total_signals, 1)) * 100, 1),
            "daily_reports": all_reports
        }
        
        # Save weekly report
        weekly_file = self.output_dir / f"weekly_report_{start_date}_to_{end_date}.json"
        with open(weekly_file, "w") as f:
            json.dump(weekly_report, f, indent=2)
        
        return weekly_report