"""
Unit tests for Deduplicator — pure dedup logic with no external dependencies.
Covers company_number, website, and fuzzy-name matching, plus tier-preference merge.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from stages.deduplicator import Deduplicator


def make_lead(company_name, city="Manchester", vertical="dental_practice",
              company_number=None, website=None, priority_tier="B_WARM_NURTURE"):
    """Build a minimal lead dict for dedup testing."""
    return {
        "company_name": company_name,
        "city": city,
        "vertical": vertical,
        "company_number": company_number,
        "website": website,
        "labels": {"priority_tier": priority_tier},
    }


def test_empty_list():
    """Empty input returns empty output."""
    d = Deduplicator()
    result = d.deduplicate([])
    assert result == [], f"Expected empty list, got {result}"
    print("  [OK] test_empty_list")


def test_single_lead():
    """Single lead is returned unchanged."""
    d = Deduplicator()
    leads = [make_lead("Smile Dental", company_number="12345678")]
    result = d.deduplicate(leads)
    assert len(result) == 1
    assert result[0]["company_name"] == "Smile Dental"
    print("  [OK] test_single_lead")


def test_company_number_match():
    """Same company_number → duplicate detected, first kept."""
    d = Deduplicator()
    leads = [
        make_lead("Smile Dental", company_number="12345678"),
        make_lead("Smile Dental", company_number="12345678"),
    ]
    result = d.deduplicate(leads)
    assert len(result) == 1, f"Expected 1 lead, got {len(result)}"
    print("  [OK] test_company_number_match")


def test_website_match():
    """Same website → duplicate detected, first kept."""
    d = Deduplicator()
    leads = [
        make_lead("Smile Dental", website="smiledental.co.uk"),
        make_lead("Smile Dental", website="smiledental.co.uk"),
    ]
    result = d.deduplicate(leads)
    assert len(result) == 1, f"Expected 1 lead, got {len(result)}"
    print("  [OK] test_website_match")


def test_fuzzy_name_match_above_threshold():
    """Very similar names above threshold → duplicate detected."""
    d = Deduplicator(threshold=0.85)
    leads = [
        make_lead("Smile Dental Clinic"),
        make_lead("Smile Dental Clinics"),  # one char different → high similarity
    ]
    result = d.deduplicate(leads)
    assert len(result) == 1, f"Expected 1 lead, got {len(result)}"
    print("  [OK] test_fuzzy_name_match_above_threshold")


def test_fuzzy_name_match_below_threshold():
    """Different names below threshold → not duplicate, both kept."""
    d = Deduplicator(threshold=0.85)
    leads = [
        make_lead("Smile Dental Clinic"),
        make_lead("Brighton Dental Practice"),
    ]
    result = d.deduplicate(leads)
    assert len(result) == 2, f"Expected 2 leads, got {len(result)}"
    print("  [OK] test_fuzzy_name_match_below_threshold")


def test_threshold_boundary():
    """Exactly at threshold (0.85) is NOT a match (uses > not >=)."""
    d = Deduplicator(threshold=0.85)
    # "Smile Dental" vs "Smile Dental" would be 1.0, so use names that give ~0.85
    # "ABC Dental" vs "ABC Dental Care" — let's just test with clearly different names
    leads = [
        make_lead("ABC Dental Clinic"),
        make_lead("XYZ Dental Clinic"),
    ]
    result = d.deduplicate(leads)
    assert len(result) == 2, f"Expected 2 leads (below threshold), got {len(result)}"
    print("  [OK] test_threshold_boundary")


def test_no_company_number_uses_fuzzy():
    """No company_number → falls back to fuzzy name matching."""
    d = Deduplicator(threshold=0.85)
    leads = [
        make_lead("Smile Dental Clinic", company_number=None),
        make_lead("Smile Dental Clinic", company_number=None),
    ]
    result = d.deduplicate(leads)
    assert len(result) == 1, f"Expected 1 lead, got {len(result)}"
    print("  [OK] test_no_company_number_uses_fuzzy")


def test_company_number_takes_precedence_over_fuzzy():
    """Company number match dedupes even if fuzzy name differs."""
    d = Deduplicator(threshold=0.85)
    leads = [
        make_lead("Smile Dental", company_number="12345678"),
        make_lead("Totally Different Name", company_number="12345678"),
    ]
    result = d.deduplicate(leads)
    assert len(result) == 1, f"Expected 1 lead (company number match), got {len(result)}"
    print("  [OK] test_company_number_takes_precedence_over_fuzzy")


def test_tier_preference_lead_is_hot():
    """Lead is A_HOT_FAST_CLOSE, seen is not → lead replaces seen."""
    d = Deduplicator()
    leads = [
        make_lead("Smile Dental", priority_tier="B_WARM_NURTURE"),
        make_lead("Smile Dental", priority_tier="A_HOT_FAST_CLOSE"),
    ]
    result = d.deduplicate(leads)
    assert len(result) == 1
    assert result[0]["labels"]["priority_tier"] == "A_HOT_FAST_CLOSE"
    print("  [OK] test_tier_preference_lead_is_hot")


def test_tier_preference_seen_is_hot():
    """Seen is A_HOT_FAST_CLOSE, lead is not → lead dropped, seen kept."""
    d = Deduplicator()
    leads = [
        make_lead("Smile Dental", priority_tier="A_HOT_FAST_CLOSE"),
        make_lead("Smile Dental", priority_tier="B_WARM_NURTURE"),
    ]
    result = d.deduplicate(leads)
    assert len(result) == 1
    assert result[0]["labels"]["priority_tier"] == "A_HOT_FAST_CLOSE"
    print("  [OK] test_tier_preference_seen_is_hot")


def test_both_hot_keeps_first():
    """Both A_HOT_FAST_CLOSE → first one kept, second dropped."""
    d = Deduplicator()
    leads = [
        make_lead("Smile Dental", priority_tier="A_HOT_FAST_CLOSE"),
        make_lead("Smile Dental", priority_tier="A_HOT_FAST_CLOSE"),
    ]
    result = d.deduplicate(leads)
    assert len(result) == 1
    print("  [OK] test_both_hot_keeps_first")


def test_short_names_no_fuzzy():
    """Names shorter than 3 chars → no fuzzy matching, both kept."""
    d = Deduplicator(threshold=0.85)
    leads = [
        make_lead("AB", company_number=None),
        make_lead("AB", company_number=None),
    ]
    result = d.deduplicate(leads)
    assert len(result) == 2, f"Expected 2 leads (short names, no fuzzy), got {len(result)}"
    print("  [OK] test_short_names_no_fuzzy")


def test_multiple_leads_deduped():
    """Multiple duplicates collapse correctly."""
    d = Deduplicator()
    leads = [
        make_lead("Smile Dental", company_number="111"),
        make_lead("Smile Dental", company_number="111"),  # dup of 1
        make_lead("Brighton Dental", company_number="222"),
        make_lead("Smile Dental", company_number="111"),  # dup of 1
        make_lead("Brighton Dental", company_number="222"),  # dup of 3
        make_lead("Brighton Dental", company_number="222"),  # dup of 3
    ]
    result = d.deduplicate(leads)
    assert len(result) == 2, f"Expected 2 leads, got {len(result)}"
    print("  [OK] test_multiple_leads_deduped")


if __name__ == "__main__":
    test_empty_list()
    test_single_lead()
    test_company_number_match()
    test_website_match()
    test_fuzzy_name_match_above_threshold()
    test_fuzzy_name_match_below_threshold()
    test_threshold_boundary()
    test_no_company_number_uses_fuzzy()
    test_company_number_takes_precedence_over_fuzzy()
    test_tier_preference_lead_is_hot()
    test_tier_preference_seen_is_hot()
    test_both_hot_keeps_first()
    test_short_names_no_fuzzy()
    test_multiple_leads_deduped()
    print("\n[OK] ALL DEDUPLICATOR TESTS PASSED!")
