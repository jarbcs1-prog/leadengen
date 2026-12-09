"""
Record metrics from pipeline runs.
Can be called manually or integrated into pipeline stages.
"""
import sys
import asyncio
from pathlib import Path
from datetime import date
sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.metrics_dashboard import get_dashboard, DailyMetrics


async def record_pipeline_run():
    """Record metrics from a pipeline run."""
    dashboard = get_dashboard()
    
    today = date.today().isoformat()
    
    # Simulate recording a pipeline run
    dashboard.record_call_full(
        lead_id="L001",
        lead_name="Test Dental",
        city="Manchester",
        vertical="dental_practice",
        outcome='conversation',
        duration_seconds=180,
        audits_sent=1
    )
    
    dashboard.record_call_full(
        lead_id="L002",
        lead_name="Test Legal",
        city="Manchester",
        vertical="legal_solicitors",
        outcome='conversation',
        duration_seconds=240,
        audits_sent=1,
        meetings_scheduled=1
    )
    
    dashboard.record_call_full(
        lead_id="L003",
        lead_name="Test Dental 2",
        city="Birmingham",
        vertical="dental_practice",
        outcome='voicemail'
    )
    
    dashboard.record_call_full(
        lead_id="L004",
        lead_name="Test Accountant",
        city="Birmingham",
        vertical="accountants_tax",
        outcome='conversation',
        duration_seconds=120,
        audits_sent=1
    )
    
    print("Recorded sample metrics for today")
    
    # Show today's metrics
    today_str = date.today().isoformat()
    if today in dashboard.daily_metrics:
        m = dashboard.daily_metrics[today]
        print(f"\nToday's Metrics ({today}):")
        print(f"  Calls: {m.calls_made}")
        print(f"  Conversations: {m.conversations}")
        print(f"  Audits Sent: {m.audits_sent}")
        print(f"  Meetings Scheduled: {m.meetings_scheduled}")
        print(f"  Deals Won: {m.deals_won}")
        print(f"  Revenue: £{m.revenue:.2f}")
    
    # Show biweekly report
    report = dashboard.get_biweekly_report()
    print(f"\nBiweekly Report:")
    print(f"  Period: {report['period']}")
    print(f"  Calls: {report['calls_made']}")
    print(f"  Conversations: {report['conversations']} ({report['conversation_rate']}%)")
    print(f"  Audits Sent: {report['audits_sent']} ({report['audit_rate']}%)")
    print(f"  Meetings Scheduled: {report['meetings_scheduled']} ({report['meeting_rate']}%)")
    print(f"  Deals Won: {report['deals_won']} ({report['close_rate']}%)")
    print(f"  Revenue: £{report['revenue']}")
    print(f"  Top Objections: {report.get('top_objections', {})}")


async def main():
    await record_pipeline_run()


if __name__ == "__main__":
    asyncio.run(main())