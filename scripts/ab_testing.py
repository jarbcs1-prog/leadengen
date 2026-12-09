"""
A/B Testing Framework for Script Variants
Manages A/B tests for call scripts, email templates and outreach strategies.
"""
import json
import random
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Any, Dict, Tuple
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from collections import defaultdict
import math
from config_loader import load_config


class ExperimentStatus(Enum):
    DRAFT = "draft"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class VariantType(Enum):
    CONTROL = "control"
    TREATMENT = "treatment"


@dataclass
class ExperimentVariant:
    id: str
    name: str
    type: VariantType
    content: Dict[str, Any]  # Script/email content
    weight: float = 1.0  # Traffic allocation
    metadata: Dict = field(default_factory=dict)


@dataclass
class Experiment:
    id: str
    name: str
    description: str
    status: ExperimentStatus
    variants: List[ExperimentVariant]
    primary_metric: str  # 'reply_rate', 'meeting_rate', 'open_rate', 'click_rate'
    minimum_sample_size: int = 100
    confidence_level: float = 0.95
    minimum_effect_size: float = 0.10  # 10% relative improvement
    max_duration_days: int = 30
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    metadata: Dict = field(default_factory=dict)
    
    def get_variant(self, variant_id: str) -> Optional['ExperimentVariant']:
        for v in self.variants:
            if v.id == variant_id:
                return v
        return None
    
    def get_control(self) -> Optional['ExperimentVariant']:
        for v in self.variants:
            if v.type == VariantType.CONTROL:
                return v
        return None
    
    def get_treatments(self) -> List['ExperimentVariant']:
        return [v for v in self.variants if v.type == VariantType.TREATMENT]


@dataclass
class ExperimentResult:
    experiment_id: str
    variant_id: str
    participant_id: str
    outcome: Dict[str, Any]  # {metric: value}
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict = field(default_factory=dict)


@dataclass
class ExperimentSummary:
    experiment_id: str
    variant_id: str
    variant_name: str
    sample_size: int
    conversions: int
    conversion_rate: float
    confidence_interval: Tuple[float, float]
    p_value: float
    is_significant: bool
    relative_improvement: float


