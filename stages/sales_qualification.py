"""
Sales Qualification - Help qualify sales leads effectively.
Qualify leads effectively using qualification frameworks (SPIN, BANT, MEDDIC).
"""

from typing import Dict, Any
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class QualificationScore:
    """Qualification score for a lead."""
    total_score: int = 0
    max_score: int = 100
    qualification_level: str = "unknown"  # hot, warm, cold, disqualified
    recommendation: str = ""
    factors: Dict[str, int] = None
    details: Dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        if self.factors is None:
            self.factors = {}


class SalesQualification:
    """
    Help users qualify sales leads effectively using qualification frameworks
    (SPIN, BANT, MEDDIC).
    """

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.qualification_frameworks = {
            'BANT': self._bant_framework,
            'MEDDIC': self._meddic_framework,
            'SPIN': self._spin_framework,
        }

    def qualify_lead(self, lead: Dict[str, Any], framework: str = 'BANT') -> Dict:
        """
        Qualify a lead using specified framework.

        Args:
            lead: Lead data dictionary
            framework: Qualification framework (BANT, MEDDIC, SPIN)

        Returns:
            Qualification score and details
        """
        framework_func = self.qualification_frameworks.get(framework, self._bant_framework)
        result = framework_func(lead)

        qualification = {
            'lead_id': lead.get('lead_id', ''),
            'company_name': lead.get('company_name', ''),
            'framework': framework,
            'score': result['score'],
            'max_score': result['max_score'],
            'qualification_level': result['priority_tier'],
            'recommendation': result['recommendation'],
            'factors': result['factors'],
            'details': result.get('details', {}),
            'assessed_at': datetime.now().isoformat()
        }

        return qualification

    def _bant_framework(self, lead: Dict) -> Dict:
        """BANT qualification: Budget, Authority, Need, Timing."""
        score = 0
        max_score = 100
        factors = {}
        details = {}

        # Budget (25 points)
        budget_score = self._score_budget(lead)
        factors['budget'] = budget_score
        details['budget'] = self._budget_reasoning(lead)

        # Authority (25 points)
        authority_score = self._score_authority(lead)
        factors['authority'] = authority_score
        details['authority'] = self._authority_reasoning(lead)

        # Need (25 points)
        need_score = self._score_need(lead)
        factors['need'] = need_score
        details['need'] = self._need_reasoning(lead)

        # Timing (25 points)
        timing_score = self._score_timing(lead)
        factors['timing'] = timing_score
        details['timing'] = self._timing_reasoning(lead)

        total = budget_score + authority_score + need_score + timing_score

        return {
            'score': total,
            'max_score': max_score,
            'priority_tier': self._classify_tier(total, max_score),
            'factors': factors,
            'details': details,
            'recommendation': self._get_recommendation(total, max_score)
        }

    def _meddic_framework(self, lead: Dict) -> Dict:
        """MEDDIC qualification: Metrics, Economic buyer, Decision criteria, Decision process, Identify pain, Champion."""
        score = 0
        max_score = 100
        factors = {}
        details = {}

        # Metrics (20%)
        metrics_score = self._score_metrics(lead)
        factors['metrics'] = metrics_score
        details['metrics'] = self._metrics_reasoning(lead)

        # Economic buyer (20%)
        economic_buyer_score = self._score_economic_buyer(lead)
        factors['economic_buyer'] = economic_buyer_score
        details['economic_buyer'] = self._economic_buyer_reasoning(lead)

        # Decision criteria (20%)
        decision_criteria_score = self._score_decision_criteria(lead)
        factors['decision_criteria'] = decision_criteria_score
        details['decision_criteria'] = self._decision_criteria_reasoning(lead)

        # Decision process (20%)
        decision_process_score = self._score_decision_process(lead)
        factors['decision_process'] = decision_process_score
        details['decision_process'] = self._decision_process_reasoning(lead)

        # Identify pain (20%)
        pain_score = self._score_pain(lead)
        factors['pain'] = pain_score
        details['pain'] = self._pain_reasoning(lead)

        # Champion (20%)
        champion_score = self._score_champion(lead)
        factors['champion'] = champion_score
        details['champion'] = self._champion_reasoning(lead)

        total = sum(factors.values())

        return {
            'score': total,
            'max_score': max_score,
            'priority_tier': self._classify_tier(total, max_score),
            'factors': factors,
            'details': details,
            'recommendation': self._get_recommendation(total, max_score)
        }

    def _spin_framework(self, lead: Dict) -> Dict:
        """SPIN qualification: Situation, Problem, Implication, Need-payoff."""
        score = 0
        max_score = 100
        factors = {}
        details = {}

        # Situation (25%)
        situation_score = self._score_situation(lead)
        factors['situation'] = situation_score
        details['situation'] = self._situation_reasoning(lead)

        # Problem (25%)
        problem_score = self._score_problem(lead)
        factors['problem'] = problem_score
        details['problem'] = self._problem_reasoning(lead)

        # Implication (25%)
        implication_score = self._score_implication(lead)
        factors['implication'] = implication_score
        details['implication'] = self._implication_reasoning(lead)

        # Need-payoff (25%)
        need_payoff_score = self._score_need_payoff(lead)
        factors['need_payoff'] = need_payoff_score
        details['need_payoff'] = self._need_payoff_reasoning(lead)

        total = sum(factors.values())

        return {
            'score': total,
            'max_score': max_score,
            'priority_tier': self._classify_tier(total, max_score),
            'factors': factors,
            'details': details,
            'recommendation': self._get_recommendation(total, max_score)
        }

    def _score_budget(self, lead: Dict) -> int:
        """Score budget based on company size, vertical, etc."""
        # Heuristic: larger companies have more budget
        company_type = lead.get('company_type_note', '').lower()
        vertical = lead.get('vertical', '').lower()
        company_size = lead.get('employee_count', 0)  # May not be available

        score = 0
        if company_type in ['ltd', 'limited', 'plc']:
            score += 10
        if vertical in ['healthcare_clinic', 'legal_solicitors', 'aesthetics_medspa']:
            score += 10
        if '£' in str(lead.get('recommended_raw_ideas_offer', '')):
            score += 5

        return min(score, 25)

    def _score_authority(self, lead: Dict) -> int:
        """Score decision-maker authority."""
        contact_person = lead.get('contact_person', '')
        contact_person_not_unverified = contact_person not in ['UNVERIFIED', None, '']
        score = 0
        if contact_person and contact_person != 'UNVERIFIED':
            score += 25
        return score

    def _score_need(self, lead: Dict) -> int:
        """Score need based on pains and complaints."""
        pains = lead.get('top_immediate_pains', [])
        complaint = lead.get('complaint_or_friction_summary', '')
        score = 0
        if pains:
            score += 15
        if complaint:
            score += 10
        return score

    def _score_timing(self, lead: Dict) -> int:
        """Score timing based on urgency signals."""
        # Hard to determine without more info, return moderate score
        return 15

    def _score_metrics(self, lead: Dict) -> int:
        """Score metrics availability."""
        # Check if we have metrics data
        return 10  # Default moderate score

    def _score_economic_buyer(self, lead: Dict) -> int:
        """Score economic buyer availability."""
        contact_person = lead.get('contact_person', '')
        return 20 if contact_person and contact_person != 'UNVERIFIED' else 0

    def _score_decision_criteria(self, lead: Dict) -> int:
        """Score decision criteria clarity."""
        return 10  # Default moderate score

    def _score_decision_process(self, lead: Dict) -> int:
        """Score decision process clarity."""
        return 10  # Default moderate score

    def _score_pain(self, lead: Dict) -> int:
        """Score pain level."""
        pains = lead.get('top_immediate_pains', [])
        complaint = lead.get('complaint_or_friction_summary', '')
        score = 0
        if pains:
            score += 10
        if complaint:
            score += 10
        return score

    def _score_champion(self, lead: Dict) -> int:
        """Score champion availability."""
        contact_person = lead.get('contact_person', '')
        return 20 if contact_person and contact_person != 'UNVERIFIED' else 0

    def _score_situation(self, lead: Dict) -> int:
        """Score situation understanding."""
        return 10  # Default moderate score

    def _score_problem(self, lead: Dict) -> int:
        """Score problem identification."""
        pains = lead.get('top_immediate_pains', [])
        return 10 if pains else 0

    def _score_implication(self, lead: Dict) -> int:
        """Score implication understanding."""
        return 10  # Default moderate score

    def _score_need_payoff(self, lead: Dict) -> int:
        """Score need-payoff understanding."""
        return 10  # Default moderate score

    def _classify_tier(self, score: int, max_score: int) -> str:
        """Classify lead tier based on score."""
        percentage = (score / max_score) * 100 if max_score > 0 else 0
        if percentage >= 75:
            return 'A_HOT_FAST_CLOSE'
        elif percentage >= 50:
            return 'B_WARM_NURTURE'
        elif percentage >= 30:
            return 'C_LOW_FIT_SKIP'
        else:
            return 'D_DO_NOT_PURSUE'

    def _get_recommendation(self, score: int, max_score: int) -> str:
        """Get recommendation based on score."""
        percentage = (score / max_score) * 100 if max_score > 0 else 0
        if percentage >= 75:
            return "Hot lead - prioritize for immediate outreach"
        elif percentage >= 50:
            return "Warm lead - nurture and follow up"
        elif percentage >= 30:
            return "Low fit - consider skipping or long-term nurture"
        else:
            return "Not a good fit - do not pursue"

    def _budget_reasoning(self, lead: Dict) -> str:
        return "Based on company type and vertical"

    def _authority_reasoning(self, lead: Dict) -> str:
        contact_person = lead.get('contact_person', '')
        return f"Contact person: {contact_person if contact_person and contact_person != 'UNVERIFIED' else 'Not available'}"

    def _need_reasoning(self, lead: Dict) -> str:
        pains = lead.get('top_immediate_pains', [])
        return f"Pains identified: {', '.join(pains) if pains else 'None identified'}"

    def _timing_reasoning(self, lead: Dict) -> str:
        return "Timing score based on available signals"

    def _metrics_reasoning(self, lead: Dict) -> str:
        return "Metrics availability based on available data"

    def _economic_buyer_reasoning(self, lead: Dict) -> str:
        contact_person = lead.get('contact_person', '')
        return f"Contact person: {contact_person if contact_person and contact_person != 'UNVERIFIED' else 'Not available'}"

    def _decision_criteria_reasoning(self, lead: Dict) -> str:
        return "Decision criteria based on available data"

    def _decision_process_reasoning(self, lead: Dict) -> str:
        return "Decision process based on available data"

    def _pain_reasoning(self, lead: Dict) -> str:
        pains = lead.get('top_immediate_pains', [])
        return f"Pains: {', '.join(pains) if pains else 'None identified'}"

    def _champion_reasoning(self, lead: Dict) -> str:
        contact_person = lead.get('contact_person', '')
        return f"Champion: {contact_person if contact_person and contact_person != 'UNVERIFIED' else 'Not available'}"

    def _situation_reasoning(self, lead: Dict) -> str:
        return "Situation based on available data"

    def _problem_reasoning(self, lead: Dict) -> str:
        pains = lead.get('top_immediate_pains', [])
        return f"Pains: {', '.join(pains) if pains else 'None identified'}"

    def _implication_reasoning(self, lead: Dict) -> str:
        return "Implication based on pains and vertical"

    def _need_payoff_reasoning(self, lead: Dict) -> str:
        return "Need-payoff based on pains and service angles"


# Global instance
_qualifier = None

def get_qualifier(config: Dict[str, Any] = None) -> SalesQualification:
    global _qualifier
    if _qualifier is None:
        _qualifier = SalesQualification(config)
    return _qualifier