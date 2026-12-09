"""
Email Automation - Audit Delivery & Follow-up Sequences
Handles sending audit emails, follow-up sequences and tracking engagement.
"""
import smtplib
import ssl
import json
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.utils import formataddr
from enum import Enum
from jinja2 import Template
from config_loader import load_config


class EmailStatus(Enum):
    PENDING = "pending"
    SENT = "sent"
    DELIVERED = "delivered"
    OPENED = "opened"
    CLICKED = "clicked"
    REPLIED = "replied"
    BOUNCED = "bounced"
    FAILED = "failed"


class SequenceStep(Enum):
    INITIAL_AUDIT = "initial_audit"
    FOLLOWUP_1 = "followup_1"      # Day 2
    FOLLOWUP_2 = "followup_2"      # Day 5
    FOLLOWUP_3 = "followup_3"      # Day 10
    BREAKUP = "breakup"            # Day 21


@dataclass
class EmailTemplate:
    name: str
    subject: str
    html_body: str
    text_body: str
    variables: List[str] = field(default_factory=list)


@dataclass
class EmailSequence:
    name: str
    steps: List[Dict]  # Each step: {delay_days, template_name, condition}
    active: bool = True


@dataclass
class EmailRecord:
    id: str
    lead_id: str
    lead_email: str
    lead_name: str
    sequence_name: str
    step: str
    status: EmailStatus
    subject: str = ""
    sent_at: Optional[datetime] = None
    opened_at: Optional[datetime] = None
    clicked_at: Optional[datetime] = None
    replied_at: Optional[datetime] = None
    scheduled_at: Optional[datetime] = None
    due_at: Optional[datetime] = None
    error: Optional[str] = None
    tracking_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    metadata: Dict = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)


