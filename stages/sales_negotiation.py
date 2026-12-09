"""
Sales Negotiation - Skill for handling sales negotiations, objections and closing.
Compiled from SPIN/Sandler/Challenger methodologies.
"""

from typing import Dict, List, Any
from dataclasses import dataclass
from enum import Enum

from config_loader import load_config


class ObjectionType(Enum):
    PRICE = "price"
    NEED = "need"
    TRUST = "trust"
    TIMING = "timing"
    AUTHORITY = "authority"
    COMPETITOR = "competitor"
    FEATURE = "feature"
    RISK = "risk"


@dataclass
class ObjectionHandler:
    """Handles specific sales objections with proven responses."""
    objection_type: ObjectionType
    trigger_phrases: List[str]
    responses: List[str]
    follow_up_questions: List[str]
    next_step: str


@dataclass
class NegotiationStrategy:
    """Sales negotiation strategy based on situation."""
    name: str
    description: str
    when_to_use: str
    key_tactics: List[str]
    scripts: List[str]


class SalesNegotiation:
    """
    Sales Negotiation compiled into a skill: rapport, qualification,
    methodologies (SPIN/Sandler/Challenger), pricing/value, objection handling,
    closing, negotiation, follow-up.
    """

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.objection_handlers = self._initialize_objection_handlers()

    def _initialize_objection_handlers(self) -> Dict[str, Dict]:
        """Initialize objection handlers with proven responses."""
        return {
            "price": {
                "trigger_phrases": [
                    "too expensive", "can't afford", "budget", "cost too much",
                    "too expensive", "too pricey", "can't justify the cost"
                ],
                "responses": [
                    "I understand budget is a concern. Let me show you the ROI - most clients see a return within 3-6 months.",
                    "I understand budget is tight. Let's look at the cost of NOT fixing this - how much is each lost lead worth to you?",
                    "I understand budget is a concern. Many of our clients started with our free diagnostic and saw ROI within 3-6 months.",
                ],
                "follow_up_questions": [
                    "What's your current cost per lead?",
                    "How many leads are you losing each month?",
                    "What's your target ROI?"
                ],
                "next_step": "Offer diagnostic/audit to quantify potential savings"
            },
            "need": {
                "trigger_phrases": [
                    "we're fine", "we don't need this", "we're good",
                    "not a priority", "not a priority right now"
                ],
                "responses": [
                    "I understand. Many of our clients felt the same until they saw how much they were losing. Let me show you the data.",
                    "I understand. Most of our clients thought they were fine until we showed them what they were missing. Can I share what we found?",
                    "I understand. Most businesses don't realize they're losing leads until we show them the data. Can I show you what we found?"
                ],
                "follow_up_questions": [
                    "When was the last time you reviewed your conversion rates?",
                    "How do you currently track where leads come from?",
                    "What's your target for new clients this quarter?"
                ],
                "next_step": "Offer free diagnostic audit"
            },
            "trust": {
                "trigger_phrases": [
                    "don't know you", "never heard of you", "why should I trust you",
                    "why should I work with you", "why choose you"
                ],
                "responses": [
                    "That's fair. Let me share some case studies from similar businesses we've helped.",
                    "I understand trust is earned. Let me share some case studies from similar businesses.",
                    "I understand. Let me share some case studies and references from similar businesses."
                ],
                "follow_up_questions": [
                    "What's most important to you when choosing a provider?",
                    "What's been your experience with previous providers?"
                ],
                "next_step": "Share case studies and case studies"
            },
            "timing": {
                "trigger_phrases": [
                    "not now", "too busy", "later", "maybe later",
                    "not a good time", "call me back later"
                ],
                "responses": [
                    "I understand timing is important. When would be a better time?",
                    "I understand timing is everything. When would be a better time to discuss?",
                    "I understand timing is everything. When would be a better time to discuss this?"
                ],
                "follow_up_questions": [
                    "When would be a better time to discuss?",
                    "What's a good time for you?",
                    "When would be a good time to follow up?"
                ],
                "next_step": "Schedule callback at agreed time"
            },
            "authority": {
                "trigger_phrases": [
                    "need to ask my boss", "need to check with",
                    "need to discuss with", "need to run it by",
                    "not the decision maker"
                ],
                "responses": [
                    "I understand. Let me show you a summary you can share with your partner/boss.",
                    "I understand. Let me give you something to share with your partner.",
                    "I understand. Let me send you a summary you can share."
                ],
                "follow_up_questions": [
                    "Who else is involved in the decision?",
                    "Who's involved in the decision-making process?",
                    "Who else needs to be involved in this decision?"
                ],
                "next_step": "Send summary/deck for sharing with decision maker"
            },
            "competitor": {
                "trigger_phrases": [
                    "we already have", "already have an agency", "already working with",
                    "already using", "already using someone", "already have someone"
                ],
                "responses": [
                    "Great - most of our clients do too. We plug the specific tracking/technical gaps agencies often miss.",
                    "Great - most of our clients already have an agency. We plug the specific gaps they miss.",
                    "Great - many of our clients already have agencies. We complement what they do by filling specific gaps."
                ],
                "follow_up_questions": [
                    "What's working well with your current agency?",
                    "What would you like them to do differently?",
                    "What would you change if you could?"
                ],
                "next_step": "Offer to show specific gaps competitors miss"
            },
            "feature": {
                "trigger_phrases": [
                    "don't need that", "don't need that feature",
                    "don't need server-side tracking", "don't need local SEO"
                ],
                "responses": [
                    "I understand. Let me show you what you're missing out on.",
                    "I understand. Let me show you what competitors are doing that you're not.",
                    "I understand. Let me show you what your competitors are doing differently."
                ],
                "follow_up_questions": [
                    "What's most important to you when choosing a provider?",
                    "What's most important when choosing a provider?"
                ],
                "next_step": "Show competitor comparison"
            },
            "risk": {
                "trigger_phrases": [
                    "risky", "risky", "scared", "worried", "concerned",
                    "worried about", "concerned about"
                ],
                "responses": [
                    "I understand. Let me show you how we minimize risk.",
                    "I understand. Let me show you how we minimize risk for our clients.",
                    "I understand. Let me show you how we reduce risk for our clients."
                ],
                "follow_up_questions": [
                    "What's your biggest concern?",
                    "What's your biggest concern?"
                ],
                "next_step": "Provide case studies and guarantees"
            }
        }

    def handle_objection(self, objection_text: str, context: Dict) -> Dict:
        """Handle an objection with appropriate response."""
        objection_lower = objection_text.lower()
        matched_type = None
        matched_response = None
        
        for obj_type, handler in self.objection_handlers.items():
            for phrase in handler['trigger_phrases']:
                if phrase in objection_lower:
                    objection_type = obj_type
                    matched_type = obj_type
                    response = self._get_random_response(handler['responses'])
                    follow_up_questions = handler.get('follow_up_questions', [])
                    next_step = handler.get('next_step', '')
                    break
        
        if not matched_type:
            # Default response
            response = "I understand your concern. Let me address that specifically."
            objection_type = "general"
            follow_up_questions = []
            next_step = "Continue conversation"
        
        return {
            "objection": objection_text,
            "objection_type": objection_type,
            "response": response,
            "follow_up_questions": follow_up_questions,
            "next_step": next_step,
            "timestamp": "now"  # Would be timestamp in production
        }

    def _get_random_response(self, responses: List[str]) -> str:
        """Get a random response from a list."""
        import random
        return responses[0] if responses else "I understand your concern."

    def get_all_objection_handlers(self) -> Dict:
        """Get all objection handlers."""
        return self.objection_handlers