class ABTestingEngine:
    """Manages A/B tests for scripts, emails and outreach strategies."""
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or load_config()
        self.storage_path = Path("ab_tests.json")
        self.experiments: Dict[str, Experiment] = {}
        self.results: List[ExperimentResult] = []
        self._load()
        
        # Assignment cache for consistent user assignment
        self._assignment_cache: Dict[str, str] = {}  # participant_id -> variant_id
    
    def _load(self):
        if Path("ab_tests.json").exists():
            with open("ab_tests.json", 'r') as f:
                data = json.load(f)
                for exp_data in data.get('experiments', []):
                    exp = Experiment(**exp_data)
                    exp.started_at = datetime.fromisoformat(exp_data['started_at']) if exp_data.get('started_at') else None
                    exp.ended_at = datetime.fromisoformat(exp_data['ended_at']) if exp_data.get('ended_at') else None
                    exp.created_at = datetime.fromisoformat(exp_data['created_at'])
                    exp.variants = [ExperimentVariant(**v) for v in exp_data['variants']]
                    self.experiments[exp.id] = exp
                
                for result_data in data.get('results', []):
                    result = ExperimentResult(**result_data)
                    result.timestamp = datetime.fromisoformat(result_data['timestamp'])
                    self.results.append(result)
    
    def _save(self):
        data = {
            'experiments': [],
            'results': []
        }
        for exp in self.experiments.values():
            exp_data = asdict(exp)
            exp_data['status'] = getattr(exp.status, 'value', exp.status)
            exp_data['started_at'] = exp.started_at.isoformat() if exp.started_at else None
            exp_data['ended_at'] = exp.ended_at.isoformat() if exp.ended_at else None
            exp_data['created_at'] = exp.created_at.isoformat()
            exp_data['variants'] = [asdict(v) for v in exp.variants]
            for v_data in exp_data['variants']:
                v_data['type'] = getattr(v_data['type'], 'value', v_data['type'])
            data['experiments'].append(exp_data)
        
        for result in self.results:
            result_data = asdict(result)
            result_data['timestamp'] = result.timestamp.isoformat()
            data['results'].append(result_data)
        
        with open("ab_tests.json", 'w') as f:
            json.dump(data, f, indent=2)
    
    def create_experiment(self, name: str, description: str, variants: List[Dict],
                          primary_metric: str = 'reply_rate',
                          minimum_sample_size: int = 100,
                          confidence_level: float = 0.95,
                          minimum_effect_size: float = 0.10,
                          max_duration_days: int = 30) -> Experiment:
        """Create a new A/B test experiment."""
        # Validate variants
        if len(variants) < 2:
            raise ValueError("Need at least 2 variants (control + at least 1 treatment)")
        
        control_count = sum(1 for v in variants if v.get('type') == 'control')
        if control_count != 1:
            raise ValueError("Exactly 1 control variant required")
        
        # Validate weights sum to 1.0
        total_weight = sum(v.get('weight', 1.0) for v in variants)
        if abs(total_weight - 1.0) > 0.01:
            raise ValueError("Variant weights must sum to 1.0")
        
        experiment = Experiment(
            id=str(uuid.uuid4())[:8],
            name=name,
            description=description,
            status=ExperimentStatus.DRAFT,
            variants=[
                ExperimentVariant(
                    id=str(uuid.uuid4())[:8],
                    name=v['name'],
                    type=VariantType(v.get('type', 'treatment')),
                    content=v['content'],
                    weight=v.get('weight', 1.0),
                    metadata=v.get('metadata', {})
                )
                for v in variants
            ],
            primary_metric=primary_metric,
            minimum_sample_size=minimum_sample_size,
            confidence_level=confidence_level,
            minimum_effect_size=minimum_effect_size,
            max_duration_days=max_duration_days
        )
        
        self.experiments[experiment.id] = experiment
        self._save()
        return experiment
    
    def start_experiment(self, experiment_id: str) -> Experiment:
        """Start an experiment."""
        exp = self.experiments.get(experiment_id)
        if not exp:
            raise ValueError(f"Experiment {experiment_id} not found")
        if exp.status != ExperimentStatus.DRAFT:
            raise ValueError(f"Experiment is not in DRAFT status")
        
        exp.status = ExperimentStatus.RUNNING
        exp.started_at = datetime.now()
        self._save()
        return exp
    
    def assign_variant(self, experiment_id: str, participant_id: str) -> str:
        """Assign a participant to a variant (consistent assignment)."""
        exp = self.experiments.get(experiment_id)
        if not exp or exp.status != ExperimentStatus.RUNNING:
            raise ValueError("Experiment not running")
        
        # Check cache first
        cache_key = f"{experiment_id}:{participant_id}"
        if cache_key in self._assignment_cache:
            return self._assignment_cache[cache_key]
        
        # Weighted random assignment
        rand = random.random()
        cumulative = 0.0
        for variant in exp.variants:
            cumulative += variant.weight
            if rand <= cumulative:
                self._assignment_cache[cache_key] = variant.id
                return variant.id
        
        # Fallback to control
        control = exp.get_control()
        self._assignment_cache[cache_key] = control.id
        return control.id
    
    def record_result(self, experiment_id: str, participant_id: str, 
                      variant_id: str, outcome: Dict[str, Any]) -> ExperimentResult:
        """Record an experiment result."""
        exp = self.experiments.get(experiment_id)
        if not exp:
            raise ValueError(f"Experiment {experiment_id} not found")
        
        result = ExperimentResult(
            experiment_id=experiment_id,
            variant_id=variant_id,
            participant_id=participant_id,
            outcome=outcome,
            timestamp=datetime.now()
        )
        
        self.results.append(result)
        self._save()
        return result
    
    def get_results(self, experiment_id: str) -> List[ExperimentSummary]:
        """Get statistical analysis of experiment results."""
        exp = self.experiments.get(experiment_id)
        if not exp:
            raise ValueError(f"Experiment {experiment_id} not found")
        
        # Filter results for this experiment
        exp_results = [r for r in self.results if r.experiment_id == experiment_id]
        
        # Group by variant
        variant_results = defaultdict(list)
        for result in self.results:
            if result.experiment_id == experiment_id:
                variant_results[result.variant_id].append(result)
        
        summaries = []
        control = exp.get_control()
        control_results = variant_results.get(control.id, []) if control else []
        
        for variant in exp.variants:
            variant_results_list = variant_results.get(variant.id, [])
            n = len(variant_results_list)
            
            if n == 0:
                summaries.append(ExperimentSummary(
                    experiment_id=experiment_id,
                    variant_id=variant.id,
                    variant_name=variant.name,
                    sample_size=0,
                    conversions=0,
                    conversion_rate=0.0,
                    confidence_interval=(0.0, 0.0),
                    p_value=1.0,
                    is_significant=False,
                    relative_improvement=0.0
                ))
                continue
            
            # Calculate conversions based on primary metric
            primary_metric = exp.primary_metric
            conversions = sum(1 for r in variant_results_list 
                            if r.outcome.get(exp.primary_metric, 0) > 0)
            conversion_rate = conversions / n if n > 0 else 0.0
            
            # Confidence interval (Wilson score interval)
            ci = self._wilson_confidence_interval(
                sum(1 for r in variant_results_list if r.outcome.get(exp.primary_metric, 0) > 0),
                n
            )
            
            # Statistical significance (Chi-square or Z-test vs control)
            p_value = 1.0
            relative_improvement = 0.0
            if control and control_results:
                control_conversions = sum(1 for r in control_results 
                                        if r.outcome.get(exp.primary_metric, 0) > 0)
                control_rate = control_conversions / len(control_results) if control_results else 0
                variant_rate = conversions / n
                
                if control_rate > 0:
                    relative_improvement = (variant_rate - control_rate) / control_rate
                
                p_value = self._chi_square_test(
                    conversions, n - conversions,
                    control_conversions, len(control_results) - control_conversions
                )
            
            is_significant = p_value < (1 - exp.confidence_level)
            
            summaries.append(ExperimentSummary(
                experiment_id=experiment_id,
                variant_id=variant.id,
                variant_name=variant.name,
                sample_size=n,
                conversions=conversions,
                conversion_rate=conversion_rate,
                confidence_interval=ci,
                p_value=p_value,
                is_significant=is_significant,
                relative_improvement=relative_improvement
            ))
        
        return summaries
    
    def _wilson_confidence_interval(self, conversions: int, trials: int, 
                                     confidence: float = 0.95) -> Tuple[float, float]:
        """Wilson score interval for binomial proportion."""
        if trials == 0:
            return (0.0, 0.0)
        
        p = conversions / trials
        z = 1.96  # 95% CI
        
        denominator = 1 + 3.8416 / trials
        centre = (p + 1.9208 / trials) / (1 + 3.8416 / trials)
        half_width = 1.96 * math.sqrt((p * (1 - p) + 0.9604 / trials) / trials) / (1 + 3.8416 / trials)
        
        lower = max(0, centre - half_width)
        upper = min(1, centre + half_width)
        return (lower, upper)
    
    def _chi_square_test(self, a_conv: int, a_fail: int, 
                         b_conv: int, b_fail: int) -> float:
        """Chi-square test for independence."""
        # 2x2 contingency table
        #          Converted  Not Converted
        # A (control)  a_conv     a_fail
        # B (treatment) b_conv     b_fail
        
        a_total = a_conv + a_fail
        b_total = b_conv + b_fail
        total = a_total + b_total
        
        if total == 0:
            return 1.0
        
        # Expected values
        total_conv = a_conv + b_conv
        total_fail = a_fail + b_fail
        
        e_a_conv = a_total * (a_conv + b_conv) / total
        e_b_conv = b_total * (a_conv + b_conv) / total
        e_a_fail = a_total * (a_fail + b_fail) / total
        e_b_fail = b_total * (a_fail + b_fail) / total
        
        # Chi-square statistic
        chi2 = 0
        for obs, exp in [(a_conv, e_a_conv), (a_fail, e_a_fail), 
                         (b_conv, e_b_conv), (b_fail, e_b_fail)]:
            if exp > 0:
                chi2 += (obs - exp) ** 2 / exp
        
        # p-value from chi-square distribution (1 df)
        # Using approximation
        if chi2 < 0.001:
            return 1.0
        elif chi2 < 0.004:
            return 0.95
        elif chi2 < 0.02:
            return 0.90
        elif chi2 < 0.06:
            return 0.80
        elif chi2 < 0.15:
            return 0.70
        elif chi2 < 0.46:
            return 0.50
        elif chi2 < 1.07:
            return 0.30
        elif chi2 < 1.64:
            return 0.20
        elif chi2 < 2.71:
            return 0.10
        elif chi2 < 3.84:
            return 0.05
        elif chi2 < 5.41:
            return 0.02
        elif chi2 < 6.63:
            return 0.01
        else:
            return 0.001
    
    def stop_experiment(self, experiment_id: str, reason: str = "") -> Experiment:
        """Stop an experiment."""
        exp = self.experiments.get(experiment_id)
        if not exp:
            raise ValueError(f"Experiment {experiment_id} not found")
        if exp.status != ExperimentStatus.RUNNING:
            raise ValueError("Experiment not running")
        
        exp.status = ExperimentStatus.COMPLETED
        exp.ended_at = datetime.now()
        exp.metadata['stop_reason'] = reason
        self._save()
        return exp
    
    def pause_experiment(self, experiment_id: str) -> Experiment:
        exp = self.experiments.get(experiment_id)
        if not exp:
            raise ValueError(f"Experiment {experiment_id} not found")
        if exp.status != ExperimentStatus.RUNNING:
            raise ValueError("Experiment not running")
        
        exp.status = ExperimentStatus.PAUSED
        self._save()
        return exp
    
    def resume_experiment(self, experiment_id: str) -> Experiment:
        exp = self.experiments.get(experiment_id)
        if not exp:
            raise ValueError(f"Experiment {experiment_id} not found")
        if exp.status != ExperimentStatus.PAUSED:
            raise ValueError("Experiment not paused")
        
        exp.status = ExperimentStatus.RUNNING
        self._save()
        return exp
    
    def get_experiment(self, experiment_id: str) -> Optional[Experiment]:
        return self.experiments.get(experiment_id)
    
    def list_experiments(self, status: Optional[ExperimentStatus] = None) -> List[Experiment]:
        experiments = list(self.experiments.values())
        if status:
            experiments = [e for e in experiments if e.status == status]
        return sorted(experiments, key=lambda e: e.created_at, reverse=True)
    
    def get_assignment(self, experiment_id: str, participant_id: str) -> Optional[str]:
        """Get variant assignment for a participant."""
        cache_key = f"{experiment_id}:{participant_id}"
        return self._assignment_cache.get(cache_key)
    
    def export_results(self, experiment_id: str, file_path: str = None) -> str:
        """Export experiment results to CSV."""
        if file_path is None:
            file_path = f"experiment_{experiment_id}_results_{datetime.now().strftime('%Y%m%d')}.csv"
        
        exp = self.experiments.get(experiment_id)
        if not exp:
            raise ValueError(f"Experiment {experiment_id} not found")
        
        exp_results = [r for r in self.results if r.experiment_id == experiment_id]
        
        with open(file_path, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                'timestamp', 'participant_id', 'variant_id', 
                'variant_name', 'outcome_json', 'metadata'
            ])
            for result in self.results:
                if result.experiment_id == experiment_id:
                    writer.writerow([
                        result.timestamp.isoformat(),
                        result.participant_id,
                        result.variant_id,
                        exp.get_variant(result.variant_id).name if exp.get_variant(result.variant_id) else 'unknown',
                        json.dumps(result.outcome),
                        json.dumps(result.metadata)
                    ])
        
        return str(Path(file_path).absolute())


# Global instance
_ab_engine = None

def get_ab_engine(config: Dict = None) -> ABTestingEngine:
    global _ab_engine
    if _ab_engine is None:
        _ab_engine = ABTestingEngine(config)
    return _ab_engine