class EmailAutomation:
    """Manages email sending, tracking and sequences."""
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or load_config()
        self.email_config = self.config.get('email', {})
        self.output_dir = Path("email_automation")
        self.output_dir.mkdir(exist_ok=True)
        
        # SMTP settings
        self.smtp_host = self.email_config.get('smtp_host', 'smtp.gmail.com')
        self.smtp_port = self.email_config.get('smtp_port', 587)
        self.smtp_user = self.email_config.get('smtp_user', '')
        self.smtp_password = self.email_config.get('smtp_password', '')
        self.from_email = self.email_config.get('from_email', 'alex@rawideas.ro')
        self.from_name = self.email_config.get('from_name', 'Alex from Raw Ideas')
        
        # Tracking pixel domain
        self.tracking_domain = self.email_config.get('tracking_domain', 'rawideas.ro')
        
        # Templates and sequences
        self.templates: Dict[str, EmailTemplate] = {}
        self.sequences: Dict[str, EmailSequence] = {}
        
        # Storage
        self.records_file = Path("email_records.json")
        self.records: Dict[str, EmailRecord] = {}
        self._load_records()
        
        # Initialize default templates
        self._init_default_templates()
        self._init_default_sequences()
    
    def _load_records(self):
        if self.records_file.exists():
            try:
                with open(self.records_file, 'r') as f:
                    data = json.load(f)
                    for record_data in data.get('records', []):
                        record = EmailRecord(**record_data)
                        # Convert datetime strings back
                        for field_name in ['sent_at', 'opened_at', 'clicked_at', 'replied_at', 'created_at', 'updated_at']:
                            if record_data.get(field_name):
                                setattr(record, field_name, datetime.fromisoformat(record_data[field_name]))
                        self.records[record_data['id']] = record
            except Exception as e:
                print(f"  [!] Failed to load email records: {e}")
    
    def _save_records(self):
        try:
            data = {
                'records': [self._record_to_dict(r) for r in self.records.values()],
                'updated_at': datetime.now().isoformat()
            }
            with open(self.records_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"  [!] Failed to save email records: {e}")
    
    def _record_to_dict(self, record: EmailRecord) -> Dict:
        data = asdict(record)
        # Convert datetime to ISO format
        for field_name in ['sent_at', 'opened_at', 'clicked_at', 'replied_at', 'created_at', 'updated_at']:
            if data.get(field_name):
                data[field_name] = data[field_name].isoformat()
        return data
    
    def _init_default_templates(self):
        """Initialize default email templates."""
        
        # 1. Initial Audit Delivery
        self.templates['initial_audit'] = EmailTemplate(
            name='initial_audit',
            subject='Your {business_name} Local SEO Audit - Missing from Map Pack',
            html_body="""
<!DOCTYPE html>
<html>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #333; max-width: 600px; margin: 0 auto; padding: 20px;">
    <div style="background: linear-gradient(135deg, #1e3a8a 0%, #3b82f6 100%); padding: 30px; border-radius: 12px 12px 0 0;">
        <h1 style="color: white; margin: 0; font-size: 24px;">Your Local SEO Audit is Ready</h1>
        <p style="color: #bfdbfe; margin: 10px 0 0; font-size: 16px;">See why {{business_name}} is missing from the {{city}} map pack</p>
    </div>
    
    <div style="padding: 30px; background: #f8fafc; border-radius: 0 0 12px 12px; border: 1px solid #e2e8f0; border-top: none;">
        <p style="font-size: 16px;">Hi {{contact_name}},</p>
        
        <p>I analyzed <strong>{{business_name}}</strong> in {{city}} and compared it to the top 3 competitors for "<em>{{primary_service}} in {{city}}</em>". Here's what I found:</p>
        
        <div style="background: white; padding: 20px; border-radius: 8px; border: 1px solid #e2e8f0; margin: 20px 0;">
            <h3 style="margin: 0 0 15px; color: #1e3a8a;">Quick Scorecard</h3>
            <table style="width: 100%; border-collapse: collapse;">
                <tr style="border-bottom: 1px solid #e2e8f0;">
                    <td style="padding: 8px 0; font-weight: 600;">GBP Rating</td>
                    <td style="padding: 8px 0; text-align: right; color: #dc2626;"><strong>{{gbp_rating}}/5.0</strong></td>
                </tr>
                <tr style="border-bottom: 1px solid #e2e8f0;">
                    <td style="padding: 8px 0; font-weight: 600;">Reviews</td>
                    <td style="padding: 8px 0; text-align: right;"><strong>{{review_count}}</strong></td>
                </tr>
                <tr style="border-bottom: 1px solid #e2e8f0;">
                    <td style="padding: 8px 0; font-weight: 600;">Photos</td>
                    <td style="padding: 8px 0; text-align: right;"><strong>{{photo_count}} vs {{comp1_photo_count}} (top competitor)</strong></td>
                </tr>
                <tr>
                    <td style="padding: 8px 0; font-weight: 600;">Completeness</td>
                    <td style="padding: 8px 0; text-align: right; color: #dc2626;"><strong>{{completeness_score}}/100</strong></td>
                </tr>
            </table>
        </div>
        
        <div style="background: #fef3c7; border: 1px solid #f59e0b; border-radius: 8px; padding: 16px; margin: 20px 0;">
            <h4 style="margin: 0 0 10px; color: #92400e;">🔍 Top 3 Gaps Found</h4>
            <ol style="margin: 0; padding-left: 20px;">
            {% for gap in gaps %}
                <li style="margin-bottom: 8px;">{{ gap }}</li>
            {% endfor %}
            </ol>
        </div>
        
        <div style="text-align: center; margin: 30px 0;">
            <a href="{{video_url}}" style="background: #1e3a8a; color: white; padding: 14px 32px; border-radius: 8px; text-decoration: none; font-weight: 600; display: inline-block;">
                🎬 Watch Your 2-Minute Video Audit
            </a>
            <p style="margin: 15px 0 0; font-size: 14px; color: #64748b;">Or reply to this email with questions</p>
        </div>
        
        <hr style="border: none; border-top: 1px solid #e2e8f0; margin: 30px 0;">
        <p style="font-size: 13px; color: #64748b; text-align: center;">
            This audit was generated by <a href="https://rawideas.ro" style="color: #3b82f6;">Raw Ideas</a> • 
            <a href="{{unsubscribe_url}}" style="color: #94a3b8;">Unsubscribe</a>
        </p>
    </div>
</body>
</html>
""",
            text_body="""
Hi {{contact_name}},

I analyzed {{business_name}} in {{city}} and compared it to the top 3 competitors for "{{primary_service}} in {{city}}". Here's what I found:

Quick Scorecard:
- GBP Rating: {{gbp_rating}}/5.0 (Top competitor: {{comp1_rating}}/5.0)
- Reviews: {{review_count}} (Top competitor: {{comp1_reviews}})
- Photos: {{photo_count}} (Top competitor: {{comp1_photos}})
- Completeness: {{completeness_score}}/100 (Top competitor: {{comp1_completeness}}/100)

Top 3 Gaps Found:
{% for gap in gaps %}
- {{ gap }}
{% endfor %}

I've recorded a 2-minute video audit showing exactly what's missing and how to fix it:
{{video_url}}

Best regards,
Alex from Raw Ideas
rawideas.ro
""",
            variables=[
                'business_name', 'city', 'contact_name', 'primary_service',
                'gbp_rating', 'review_count', 'photo_count', 'completeness_score',
                'comp1_rating', 'comp1_reviews', 'comp1_photos',
                'gaps', 'video_url', 'unsubscribe_url'
            ]
        )
        
        # 2. Follow-up 1 (Day 2)
        self.templates['followup_1'] = EmailTemplate(
            name='followup_1',
            subject='Re: Your {{business_name}} Local SEO Audit',
            html_body="""
<!DOCTYPE html>
<html>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #333; max-width: 600px; margin: 0 auto; padding: 20px;">
    <p>Hi {{contact_name}},</p>
    
    <p>I sent over a 2-minute video audit of {{business_name}} yesterday — did you get a chance to watch it?</p>
    
    <p>Quick recap: your {{city}} {{vertical}} is missing from the local map pack for "{{primary_service}}" and there's no GA4/GTM tracking set up. That means you're likely losing leads to competitors who <em>are</em> showing up.</p>
    
    <p style="text-align: center; margin: 25px 0;">
        <a href="{{video_url}}" style="background: #1e3a8a; color: white; padding: 14px 32px; border-radius: 8px; text-decoration: none; font-weight: 600; display: inline-block;">
            ▶ Watch 2-Minute Video Audit
        </a>
    </p>
    
    <p>If you're the wrong person, just reply "wrong person" and I'll update our records. If you'd like to chat, just hit reply.</p>
    
    <p>Best,<br>Alex<br>Raw Ideas</p>
    
    <hr style="border: none; border-top: 1px solid #e2e8f0; margin: 30px 0;">
    <p style="font-size: 12px; color: #94a3b8; text-align: center;">
        <a href="{{unsubscribe_url}}" style="color: #94a3b8;">Unsubscribe</a>
    </p>
</body>
</html>
""",
            text_body="""
Hi {{contact_name}},

Following up on the video audit for {{business_name}} — did you get a chance to watch it?

The audit shows you're missing from the local map pack for "{{primary_service}} in {{city}}" and there's no GA4/GTM tracking set up.

Watch the 2-minute video here: {{video_url}}

If you're not the right person, just reply "wrong person". Happy to chat if you have questions.

Best,
Alex from Raw Ideas
rawideas.ro
""",
            variables=['contact_name', 'business_name', 'city', 'vertical', 'video_url', 'unsubscribe_url']
        )
        
        # 3. Follow-up 2 (Day 5) - Value Add
        self.templates['followup_2'] = EmailTemplate(
            name='followup_2',
            subject='{{business_name}} - 3 quick fixes for your Google Maps ranking',
            html_body="""
<!DOCTYPE html>
<html>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #333; max-width: 600px; margin: 0 auto; padding: 20px;">
    <p>Hi {{contact_name}},</p>
    
    <p>I analyzed {{business_name}}'s Google Business Profile again — here are <strong>3 quick fixes</strong> you can implement this week:</p>
    
    <ol style="padding-left: 20px;">
        <li style="margin-bottom: 12px;"><strong>Add missing categories:</strong> You're missing "{{missing_categories}}" — competitors have these and it affects map pack ranking.</li>
        <li style="margin-bottom: 12px;"><strong>Add 10+ photos:</strong> You have {{photo_count}} photos; top competitors average {{comp1_photos}}. Add interior, exterior, team and work photos.</li>
        <li style="margin-bottom: 12px;"><strong>Add GA4 + server-side GTM:</strong> Without server-side tracking, you're flying blind on ad performance.</li>
        </ol>
        
        <p style="text-align: center; margin: 25px 0;">
            <a href="{{video_url}}" style="background: #059669; color: white; padding: 14px 32px; border-radius: 8px; text-decoration: none; font-weight: 600; display: inline-block;">
                Watch 2-min fix walkthrough
            </a>
        </div>
        
        <p>Reply "STOP" if you want me to stop following up.</p>
        <p>Best,<br>Alex<br>Raw Ideas</p>
    </body>
</html>
""",
            text_body="""
Hi {{contact_name}},

3 quick fixes for {{business_name}}'s Google Maps ranking:

1. Add missing categories: {{missing_categories}} — competitors have these
2. Add 10+ photos — you have {{photo_count}}, top competitors average {{comp1_photos}}
3. Set up GA4 + server-side GTM — without it, you're flying blind on ad performance

Watch the 2-min fix walkthrough: {{video_url}}

Reply STOP to unsubscribe.

Best,
Alex
Raw Ideas
""",
            variables=['business_name', 'video_url', 'missing_categories', 'photo_count', 'comp1_photos']
        )
        
        # 4. Breakup Email (Day 21)
        self.templates['breakup'] = EmailTemplate(
            name='breakup',
            subject='Closing your {{business_name}} audit file',
            html_body="""
<!DOCTYPE html>
<html>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #333; max-width: 600px; margin: 0 auto; padding: 20px;">
    <p>Hi {{contact_name}},</p>
    
    <p>I haven't heard back, so I'll close your {{business_name}} audit file for now.</p>
    
    <p>If things change and you want that free GBP optimization check, just reply to this email — I'll reopen it.</p>
    
    <p>Best,<br>Alex<br>Raw Ideas</p>
    
    <hr style="border: none; border-top: 1px solid #e2e8f0; margin: 30px 0;">
    <p style="font-size: 12px; color: #94a3b8; text-align: center;">
        <a href="{{unsubscribe_url}}" style="color: #94a3b8;">Unsubscribe</a>
    </p>
</body>
</html>
""",
            text_body="""
Hi {{contact_name}},

Closing your {{business_name}} audit file for now. If things change, just reply and I'll reopen it.

Best,
Alex
Raw Ideas
""",
            variables=['contact_name', 'business_name', 'unsubscribe_url']
        )
        
        # 5. Meeting Booked Confirmation
        self.templates['meeting_confirmed'] = EmailTemplate(
            name='meeting_confirmed',
            subject='Confirmed: {{date}} at {{time}} - Raw Ideas Strategy Call',
            html_body="""
<!DOCTYPE html>
<html>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #333; max-width: 600px; margin: 0 auto; padding: 20px;">
    <div style="background: linear-gradient(135deg, #059669 0%, #047857 100%); padding: 30px; border-radius: 12px 12px 0 0; text-align: center;">
        <h1 style="color: white; margin: 0; font-size: 24px;">🎉 Meeting Confirmed!</h1>
        <p style="color: #d1fae5; margin: 10px 0 0; font-size: 16px;">Your strategy call with Raw Ideas is booked</p>
    </div>
    
    <div style="padding: 30px; background: #f8fafc; border-radius: 0 0 12px 12px; border: 1px solid #e2e8f0; border-top: none;">
        <h3 style="margin: 0 0 20px; color: #1e3a8a;">Meeting Details</h3>
        <table style="width: 100%; border-collapse: collapse;">
            <tr><td style="padding: 10px 0; font-weight: 600; width: 120px;">Date:</td><td style="padding: 10px 0;">{{date}}</td></tr>
            <tr><td style="padding: 10px 0; font-weight: 600;">Time:</td><td style="padding: 10px 0;">{{time}} (UK)</td></tr>
            <tr><td style="padding: 10px 0; font-weight: 600;">Duration:</td><td style="padding: 10px 0;">45 minutes</td></tr>
            <tr><td style="padding: 10px 0; font-weight: 600;">Format:</td><td style="padding: 10px 0;">Video call (Google Meet)</td></tr>
            <tr><td style="padding: 10px 0; font-weight: 600;">Link:</td><td style="padding: 10px 0;"><a href="{{meet_link}}" style="color: #3b82f6;">{{meet_link}}</a></td></tr>
        </table>
        
        <div style="margin-top: 25px; padding: 20px; background: #ecfdf5; border-radius: 8px; border: 1px solid #a7f3d0;">
            <h4 style="margin: 0 0 10px; color: #065f46;">📋 What to Prepare</h4>
            <ul style="margin: 0; padding-left: 20px;">
                <li>Current marketing spend & channels</li>
                <li>Access to Google Analytics / Google Ads (view access)</li>
                <li>Google Business Profile login (if possible)</li>
                <li>Top 3 competitors you track</li>
            </ul>
        </div>
        
        <p style="margin-top: 25px;">Questions? Just reply to this email. See you then!</p>
        
        <p>Best,<br>Alex<br>Raw Ideas</p>
    </div>
</body>
</html>
""",
            text_body="""
Hi {{contact_name}},

Your strategy call with Raw Ideas is confirmed!

📅 Date: {{date}}
⏰ Time: {{time}} (UK)
⏱️ Duration: 45 minutes
🔗 Link: {{meet_link}}

What to prepare:
- Current marketing spend & channels
- Google Analytics / Ads access (view)
- GBP login (if possible)
- Top 3 competitors

Questions? Just reply to this email.

Best,
Alex
Raw Ideas
""",
            variables=['contact_name', 'date', 'time', 'meet_link', 'unsubscribe_url']
        )
    
    def _init_default_sequences(self):
        """Initialize default email sequences."""
        
        # Standard 21-day sequence
        self.sequences['standard_21_day'] = EmailSequence(
            name='standard_21_day',
            steps=[
                {'delay_days': 0, 'template': 'initial_audit', 'condition': 'always'},
                {'delay_days': 2, 'template': 'followup_1', 'condition': 'no_reply'},
                {'delay_days': 5, 'template': 'followup_2', 'condition': 'no_reply'},
                {'delay_days': 10, 'template': 'followup_3', 'condition': 'no_reply'},
                {'delay_days': 21, 'template': 'breakup', 'condition': 'no_reply'},
            ],
            active=True
        )
        
        # Short 7-day sequence
        self.sequences['short_7_day'] = EmailSequence(
            name='short_7_day',
            steps=[
                {'delay_days': 0, 'template': 'initial_audit', 'condition': 'always'},
                {'delay_days': 1, 'template': 'followup_1', 'condition': 'no_reply'},
                {'delay_days': 3, 'template': 'followup_2', 'condition': 'no_reply'},
                {'delay_days': 7, 'template': 'breakup', 'condition': 'no_reply'},
            ],
            active=True
        )
        
        # Meeting booked sequence
        self.sequences['post_meeting'] = EmailSequence(
            name='post_meeting',
            steps=[
                {'delay_days': 0, 'template': 'meeting_confirmed', 'condition': 'always'},
                {'delay_days': 1, 'template': 'post_meeting_followup', 'condition': 'no_reply'},
                {'delay_days': 3, 'template': 'proposal_sent', 'condition': 'meeting_completed'},
                {'delay_days': 7, 'template': 'proposal_followup', 'condition': 'proposal_sent'},
            ],
            active=True
        )
    
    # ============================================================
    # CORE SENDING FUNCTIONS
    # ============================================================
    
    async def send_email(self, to_email: str, to_name: str, template_name: str, 
                         variables: Dict[str, Any], tracking_id: str = None) -> EmailRecord:
        """Send a single email using a template."""
        template = self.templates.get(template_name)
        if not template:
            raise ValueError(f"Template '{template_name}' not found")
        
        # Render template
        html_body = Template(template.html_body).render(**variables)
        text_body = Template(template.text_body).render(**variables)
        subject = Template(template.subject).render(**variables)
        
        # Create tracking ID
        tracking_id = str(uuid.uuid4())[:8]
        
        # Create tracking URLs
        tracking_pixel = f"https://{self.tracking_domain}/track/open/{tracking_id}"
        click_base = f"https://{self.tracking_domain}/track/click/{tracking_id}"
        
        # Add tracking pixel to HTML
        tracking_pixel = f'<img src="{tracking_pixel}" width="1" height="1" style="display:none;" alt="">'
        html_body = html_body.replace('</body>', f'{tracking_pixel}</body>')
        
        # Replace links with tracking
        import re
        def replace_link(match):
            url = match.group(1)
            return f'href="{click_base}?url={urllib.parse.quote(url)}"'
        html_body = re.sub(r'href="([^"]+)"', replace_link, html_body)
        
        # Create email record
        record = EmailRecord(
            id=str(uuid.uuid4())[:8],
            lead_id=variables.get('lead_id', ''),
            lead_email=variables.get('lead_email', ''),
            lead_name=variables.get('lead_name', ''),
            sequence_name=variables.get('sequence_name', 'manual'),
            step=variables.get('step', 'manual'),
            status=EmailStatus.PENDING,
            subject=subject,
            tracking_id=tracking_id,
            metadata={'template': variables.get('template', '')}
        )
        
        # Send email
        try:
            await self._send_smtp(
                to_email=variables['email'],
                to_name=variables.get('name', ''),
                subject=subject,
                html_body=html_body,
                text_body=text_body
            )
            record.status = EmailStatus.SENT
            record.sent_at = datetime.now()
        except Exception as e:
            record.status = EmailStatus.FAILED
            record.error = str(e)
        
        record.created_at = datetime.now()
        record.updated_at = datetime.now()
        self.records[record.id] = record
        self._save_records()
        
        return record
    
    async def _send_smtp(self, to_email: str, to_name: str, subject: str, 
                         html_body: str, text_body: str) -> None:
        """Send email via SMTP."""
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = formataddr((self.from_name, self.from_email))
        msg['To'] = formataddr((to_name, to_email))
        msg['Message-ID'] = f"<{uuid.uuid4()}@{self.tracking_domain}>"
        
        # Add List-Unsubscribe header
        msg['List-Unsubscribe'] = f"<https://{self.tracking_domain}/unsubscribe?email={urllib.parse.quote(self.from_email)}>"
        
        text_part = MIMEText(text_body, 'plain', 'utf-8')
        html_part = MIMEText(html_body, 'html', 'utf-8')
        msg.attach(text_part)
        msg.attach(html_part)
        
        context = ssl.create_default_context()
        async with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
            await server.starttls(context=context)
            await server.login(self.smtp_user, self.smtp_password)
            await server.send_message(msg)
    
    # ============================================================
    # SEQUENCE MANAGEMENT
    # ============================================================
    
    def start_sequence(self, lead_id: str, lead_email: str, lead_name: str,
                       sequence_name: str, variables: Dict[str, Any]) -> List[EmailRecord]:
        """Start an email sequence for a lead."""
        sequence = self.sequences.get(sequence_name)
        if not sequence or not sequence.active:
            raise ValueError(f"Sequence '{sequence_name}' not found or inactive")
        
        records = []
        for i, step in enumerate(sequence.steps):
            # Check condition
            if step.get('condition') == 'always' or self._evaluate_step_condition(step.get('condition'), {}):
                delay_days = step.get('delay_days', 0)
                scheduled_at = datetime.now() + timedelta(days=step.get('delay_days', 0))
                
                record = EmailRecord(
                    id=str(uuid.uuid4())[:8],
                    lead_id=lead_id,
                    lead_email=variables.get('email', ''),
                    lead_name=variables.get('name', ''),
                    sequence_name=sequence.name,
                    step=step.get('template', f'step_{i}'),
                    status=EmailStatus.PENDING,
                    scheduled_at=scheduled_at,
                    due_at=scheduled_at + timedelta(days=2)
                )
                self.records[record.id] = record
                records.append(record)
        
        self._save_records()
        return records
    
    async def process_due_tasks(self) -> int:
        """Process all due follow-up tasks."""
        sent_count = 0
        for record in list(self.records.values()):
            if record.status == EmailStatus.PENDING and record.scheduled_at <= datetime.now():
                if self._evaluate_condition(record):
                    await self._send_scheduled(record)
                    sent_count += 1
        return sent_count
    
    def _evaluate_condition(self, record: EmailRecord) -> bool:
        """Evaluate if a follow-up condition is met."""
        condition = next(
            (
                s.get('condition', 'always')
                for s in self.sequences[record.sequence_name].steps
                if s.get('template') == record.step
            ),
            'always',
        )
        
        if condition == 'always':
            return True
        elif condition == 'no_reply':
            return record.replied_at is None
        elif condition == 'no_click':
            return record.clicked_at is None
        elif condition == 'meeting_completed':
            return record.metadata.get('meeting_completed', False)
        elif condition == 'proposal_sent':
            return record.metadata.get('proposal_sent', False)
        return True
    
    async def _send_scheduled(self, record: EmailRecord) -> bool:
        """Send a scheduled follow-up email."""
        sequence = self.sequences.get(record.sequence_name)
        if not sequence:
            return False
        
        step_config = next((s for s in sequence.steps if s['template'] == record.step), None)
        if not step_config:
            return False
        
        template = self.templates.get(record.step)
        if not template:
            return False
        
        # Build variables from lead metadata + record metadata
        variables = {
            'lead_id': record.lead_id,
            'lead_email': record.lead_email,
            'lead_name': record.lead_name,
            'email': record.lead_email,
            'name': record.lead_name,
            'sequence_name': record.sequence_name,
            'step': record.step,
            'template': record.step,
            'sequence_name': record.sequence_name,
            **record.metadata
        }
        
        try:
            record = await self.send_email(
                to_email=record.lead_email,
                to_name=record.lead_name,
                template_name=record.step,
                variables=variables
            )
            return True
        except Exception as e:
            record.status = EmailStatus.FAILED
            record.error = str(e)
            record.updated_at = datetime.now()
            self._save_records()
            return False
    
    def _evaluate_step_condition(self, condition: str, context: Dict) -> bool:
        """Evaluate a follow-up condition."""
        if condition == 'always':
            return True
        elif condition == 'no_reply':
            # Would check if lead replied - simplified for now
            return True
        elif condition == 'no_click':
            return True
        elif condition == 'meeting_completed':
            return True
        elif condition == 'proposal_sent':
            return True
        return True
    
    def start_sequence(self, lead_id: str, lead_email: str, lead_name: str,
                       sequence_name: str, variables: Dict[str, Any]) -> List[EmailRecord]:
        """Start an email sequence for a lead."""
        sequence = self.sequences.get(sequence_name)
        if not sequence or not sequence.active:
            raise ValueError(f"Sequence '{sequence_name}' not found or inactive")
        
        records = []
        base_variables = {
            'lead_id': lead_id,
            'lead_email': lead_email,
            'lead_name': lead_name,
            'sequence_name': sequence.name,
            **variables
        }
        
        records = []
        for i, step in enumerate(sequence.steps):
            delay_days = step.get('delay_days', 0)
            scheduled_at = datetime.now() + timedelta(days=step.get('delay_days', 0))
            
            record = EmailRecord(
                id=str(uuid.uuid4())[:8],
                lead_id=variables.get('lead_id', ''),
                lead_email=variables.get('email', ''),
                lead_name=variables.get('name', ''),
                sequence_name=sequence.name,
                step=step.get('template', f'step_{i}'),
                status=EmailStatus.PENDING,
                scheduled_at=scheduled_at,
                due_at=scheduled_at + timedelta(days=2)
            )
            
            self.records[record.id] = record
            records.append(record)
        
        self._save_records()
        return records
    
    def get_lead_timeline(self, lead_id: str) -> List[EmailRecord]:
        """Get all emails for a lead."""
        return [r for r in self.records.values() if r.lead_id == lead_id]
    
    def get_stats(self) -> Dict:
        """Get email statistics."""
        total = len(self.records)
        if total == 0:
            return {}
        
        sent = sum(1 for r in self.records.values() if r.status == EmailStatus.SENT)
        delivered = sum(1 for r in self.records.values() if r.status == EmailStatus.DELIVERED)
        opened = sum(1 for r in self.records.values() if r.opened_at)
        clicked = sum(1 for r in self.records.values() if r.clicked_at)
        replied = sum(1 for r in self.records.values() if r.replied_at)
        
        return {
            'total_sent': sent,
            'delivered': delivered,
            'opened': opened,
            'clicked': clicked,
            'replied': replied,
            'open_rate': round(opened / max(sent, 1) * 100, 1) if sent else 0,
            'click_rate': round(clicked / max(opened, 1) * 100, 1) if opened else 0,
            'reply_rate': round(replied / max(opened, 1) * 100, 1) if opened else 0,
        }
    
    def export_to_csv(self, file_path: str = None) -> str:
        """Export email records to CSV."""
        if file_path is None:
            file_path = f"email_export_{datetime.now().strftime('%Y%m%d')}.csv"
        
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'id', 'lead_id', 'lead_email', 'lead_name', 'sequence_name', 'step',
                'status', 'subject', 'sent_at', 'opened_at', 'clicked_at', 'replied_at',
                'tracking_id', 'error', 'created_at', 'updated_at'
            ])
            writer = csv.DictWriter(f, fieldnames=writer.fieldnames)
            writer.writeheader()
            for record in self.records.values():
                row = self._record_to_dict(record)
                # Flatten for CSV
                row = {k: v for k, v in row.items() if k != 'metadata'}
                writer.writerow(row)
        
        return str(path)


# Global instance
_email_automation = None

def get_email_automation(config: Dict = None) -> EmailAutomation:
    global _email_automation
    if _email_automation is None:
        _email_automation = EmailAutomation(config)
    return _email_automation