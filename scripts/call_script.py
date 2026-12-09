"""
Call Script Engine with Objection Handling
Manages call scripts, objection responses and call flow for Raw Ideas outreach.
"""
import json
import random
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from enum import Enum


class ObjectionType(Enum):
    NO_TIME = "no_time"
    HAS_AGENCY = "has_agency"
    NOT_INTERESTED = "not_interested"
    SEND_EMAIL = "send_email"
    HAS_MARKETING = "has_marketing"
    BUDGET = "budget"
    NEED_APPROVAL = "need_approval"
    CALLBACK = "callback"


@dataclass
class ObjectionResponse:
    objection_type: ObjectionType
    trigger_phrases: List[str]
    responses: List[str]
    follow_up_action: str  # "continue", "schedule_callback", "send_email", "end_call"
    success_rate: float = 0.0  # Track effectiveness


@dataclass
class CallScript:
    name: str
    version: str
    opening: str
    hook_template: str
    offer_template: str
    objection_responses: Dict[ObjectionType, ObjectionResponse]
    closing_template: str
    voicemail_template: str
    metadata: Dict = field(default_factory=dict)


class CallScriptEngine:
    """Manages call scripts, objection handling and call flow."""
    
    DEFAULT_SCRIPT = CallScript(
        name="Raw Ideas - Local SEO Audit",
        version="1.0",
        opening="Hi, is this {contact_name}? It's Alex from Raw Ideas. Quick question — I was looking at {business_name} on Google Maps and noticed something is missing. Do you have 30 seconds?",
        hook_template="You have good reviews but your profile is missing {missing_elements}. So, when someone searches for '{service} in {city}', {competitor} appears above you. That means potential new business calls are finding them instead.",
        offer_template="I can get you a free 3-minute video showing you what's missing and how you compare to the top 3 results. No strings attached. What's the best email address to send it to?",
        objection_responses={
            ObjectionType.NO_TIME: ObjectionResponse(
                objection_type=ObjectionType.NO_TIME,
                trigger_phrases=["don't have time", "too busy", "no time", "in a meeting", "can't talk"],
                responses=[
                    "That's exactly why it's a video — so you can watch it whenever it suits you. Which email should I use?",
                    "Totally get it. The video takes 2 minutes to watch on your own time. What's the best email to send it to?",
                    "I'll keep it to 2 minutes. You can watch it between jobs. What email works?"
                ],
                follow_up_action="send_email",
                success_rate=0.0
            ),
            ObjectionType.HAS_AGENCY: ObjectionResponse(
                objection_type=ObjectionType.HAS_AGENCY,
                trigger_phrases=["have an agency", "already have someone", "working with agency", "got a guy", "marketing team handles it"],
                responses=[
                    "Great — most of our clients do too. We plug the specific tracking/technical gaps agencies often miss. Happy to show you a 2-min audit of what's leaking.",
                    "That's perfect. We don't replace agencies — we fix the technical gaps they miss (tracking, schema, GBP). Want to see a 2-min audit?",
                    "Totally respect that. Most agencies focus on content, we fix the technical leaks. Let me send a 2-min audit so you can evaluate their work."
                ],
                follow_up_action="continue",
                success_rate=0.0
            ),
            ObjectionType.NOT_INTERESTED: ObjectionResponse(
                objection_type=ObjectionType.NOT_INTERESTED,
                trigger_phrases=["not interested", "no thanks", "don't need", "happy with current", "all good"],
                responses=[
                    "No worries at all. Just so you're aware, {competitor} is currently ranking above you for '{service}'. Would you still like to see the video?",
                    "Totally respect that. Just so you know, {competitor} is showing up above you for '{service} in {city}'. Still want the 2-min video?",
                    "Fair enough. Just so you're aware, you're missing from the map pack for '{service} in {city}'. Want the video anyway?"
                ],
                follow_up_action="continue",
                success_rate=0.0
            ),
            ObjectionType.SEND_EMAIL: ObjectionResponse(
                objection_type=ObjectionType.SEND_EMAIL,
                trigger_phrases=["send me an email", "email me", "send it over", "put it in email"],
                responses=[
                    "Sure thing — I'll include the video so it's actually useful to you. What's the best email?",
                    "Absolutely. I'll send the video audit with the comparison. What email should I use?",
                    "Sure thing — I'll send the 2-min video audit. What's the best address?"
                ],
                follow_up_action="send_email",
                success_rate=0.0
            ),
            ObjectionType.HAS_MARKETING: ObjectionResponse(
                objection_type=ObjectionType.HAS_MARKETING,
                trigger_phrases=["have marketing", "do marketing", "marketing team", "in-house marketing"],
                responses=[
                    "That's great! Most of our clients have marketing teams too. We fix the technical gaps (tracking, schema, GBP) that marketing teams don't touch. Want a 2-min audit?",
                    "Great! We don't replace marketing — we fix the technical leaks (tracking, GBP, schema) that marketing can't fix. Want a 2-min audit?",
                    "Perfect. Most marketing teams don't handle technical SEO/GBP. We fill that gap. Want a 2-min audit?"
                ],
                follow_up_action="continue",
                success_rate=0.0
            ),
            ObjectionType.BUDGET: ObjectionResponse(
                objection_type=ObjectionType.BUDGET,
                trigger_phrases=["no budget", "too expensive", "can't afford", "budget tight", "cost too much"],
                responses=[
                    "The audit is completely free — no cost at all. If we find issues, the fix starts at £1,800 for 3 months. Want to see the free audit first?",
                    "Totally understand. The audit is free. If we find issues, the Local SEO fix is £1,800 for 3 months with a 7-day discount. Want the free audit first?",
                    "No pressure on budget. The video audit is free. If you like what you see, we can discuss options. Fair?"
                ],
                follow_up_action="continue",
                success_rate=0.0
            ),
            ObjectionType.NEED_APPROVAL: ObjectionResponse(
                objection_type=ObjectionType.NEED_APPROVAL,
                trigger_phrases=["need to ask", "ask my partner", "check with boss", "need approval", "run it by"],
                responses=[
                    "Totally get it. Can I send the video to you and your partner/boss? That way you both see the same thing.",
                    "Absolutely. I'll send the video to both emails so you can review together. What's the second email?",
                    "Makes sense. I'll send it to both addresses so you can decide together. What's the other email?"
                ],
                follow_up_action="send_email",
                success_rate=0.0
            ),
            ObjectionType.CALLBACK: ObjectionResponse(
                objection_type=ObjectionType.CALLBACK,
                trigger_phrases=["call back", "call me later", "call back tomorrow", "better time"],
                responses=[
                    "Sure thing. When's a good time? I'll put it in my calendar for {time}.",
                    "Absolutely. What time works? Morning or afternoon?",
                    "No problem. What day/time works best? I'll set a reminder."
                ],
                follow_up_action="schedule_callback",
                success_rate=0.0
            )
        },
        closing_template="Thanks for your time, {contact_name}. I'll send that video to {email} right after this call. If you have any questions, just reply to the email. Have a great day!",
        voicemail_template="Hi {contact_name}, it's Alex from Raw Ideas. I noticed {business_name} is missing from the local map pack for '{service} in {city}' — I made a quick 2-minute video showing you why and how to fix it. Call me back or check your email for the video. Thanks!",
        metadata={"created": "2026-12-09", "author": "Raw Ideas", "target_niche": ["dental_practice", "legal_solicitors", "trades_construction"]}
    )
    
    def __init__(self, script_path: Optional[str] = None):
        self.script_path = Path(script_path) if script_path else Path("scripts/call_script.json")
        self.script = self._load_script()
        self.call_stats = {
            "total_calls": 0,
            "conversations": 0,
            "objections_handled": {},
            "emails_sent": 0,
            "callbacks_scheduled": 0,
            "audits_sent": 0
        }
    
    def _load_script(self) -> CallScript:
        if self.script_path.exists():
            with open(self.script_path, 'r') as f:
                data = json.load(f)
                # Convert dict back to CallScript object
                return self._dict_to_script(data)
        return self.DEFAULT_SCRIPT
    
    def _dict_to_script(self, data: Dict) -> CallScript:
        # Convert dict back to CallScript
        objections = {}
        for k, v in data.get('objection_responses', {}).items():
            if isinstance(k, str):
                k = ObjectionType(k)
            objections[k] = ObjectionResponse(**v) if isinstance(v, dict) else v
        return CallScript(
            name=data.get('name', 'Default'),
            version=data.get('version', '1.0'),
            opening=data.get('opening', ''),
            hook_template=data.get('hook_template', ''),
            offer_template=data.get('offer_template', ''),
            objection_responses=objections,
            closing_template=data.get('closing_template', ''),
            voicemail_template=data.get('voicemail_template', ''),
            metadata=data.get('metadata', {})
        )
    
    def save_script(self) -> None:
        """Save current script to JSON file."""
        self.script_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            'name': self.script.name,
            'version': self.script.version,
            'opening': self.script.opening,
            'hook_template': self.script.hook_template,
            'offer_template': self.script.offer_template,
            'objection_responses': {
                k.value: {
                    'objection_type': v.objection_type.value,
                    'trigger_phrases': v.trigger_phrases,
                    'responses': v.responses,
                    'follow_up_action': v.follow_up_action,
                    'success_rate': v.success_rate
                }
                for k, v in self.script.objection_responses.items()
            },
            'closing_template': self.script.closing_template,
            'voicemail_template': self.script.voicemail_template,
            'metadata': self.script.metadata
        }
        with open(self.script_path, 'w') as f:
            json.dump(data, f, indent=2)
    
    def get_opening(self, contact_name: str, business_name: str) -> str:
        return self.script.opening.format(
            contact_name=contact_name,
            business_name=business_name
        )
    
    def get_hook(self, missing_elements: str, service: str, city: str, competitor: str) -> str:
        return self.script.hook_template.format(
            missing_elements=missing_elements,
            service=service,
            city=city,
            competitor=competitor
        )
    
    def get_offer(self) -> str:
        return self.script.offer_template
    
    def get_voicemail(self, contact_name: str, business_name: str, service: str, city: str) -> str:
        return self.script.voicemail_template.format(
            contact_name=contact_name,
            business_name=business_name,
            service=service,
            city=city
        )
    
    def get_closing(self, contact_name: str, email: str) -> str:
        return self.script.closing_template.format(
            contact_name=contact_name,
            email=email
        )
    
    def handle_objection(self, objection_text: str, context: Dict[str, str]) -> tuple:
        """
        Match objection to type and return appropriate response.
        Returns: (response, follow_up_action, objection_type)
        """
        objection_lower = objection_text.lower()
        
        for obj_type, obj_response in self.script.objection_responses.items():
            for phrase in obj_response.trigger_phrases:
                if phrase.lower() in objection_lower:
                    # Select random response
                    response = random.choice(obj_response.responses)
                    
                    # Format with context
                    formatted = response.format(
                        competitor=context.get('competitor', 'a competitor'),
                        service=context.get('service', 'your service'),
                        city=context.get('city', 'your city'),
                        time=context.get('time', 'a good time')
                    )
                    
                    # Track objection
                    self.call_stats['objections_handled'][obj_type.value] = \
                        self.call_stats['objections_handled'].get(obj_type.value, 0) + 1
                    
                    return formatted, obj_response.follow_up_action, obj_type
        
        # Default: no matching objection
        return "I understand. Let me send you the video audit anyway — it's free and might be useful. What's the best email?", "send_email", None
    
    def get_voicemail(self, contact_name: str, business_name: str, service: str, city: str) -> str:
        return self.script.voicemail_template.format(
            contact_name=contact_name,
            business_name=business_name,
            service=service,
            city=city
        )
    
    def record_call(self, outcome: str, duration_seconds: int = 0) -> None:
        self.call_stats['total_calls'] += 1
        if outcome == 'conversation':
            self.call_stats['conversations'] += 1
    
    def record_email_sent(self):
        self.call_stats['emails_sent'] += 1
    
    def record_callback_scheduled(self):
        self.call_stats['callbacks_scheduled'] += 1
    
    def record_audit_sent(self):
        self.call_stats['audits_sent'] += 1
    
    def get_stats(self) -> Dict:
        return self.call_stats.copy()
    
    def reset_stats(self):
        self.call_stats = {
            "total_calls": 0,
            "conversations": 0,
            "objections_handled": {},
            "emails_sent": 0,
            "callbacks_scheduled": 0,
            "audits_sent": 0
        }


# Global instance
_script_engine = None

def get_script_engine(script_path: Optional[str] = None) -> CallScriptEngine:
    global _script_engine
    if _script_engine is None:
        _script_engine = CallScriptEngine(script_path)
    return _script_engine