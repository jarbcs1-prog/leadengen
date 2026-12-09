"""
Contact extractor — pure extraction of email and phone from scraped website text.

Deep module: contains only regex logic over markdown/HTML, with no network or
config dependencies. Trivially unit-testable with in-memory strings.
"""
import logging
import re
from typing import Dict, Optional

logger = logging.getLogger(__name__)


class ContactExtractor:
    """Extracts contact information from website markdown and HTML.

    Searches both sources thoroughly: HTML holds footer/header contact info that
    markdown often misses. Prioritises business emails (info@, contact@, ...)
    and tel: links for phone numbers.
    """

    _EMAIL_ARTIFACT_PATTERNS = [
        r'@mhtml\.blink$',
        r'@mhtml\.',
        r'@mhtml\..*',
        r'^frame-',
        r'frame-[a-f0-9]{32}@',
        r'^cid:',
        r'@example\.',
        r'@test\.',
        r'@localhost',
        r'@local\.',
    ]

    _PRIORITY_EMAIL_KEYWORDS = [
        'info@', 'contact@', 'hello@', 'enquiries@', 'sales@',
        'support@', 'admin@', 'office@', 'reception@',
    ]

    _PHONE_PATTERNS = [
        r'(?:(?:\+44|0)(?:\s|-)?(?:\(?0\)?)?(?:\s|-)?(?:\d(?:\s|-)?){9,10})',
        r'(?:0\d{3,4}[\s\-]?\d{3}[\s\-]?\d{3,4})',   # 0172 784 4461 or 0172-784-4461
        r'(?:0\d{4}[\s\-]?\d{6})',                     # 01727 844461
    ]

    def extract(self, markdown: str, html: str) -> Dict[str, Optional[str]]:
        """Extract contact info from website content.

        Args:
            markdown: Scraped markdown content.
            html: Scraped HTML content.

        Returns:
            Dict with keys 'email' and 'phone', each a string or None.
        """
        email = None
        phone = None

        # Combine sources - HTML has footer/header contact info that markdown misses
        combined_text = (markdown or '') + ' ' + (html or '')

        # Find ALL email matches, not just first
        email_matches = re.findall(
            r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', combined_text
        )

        # Also search for mailto: links in HTML
        mailto_matches = re.findall(
            r'mailto:([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', html
        )
        email_matches.extend(mailto_matches)

        # Filter out known artifacts and select best email
        if email_matches:
            valid_emails = [
                e for e in email_matches
                if not any(re.search(p, e, re.IGNORECASE) for p in self._EMAIL_ARTIFACT_PATTERNS)
            ]

            if valid_emails:
                # Prioritise business emails (info@, contact@, hello@, ...)
                priority_emails = [
                    e for e in valid_emails
                    if any(e.startswith(kw) for kw in self._PRIORITY_EMAIL_KEYWORDS)
                ]
                email = (priority_emails[0] if priority_emails else valid_emails[0]).lower()

        # Extract from tel: links in HTML (most reliable for UK businesses)
        tel_match = re.search(r'tel:([+]?\d[\d\s\-\(\)]{8,})', html)
        if tel_match:
            phone = tel_match.group(1).strip()

        # UK phone patterns in combined text (handles formatted numbers)
        if not phone:
            for pattern in self._PHONE_PATTERNS:
                phone_match = re.search(pattern, combined_text)
                if phone_match:
                    phone = phone_match.group(0).strip()
                    break

        # Clean up phone number
        if phone:
            phone = phone.replace('tel:', '').strip()
            phone = re.sub(r'\s+', ' ', phone)

        return {"email": email, "phone": phone}
