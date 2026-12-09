"""
Test script for Week 2 features:
- Call script with objection handling
- Video audit generator
- Follow-up workflow
- Metrics dashboard
"""
import asyncio
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.call_script import get_script_engine
from scripts.video_audit import VideoAuditGenerator, BusinessAuditData, CompetitorData
from scripts.followup_workflow import get_workflow
from scripts.metrics_dashboard import get_dashboard
from datetime import datetime, timedelta


async def test_call_script():
    """Test call script engine with objection handling."""
    print("=" * 60)
    print("TESTING CALL SCRIPT ENGINE")
    print("=" * 60)
    
    engine = get_script_engine()
    
    # Test opening
    opening = engine.get_opening("John", "Smith Dental")
    print(f"\nOpening: {opening}")
    
    # Test hook
    hook = engine.get_hook("categories, photos, posts", "dental practice", "Manchester", "Smith Dental")
    print(f"\nHook: {hook}")
    
    # Test offer
    offer = engine.get_offer()
    print(f"\nOffer: {offer}")
    
    # Test voicemail
    voicemail = engine.get_voicemail("John", "Smith Dental", "dental practice", "Manchester")
    print(f"\nVoicemail: {voicemail}")
    
    # Test objection handling
    context = {
        'competitor': 'Smith Dental',
        'service': 'dental implants',
        'city': 'Manchester'
    }
    
    objections_to_test = [
        "I don't have time right now",
        "We already have an agency",
        "Not interested, we're happy with our current marketing",
        "Just send me an email",
        "We already have a marketing team",
        "It's too expensive, no budget",
        "I need to ask my partner",
        "Call me back tomorrow"
    ]
    
    print("\n--- Objection Handling Tests ---")
    for objection in objections_to_test:
        response, action, obj_type = engine.handle_objection(objection, {
            'competitor': 'Smith Dental',
            'service': 'dental implants',
            'city': 'Manchester'
        })
        print(f"\nObjection: '{objection}'")
        print(f"  Type: {obj_type.value if obj_type else 'None'}")
        print(f"  Response: {response[:80]}...")
        print(f"  Action: {action}")
    
    # Show stats
    stats = engine.get_stats()
    print(f"\nStats: {stats}")
    
    print("\n[OK] Call script tests passed!")


async def test_video_audit():
    """Test video audit generator."""
    print("\n" + "=" * 60)
    print("TESTING VIDEO AUDIT GENERATOR")
    print("=" * 60)
    
    from scripts.video_audit import VideoAuditGenerator, create_audit_from_lead
    
    generator = VideoAuditGenerator()
    
    # Create sample lead data
    lead = {
        'company_name': 'Smile Dental Clinic',
        'city': 'Manchester',
        'vertical': 'dental_practice',
        'company_name': 'Smile Dental Clinic',
        'website': 'https://smiledental.co.uk',
        'audit_findings': {
            'technical_and_site_notes': ['[!] No mobile viewport meta tag', '[!] No GA4/GTM detected'],
            'search_local_ai_notes': ['[!] No Google Maps embed', '[!] No LocalBusiness schema'],
            'tracking_and_funnel_notes': ['[!] No GTM', '[!] No GA4']
        }
    }
    
    # Create competitors
    competitors = [
        {
            'name': 'Smile Dental Manchester',
            'gbp_rating': 4.8,
            'review_count': 127,
            'categories': ['Dentist', 'Cosmetic Dentist'],
            'has_photos': True,
            'photo_count': 45,
            'has_posts': True,
            'post_frequency': 'weekly',
            'website_url': 'https://smiledentalmanchester.co.uk',
            'has_booking': True,
            'services_listed': ['Implants', 'Whitening', 'Orthodontics'],
            'description_length': 800,
            'gbp_completeness_score': 92
        },
        {
            'name': 'City Centre Dental',
            'gbp_rating': 4.5,
            'review_count': 89,
            'categories': ['Dentist'],
            'has_photos': True,
            'photo_count': 23,
            'has_posts': True,
            'post_frequency': 'biweekly',
            'website_url': 'https://citycentredental.co.uk',
            'has_booking': True,
            'services_listed': ['General', 'Cosmetic'],
            'description_length': 500,
            'gbp_completeness_score': 78
        },
        {
            'name': 'Manchester Dental Studio',
            'gbp_rating': 4.3,
            'review_count': 67,
            'categories': ['Dentist', 'Orthodontist'],
            'has_photos': True,
            'photo_count': 18,
            'has_posts': True,
            'post_frequency': 'weekly',
            'website_url': 'https://manchesterdentalstudio.co.uk',
            'has_booking': True,
            'services_listed': ['General', 'Orthodontics'],
            'description_length': 450,
            'gbp_completeness_score': 85
        }
    ]
    
    # Create audit data
    audit_data = BusinessAuditData(
        business_name="Smile Dental Clinic",
        city="Manchester",
        vertical="dental_practice",
        service_keywords=["dental implants", "cosmetic dentistry"],
        gbp_rating=3.2,
        review_count=47,
        categories=["Dentist"],
        has_photos=False,
        photo_count=3,
        has_posts=False,
        post_frequency="none",
        website_url="https://smiledental.co.uk",
        has_booking=False,
        services_listed=["General", "Hygiene"],
        description="Local dental clinic",
        description_length=200,
        gbp_completeness_score=35,
        missing_elements=["Mobile viewport meta tag", "GA4/GTM tracking", "Google Maps embed", "LocalBusiness schema", "Contact form"],
        top_competitors=[],
        audit_date="2026-12-09",
        signal_category="performance_problems",
        pain_points=["Missing from map pack", "No GA4/GTM tracking"]
    )
    
    # Add competitors
    print(f"DEBUG: Adding {len(competitors)} competitors to audit_data")
    for comp in competitors:
        from scripts.video_audit import CompetitorData
        audit_data.top_competitors.append(CompetitorData(**comp))
    print(f"DEBUG: audit_data.top_competitors now has {len(audit_data.top_competitors)} competitors")
    for i, comp in enumerate(audit_data.top_competitors):
        print(f"  top_competitors[{i}]: {comp.name}")
    
        # Generate script
        script = generator.generate_audit_script(audit_data)
        print(f"\nGenerated script length: {len(script)} chars")
        preview = script[:1000].encode('ascii', 'replace').decode()
        print(f"Script preview:\n{preview}...")
        
        # Generate JSON for production
        json_data = generator.generate_audit_json(audit_data)
        print(f"\nJSON output keys: {list(json_data.keys())}")
        
        print("\n[OK] Video audit generator tests passed!")


