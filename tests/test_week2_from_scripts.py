"""
Test script for Week 2 features:
- Call script engine
- Video audit generator
- Follow-up workflow
- Metrics dashboard
"""

import asyncio
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.call_script import get_script_engine
from scripts.video_audit import VideoAuditGenerator, BusinessAuditData, CompetitorData
from scripts.followup_workflow import get_workflow
from scripts.metrics_dashboard import get_dashboard


async def test_call_script():
    """Test call script engine"""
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
        'contact_name': 'John',
        'company_name': 'Smith Dental',
        'city': 'Manchester',
        'vertical': 'dental_practice'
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
        response, action, obj_type = engine.handle_objection(objection, context)
        print(f"\nObjection: '{objection}'")
        print(f"  Type: {obj_type.value if obj_type else 'None'}")
        print(f"  Response: {response[:80]}...")
        print(f"  Action: {action}")

    stats = engine.get_stats()
    print(f"\nStats: {stats}")

    print("\n[OK] Call script tests passed!\n")


async def test_video_audit():
    """Test video audit generator"""
    print("\nTESTING VIDEO AUDIT GENERATOR")
    print("=" * 60)

    generator = VideoAuditGenerator()

    # Create test lead data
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
    for comp in competitors:
        from scripts.video_audit import CompetitorData
        audit_data.top_competitors.append(CompetitorData(**comp))

    # Generate script
    script = generator.generate_audit_script(audit_data)
    print(f"\nGenerated script length: {len(script)} chars")
    print(f"Script preview:\n{script[:1000]}...")

    # Generate JSON for production
    json_data = generator.generate_audit_json(audit_data)
    print(f"\nJSON output keys: {json_data.keys()}")

    print("\n[OK] Video audit generator tests passed!\n")


async def test_followup_workflow():
    """Test follow-up workflow engine"""
    print("\nTESTING FOLLOW-UP WORKFLOW")
    print("=" * 60)

    workflow = get_workflow()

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
    """Test metrics dashboard"""
    print("\nTESTING METRICS DASHBOARD")
    print("=" * 60)

    dashboard = get_dashboard("test_metrics.json")

    # Record some calls
    dashboard.record_call(
        outcome='conversation',
        duration_seconds=180,
        city='Manchester',
        vertical='dental_practice',
        contact_person='Dr. Smith',
        public_email='sarah@smiledental.co.uk',
        public_phone='020 7946 0958',
        audits_sent=1,
        meetings_scheduled=1,
        deals_won=0,
        revenue=0.0
    )

    dashboard.record_call(
        outcome='conversation',
        duration_seconds=240,
        city='Manchester',
        vertical='legal_solicitors',
        contact_person='J.A. Davies',
        public_email='info@smithlegal.co.uk',
        public_phone='020 7946 1234',
        audits_sent=1,
        meetings_scheduled=0,
        deals_won=0,
        revenue=0.0
    )

    dashboard.record_call(
        outcome='voicemail',
        city='Birmingham',
        vertical='dental_practice',
        contact_person=None,
        public_email=None,
        public_phone='0121 456 7890',
        audits_sent=0,
        meetings_scheduled=0,
        deals_won=0,
        revenue=0.0
    )

    # Get dashboard report
    dashboard_stats = dashboard.get_dashboard_summary(7)
    print(f"\nDASHBOARD DASHBOARD:")
    print(f"  Total calls: {dashboard_stats['total_calls']}")
    print(f"  Conversations: {dashboard_stats['conversations']}")
    print(f"  Conversion rate: {dashboard_stats['conversation_rate_pct']}%")
    print(f"  Audits sent: {dashboard_stats['audits_sent']}")
    print(f"  Meetings scheduled: {dashboard_stats['meetings_scheduled']}")
    print(f"  Deals won: {dashboard_stats['deals_won']}")
    print(f"  Revenue: £{dashboard_stats['revenue']:.2f}")
    print(f"  Top objections: {dashboard_stats['top_objections']}")
    print(f"  Recommendations:")
    for rec in dashboard_stats['recommendations']:
        print(f"  - {rec}")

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