class SalesNegotiationEngine:
    """
    Full sales negotiation engine combining objection handling,
    negotiation strategies and closing techniques.
    """
    
    def __init__(self, config: Dict = None):
        self.config = config or load_config()
        self.objection_handler = SalesNegotiation(config)
        self.negotiation_strategies = self._init_negotiation_strategies()
        self.closing_techniques = self._init_closing_techniques()
    
    def _init_negotiation_strategies(self) -> Dict:
        """Initialize negotiation strategies."""
        return {
            "challenger": {
                "name": "Challenger Sales",
                "description": "Teach, tailor, take control approach",
                "when_to_use": "When client needs education about their problem",
                "key_tactics": [
                    "Teach something new about their problem",
                    "Tailor message to their specific situation",
                    "Take control of the conversation"
                ]
            },
            "sandler": {
                "name": "Sandler Sales",
                "description": "Pain-focused qualification approach",
                "when_to_use": "When you need to qualify pain before presenting solution",
                "key_tactics": [
                    "Focus on pain and cost of inaction",
                    "Qualify before presenting solution",
                    "Don't present until pain is established"
                ]
            },
            "spin": {
                "name": "SPIN Selling",
                "description": "Situation, Problem, Implication, Need-payoff",
                "when_to_use": "When you need to understand customer situation deeply",
                "key_tactics": [
                    "Situation questions - understand current state",
                    "Problem questions - identify problems",
                    "Implication questions - explore consequences",
                    "Need-payoff questions - establish value of solution"
                ]
            }
        }
    
    def _init_closing_techniques(self) -> Dict:
        """Initialize closing techniques."""
        return {
            "assumptive_close": {
                "name": "Assumptive Close",
                "description": "Assume the sale is made",
                "when_to_use": "When prospect shows strong interest",
                "script": "Great, let's get you started. I'll send over the agreement."
            },
            "alternative_close": {
                "name": "Alternative Close",
                "description": "Offer two choices, both leading to sale",
                "when_to_use": "When prospect is close but hesitant",
                "script": "Would you prefer the 3-month or 6-month package?"
            },
            "summary_close": {
                "name": "Summary Close",
                "description": "Summarize benefits and ask for decision",
                "when_to_use": "After presenting full value proposition",
                "script": "So to summarize: we'll fix your tracking, get you in the map pack and you'll see more new leads. Shall we get started?"
            },
            "urgency_close": {
                "name": "Urgency Close",
                "description": "Create urgency to act now",
                "when_to_use": "When prospect is interested but delaying",
                "script": "I have one slot left this week for the free audit. Can I book you in?"
            }
        }
    
    def handle_objection(self, objection_text: str, context: Dict) -> Dict:
        """Handle an objection using the objection handler."""
        return self.objection_handler.handle_objection(objection_text, context)
    
    def get_objection_handler(self, objection_type: str) -> Dict:
        """Get objection handler for specific type."""
        return self.objection_handler.objection_handlers.get(objection_type, {})
    
    def get_negotiation_strategies(self) -> Dict:
        """Get all negotiation strategies."""
        return self.negotiation_strategies
    
    def get_closing_techniques(self) -> Dict:
        """Get all closing techniques."""
        return self.closing_techniques
    
    def generate_negotiation_script(self, lead_data: Dict, objection_type: str = None) -> Dict:
        """Generate a complete negotiation script."""
        company_name = lead_data.get('company_name', 'Business')
        contact_person = lead_data.get('contact_person', 'Business Owner')
        city = lead_data.get('city', 'Unknown')
        vertical = lead_data.get('vertical', 'business')
        
        return {
            'lead_id': lead_data.get('lead_id', ''),
            'company_name': company_name,
            'contact_name': contact_person,
            'city': city,
            'vertical': vertical,
            'opening': f"Hi {contact_person}, this is Alex from Raw Ideas. I noticed your {vertical} in {city} is missing from the local map pack.",
            'hook': f"I noticed your {vertical} in {city} is missing from the local map pack for 'local search'.",
            'offer': "We help clinics fix exactly that - tracking where leads drop off and getting the map pack working.",
            'objection_handlers': self.objection_handler.objection_handlers,
            'closing_techniques': self.closing_techniques,
            'next_step': "Schedule a 15-minute diagnostic call"
        }