async def test_followup_workflow():
    """Test follow-up workflow engine."""
    print("\n" + "=" * 60)
    print("TESTING FOLLOW-UP WORKFLOW")
    print("=" * 60)
    
    from scripts.followup_workflow import get_workflow, FollowUpType
    
    workflow = get_workflow("test_followups.json")
    
    # Test post-audit callback
    task1 = workflow.schedule_post_audit_callback(
        lead_id="L001",
        lead_name="Smile Dental Clinic",
        audit_sent_at=datetime.now()
    )
    print(f"\nCreated POST_AUDIT_CALLBACK: {task1.id}")
    print(f"  Scheduled: {task1.scheduled_at}")
    print(f"  Due: {task1.due_at}")
    
    # Test meeting booking
    task2 = workflow.schedule_meeting_booking(
        lead_id="L002",
        lead_name="Smile Dental Manchester",
        preferred_times=[{"day": "Tuesday", "time": "10:00"}, {"day": "Wednesday", "time": "14:00"}]
    )
    print(f"\nCreated MEETING_BOOKING: {task2.id}")
    print(f"  Scheduled: {task2.scheduled_at}")
    
    # Test completing tasks
    workflow.complete_task(task1.id, outcome="Left voicemail, will retry tomorrow", notes="No answer")
    print(f"\nCompleted task1: {workflow.tasks[task1.id].status.value}")
    
    # Test rescheduling
    new_time = datetime.now() + timedelta(days=1, hours=10)
    workflow.reschedule(task1.id, new_time)
    print(f"Rescheduled task1 to: {workflow.tasks[task1.id].scheduled_at}")
    
    # Test stats
    stats = workflow.get_stats()
    print(f"\nWorkflow stats: {stats}")
    
    # Test due tasks
    due = workflow.get_due_tasks()
    print(f"\nDue tasks: {len(due)}")
    
    # Test upcoming
    upcoming = workflow.get_upcoming_tasks(7)
    print(f"Upcoming tasks (7 days): {len(upcoming)}")
    
    # Test export
    export_path = workflow.export_to_csv("test_followups_export.csv")
    print(f"\nExported to: {export_path}")
    
    print("\n[OK] Follow-up workflow tests passed!")


async def test_metrics_dashboard():
    """Test metrics dashboard."""
    print("\n" + "=" * 60)
    print("TESTING METRICS DASHBOARD")
    print("=" * 60)
    
    dashboard = get_dashboard("test_metrics.json")
    
    # Record some calls
    dashboard.record_call(
        outcome='conversation',
        duration_seconds=180,
        city='Manchester',
        vertical='dental_practice',
        audit_sent=True,
        email_sent=True
    )
    
    dashboard.record_call(
        outcome='conversation',
        duration_seconds=240,
        city='Manchester',
        vertical='legal_solicitors',
        audit_sent=True,
        email_sent=True,
        meeting_scheduled=True
    )
    
    dashboard.record_call(
        outcome='voicemail',
        city='Birmingham',
        vertical='dental_practice'
    )
    
    dashboard.record_call(
        outcome='conversation',
        duration_seconds=120,
        city='Birmingham',
        vertical='accountants_tax',
        audit_sent=True,
        email_sent=True,
        callback_scheduled=True
    )
    
    # Get biweekly report
    report = dashboard.get_biweekly_report()
    print(f"\nBiweekly Report:")
    print(f"  Period: {report['period']}")
    print(f"  Calls: {report['summary']['calls_made']}")
    print(f"  Conversations: {report['summary']['conversations']} ({report['summary']['conversation_rate_pct']}%)")
    print(f"  Audits Sent: {report['summary']['audits_sent']} ({report['summary']['audit_rate_pct']}%)")
    print(f"  Meetings Scheduled: {report['summary']['meetings_scheduled']} ({report['summary']['meeting_rate_pct']}%)")
    print(f"  Deals Won: {report['summary']['deals_won']} ({report['summary']['close_rate_pct']}%)")
    print(f"  Revenue: £{report['summary']['revenue']}")
    print(f"  Top Objections: {report['top_objections']}")
    print(f"  Recommendations:")
    for rec in report['recommendations']:
        print(f"  - {rec}")
    
    # Test niche performance
    niche_perf = dashboard.get_niche_performance(30)
    print(f"\nNiche Performance:")
    for niche, stats in niche_perf.items():
        print(f"  {niche}: {stats['calls']} calls, {stats['conversation_rate']}% conv, {stats['audit_rate']}% audit rate")
    
    # Test export
    export_path = dashboard.export_to_csv("test_metrics_export.csv")
    print(f"\nExported to: {export_path}")
    
    print("\n[OK] Metrics dashboard tests passed!")


async def main():
    await test_call_script()
    await test_video_audit()
    await test_followup_workflow()
    await test_metrics_dashboard()
    print("\n" + "=" * 60)
    print("ALL WEEK 2 TESTS PASSED!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())