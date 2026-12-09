"""
Unit tests for ContactExtractor — pure contact extraction logic.
Covers email extraction (markdown, HTML, mailto:, artifacts, priority),
phone extraction (tel: links, UK patterns), and edge cases.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from stages.contact_extractor import ContactExtractor


def make_extractor():
    return ContactExtractor()


def test_extract_no_contact():
    """No contact info → both email and phone are None."""
    e = make_extractor()
    result = e.extract("Just some text about our business.", "<p>No contact here.</p>")
    assert result == {"email": None, "phone": None}
    print("  [OK] test_extract_no_contact")


def test_extract_empty_strings():
    """Empty markdown and HTML → both None."""
    e = make_extractor()
    result = e.extract("", "")
    assert result == {"email": None, "phone": None}
    print("  [OK] test_extract_empty_strings")


def test_extract_email_from_markdown():
    """Email found in markdown only."""
    e = make_extractor()
    result = e.extract(
        "Contact us at info@smiledental.co.uk for more details.",
        "<p>No email here.</p>",
    )
    assert result["email"] == "info@smiledental.co.uk"
    assert result["phone"] is None
    print("  [OK] test_extract_email_from_markdown")


def test_extract_email_from_html():
    """Email found in HTML only."""
    e = make_extractor()
    result = e.extract(
        "No email in markdown.",
        '<p>Email us at <a href="mailto:sales@brightondental.co.uk">sales</a>.</p>',
    )
    assert result["email"] == "sales@brightondental.co.uk"
    assert result["phone"] is None
    print("  [OK] test_extract_email_from_html")


def test_extract_email_priority_business():
    """Business email (info@) preferred over generic email."""
    e = make_extractor()
    result = e.extract(
        "Reach us at user@manchesterclinic.co.uk or info@smiledental.co.uk.",
        "<p>No email.</p>",
    )
    assert result["email"] == "info@smiledental.co.uk"
    print("  [OK] test_extract_email_priority_business")


def test_extract_email_priority_contact():
    """Contact email preferred over generic email."""
    e = make_extractor()
    result = e.extract(
        "Email contact@manchesterclinic.co.uk for help.",
        "<p>No email.</p>",
    )
    assert result["email"] == "contact@manchesterclinic.co.uk"
    print("  [OK] test_extract_email_priority_contact")


def test_extract_email_multiple_priority():
    """Multiple business emails → first one wins."""
    e = make_extractor()
    result = e.extract(
        "Emails: info@smiledental.co.uk, contact@brightondental.co.uk.",
        "<p>No email.</p>",
    )
    assert result["email"] == "info@smiledental.co.uk"
    print("  [OK] test_extract_email_multiple_priority")


def test_extract_email_artifact_filtered():
    """Artifact emails (mhtml.blink, frame-, etc.) are rejected."""
    e = make_extractor()
    result = e.extract(
        "Bad: frame-abc123@mhtml.blink and Good: real@genuinepractice.co.uk.",
        "<p>No email.</p>",
    )
    assert result["email"] == "real@genuinepractice.co.uk"
    print("  [OK] test_extract_email_artifact_filtered")


def test_extract_email_cid_artifact():
    """cid: artifact emails are rejected."""
    e = make_extractor()
    result = e.extract(
        "cid:message.part@localhost is not real.",
        "<p>Contact: hello@genuinepractice.co.uk.</p>",
    )
    assert result["email"] == "hello@genuinepractice.co.uk"
    print("  [OK] test_extract_email_cid_artifact")


def test_extract_email_test_domain():
    """@test. and @example. domains are rejected as artifacts."""
    e = make_extractor()
    result = e.extract(
        "user@example.com and admin@test.com and real@genuinepractice.co.uk.",
        "<p>No email.</p>",
    )
    assert result["email"] == "real@genuinepractice.co.uk"
    print("  [OK] test_extract_email_test_domain")


def test_extract_email_only_artifacts():
    """Only artifact emails → email is None."""
    e = make_extractor()
    result = e.extract(
        "Bad: frame-xyz@mhtml.blink and cid:msg@localhost.",
        "<p>No email.</p>",
    )
    assert result["email"] is None
    print("  [OK] test_extract_email_only_artifacts")


def test_extract_phone_from_tel_link():
    """Phone from tel: link in HTML."""
    e = make_extractor()
    result = e.extract(
        "No phone in markdown.",
        '<p>Call <a href="tel:0172 784 4461">us</a>.</p>',
    )
    assert result["phone"] == "0172 784 4461"
    assert result["email"] is None
    print("  [OK] test_extract_phone_from_tel_link")


def test_extract_phone_from_text():
    """Phone from formatted UK text in combined content."""
    e = make_extractor()
    result = e.extract(
        "Call us at 0172 784 4461 today.",
        "<p>No phone.</p>",
    )
    assert result["phone"] == "0172 784 4461"
    print("  [OK] test_extract_phone_from_text")


def test_extract_phone_from_text_compact():
    """Phone from compact UK format (01727 844461)."""
    e = make_extractor()
    result = e.extract(
        "Call 01727 844461 now.",
        "<p>No phone.</p>",
    )
    assert result["phone"] == "01727 844461"
    print("  [OK] test_extract_phone_from_text_compact")


def test_extract_phone_from_international():
    """Phone from +44 international format."""
    e = make_extractor()
    result = e.extract(
        "Call +44 20 7946 0958.",
        "<p>No phone.</p>",
    )
    assert result["phone"] == "+44 20 7946 0958"
    print("  [OK] test_extract_phone_from_international")


def test_extract_phone_prefers_tel_link():
    """tel: link preferred over text pattern when both present."""
    e = make_extractor()
    result = e.extract(
        "Call 020 7946 1234.",
        '<p>Call <a href="tel:020 7946 5678">us</a>.</p>',
    )
    assert result["phone"] == "020 7946 5678"
    print("  [OK] test_extract_phone_prefers_tel_link")


def test_extract_email_and_phone_together():
    """Both email and phone extracted together."""
    e = make_extractor()
    result = e.extract(
        "Contact info@smiledental.co.uk or call 0172 784 4461.",
        "<p>No contact.</p>",
    )
    assert result["email"] == "info@smiledental.co.uk"
    assert result["phone"] == "0172 784 4461"
    print("  [OK] test_extract_email_and_phone_together")


def test_extract_email_from_html_and_phone_from_text():
    """Email from HTML mailto:, phone from text."""
    e = make_extractor()
    result = e.extract(
        "Call 0172 784 4461.",
        '<p>Email <a href="mailto:sales@brightondental.co.uk">us</a>.</p>',
    )
    assert result["email"] == "sales@brightondental.co.uk"
    assert result["phone"] == "0172 784 4461"
    print("  [OK] test_extract_email_from_html_and_phone_from_text")


def test_extract_email_lowercased():
    """Email is returned lowercased."""
    e = make_extractor()
    result = e.extract(
        "Email INFO@SMILEDDENTAL.CO.UK.",
        "<p>No email.</p>",
    )
    assert result["email"] == "info@smileddental.co.uk"
    print("  [OK] test_extract_email_lowercased")


if __name__ == "__main__":
    test_extract_no_contact()
    test_extract_empty_strings()
    test_extract_email_from_markdown()
    test_extract_email_from_html()
    test_extract_email_priority_business()
    test_extract_email_priority_contact()
    test_extract_email_multiple_priority()
    test_extract_email_artifact_filtered()
    test_extract_email_cid_artifact()
    test_extract_email_test_domain()
    test_extract_email_only_artifacts()
    test_extract_phone_from_tel_link()
    test_extract_phone_from_text()
    test_extract_phone_from_text_compact()
    test_extract_phone_from_international()
    test_extract_phone_prefers_tel_link()
    test_extract_email_and_phone_together()
    test_extract_email_from_html_and_phone_from_text()
    test_extract_email_lowercased()
    print("\n[OK] ALL CONTACT EXTRACTOR TESTS PASSED!")
