"""
Follow-up Workflow Engine
Manages 2-day callback scheduling, meeting booking and follow-up sequences.
"""
import json
import uuid
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta, time
from enum import Enum
from enum import Enum as PyEnum


class FollowUpStatus(PyEnum):
    PENDING = "pending"
    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    NO_RESPONSE = "no_response"


class FollowUpType(PyEnum):
    POST_AUDIT_CALLBACK = "post_audit_callback"      # 2-day callback after audit sent
    MEETING_BOOKING = "meeting_booking"              # Schedule meeting with Raw Ideas owner
    POST_MEETING_FOLLOWUP = "post_meeting_followup"  # After owner meeting
    PROPOSAL_SENT = "proposal_sent"                   # Proposal sent, awaiting decision
    PROPOSAL_FOLLOWUP = "proposal_followup"          # Follow up on proposal
    CLOSE_WON = "close_won"                          # Deal closed
    CLOSE_LOST = "close_lost"                        # Lost deal


@dataclass
class FollowUpTask:
    id: str
    lead_id: str
    lead_name: str
    followup_type: FollowUpType
    status: FollowUpStatus = FollowUpStatus.PENDING
    scheduled_at: Optional[datetime] = None
    due_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    notes: str = ""
    outcome: str = ""
    assigned_to: str = "alex"  # or "owner"
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    metadata: Dict = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'lead_id': self.lead_id,
            'lead_name': self.lead_name,
            'followup_type': self.followup_type.value,
            'status': self.status.value,
            'scheduled_at': self.scheduled_at.isoformat() if self.scheduled_at else None,
            'due_at': self.due_at.isoformat() if self.due_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'notes': self.notes,
            'outcome': self.outcome,
            'assigned_to': self.assigned_to,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
            'metadata': self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'FollowUpTask':
        task = cls(
            id=data['id'],
            lead_id=data['lead_id'],
            lead_name=data['lead_name'],
            followup_type=FollowUpType(data['followup_type']),
            status=FollowUpStatus(data['status']),
            notes=data.get('notes', ''),
            outcome=data.get('outcome', ''),
            assigned_to=data.get('assigned_to', 'alex'),
            metadata=data.get('metadata', {})
        )
        for field_name in ['scheduled_at', 'due_at', 'completed_at', 'created_at', 'updated_at']:
            if data.get(field_name):
                setattr(task, field_name, datetime.fromisoformat(data[field_name]))
        return task


class FollowUpWorkflow:
    """Manages follow-up workflows: 2-day callbacks, meeting booking, sequences."""
    
    def __init__(self, storage_path: str = "followups.json"):
        self.storage_path = Path(storage_path)
        self.tasks: Dict[str, FollowUpTask] = {}
        self._load()
        
        # Default timing rules
        self.timing_rules = {
            FollowUpType.POST_AUDIT_CALLBACK: {
                'delay_days': 2,
                'time_of_day': time(10, 0),  # 10 AM
                'max_attempts': 3,
                'retry_interval_days': 1
            },
            FollowUpType.MEETING_BOOKING: {
                'delay_days': 0,  # Same day if possible
                'time_of_day': time(10, 0),
                'max_attempts': 2,
                'retry_interval_days': 2
            },
            FollowUpType.POST_MEETING_FOLLOWUP: {
                'delay_days': 1,
                'time_of_day': time(14, 0),  # 2 PM
                'max_attempts': 2,
                'retry_interval_days': 2
            },
            FollowUpType.PROPOSAL_SENT: {
                'delay_days': 0,
                'time_of_day': time(14, 0),
                'max_attempts': 1
            },
            FollowUpType.PROPOSAL_FOLLOWUP: {
                'delay_days': 3,
                'time_of_day': time(10, 0),
                'max_attempts': 3,
                'retry_interval_days': 2
            }
        }
        
        # Business hours
        self.business_hours_start = time(9, 0)
        self.business_hours_end = time(17, 0)
        self.timezone = 'Europe/London'
    
    def _load(self):
        if self.storage_path.exists():
            with open(self.storage_path, 'r') as f:
                data = json.load(f)
                for task_data in data.get('tasks', []):
                    task = FollowUpTask.from_dict(task_data)
                    self.tasks[task.id] = task
    
    def _save(self):
        data = {
            'tasks': [task.to_dict() for task in self.tasks.values()],
            'updated_at': datetime.now().isoformat()
        }
        with open(self.storage_path, 'w') as f:
            json.dump(data, f, indent=2)
    
    def create_followup(self, lead_id: str, lead_name: str, followup_type: FollowUpType,
                       scheduled_at: Optional[datetime] = None, assigned_to: str = "alex",
                       metadata: Dict = None) -> FollowUpTask:
        """Create a new follow-up task."""
        timing = self.timing_rules.get(followup_type, {})
        delay_days = timing.get('delay_days', 0)
        time_of_day = timing.get('time_of_day', time(10, 0))
        
        if scheduled_at is None:
            scheduled_at = datetime.now() + timedelta(days=delay_days)
            scheduled_at = scheduled_at.replace(hour=time_of_day.hour, minute=time_of_day.minute, second=0, microsecond=0)
            
            # Ensure business hours
            if scheduled_at.time() < self.business_hours_start:
                scheduled_at = scheduled_at.replace(hour=self.business_hours_start.hour, minute=0)
            elif scheduled_at.time() > self.business_hours_end:
                scheduled_at = scheduled_at.replace(hour=self.business_hours_end.hour, minute=0)
            
            # Skip weekends
            while scheduled_at.weekday() >= 5:  # Saturday=5, Sunday=6
                scheduled_at += timedelta(days=1)
        
        due_at = scheduled_at + timedelta(days=timing.get('retry_interval_days', 2))
        
        task = FollowUpTask(
            id=str(uuid.uuid4())[:8],
            lead_id=lead_id,
            lead_name=metadata.get('lead_name', '') if metadata else '',
            followup_type=followup_type,
            scheduled_at=scheduled_at,
            due_at=due_at,
            assigned_to=assigned_to,
            metadata=metadata or {}
        )
        
        self.tasks[task.id] = task
        self._save()
        return task
    
    def schedule_post_audit_callback(self, lead_id: str, lead_name: str, 
                                     audit_sent_at: datetime, assigned_to: str = "alex") -> FollowUpTask:
        """Schedule 2-day callback after audit sent."""
        return self.create_followup(
            lead_id=lead_id,
            lead_name=lead_name,
            followup_type=FollowUpType.POST_AUDIT_CALLBACK,
            scheduled_at=None,  # Will be calculated based on timing rules
            metadata={'audit_sent_at': audit_sent_at.isoformat()}
        )
    
    def schedule_meeting_booking(self, lead_id: str, lead_name: str,
                                 preferred_times: List[Dict] = None) -> FollowUpTask:
        """Schedule meeting booking with Raw Ideas owner."""
        return self.create_followup(
            lead_id=lead_id,
            lead_name=lead_name,
            followup_type=FollowUpType.MEETING_BOOKING,
            metadata={'preferred_times': preferred_times or []}
        )
    
    def complete_task(self, task_id: str, outcome: str, notes: str = "") -> bool:
        """Mark a follow-up task as completed."""
        if task_id not in self.tasks:
            return False
        
        task = self.tasks[task_id]
        task.status = FollowUpStatus.COMPLETED
        task.completed_at = datetime.now()
        task.outcome = outcome
        task.notes = notes
        task.updated_at = datetime.now()
        self._save()
        return True
    
    def reschedule(self, task_id: str, new_time: datetime) -> bool:
        """Reschedule a follow-up task."""
        if task_id not in self.tasks:
            return False
        
        task = self.tasks[task_id]
        task.scheduled_at = new_time
        task.updated_at = datetime.now()
        self._save()
        return True
    
    def cancel_task(self, task_id: str, reason: str = "") -> bool:
        """Cancel a follow-up task."""
        if task_id not in self.tasks:
            return False
        
        task = self.tasks[task_id]
        task.status = FollowUpStatus.CANCELLED
        task.notes = f"Cancelled: {reason}"
        task.updated_at = datetime.now()
        self._save()
        return True
    
    def get_due_tasks(self) -> List[FollowUpTask]:
        """Get all tasks that are due now or overdue."""
        now = datetime.now()
        due_tasks = []
        for task in self.tasks.values():
            if task.status == FollowUpStatus.PENDING and task.due_at and task.due_at <= now:
                due_tasks.append(task)
        return sorted(due_tasks, key=lambda t: t.due_at)
    
    def get_upcoming_tasks(self, days: int = 7) -> List[FollowUpTask]:
        """Get tasks scheduled in the next N days."""
        now = datetime.now()
        cutoff = now + timedelta(days=days)
        upcoming = []
        for task in self.tasks.values():
            if task.status == FollowUpStatus.PENDING and task.scheduled_at:
                if now <= task.scheduled_at <= cutoff:
                    upcoming.append(task)
        return sorted(upcoming, key=lambda t: t.scheduled_at)
    
    def get_lead_tasks(self, lead_id: str) -> List[FollowUpTask]:
        """Get all tasks for a specific lead."""
        return [t for t in self.tasks.values() if t.lead_id == lead_id]
    
    def get_stats(self) -> Dict:
        """Get workflow statistics."""
        total = len(self.tasks)
        by_status = {}
        by_type = {}
        for task in self.tasks.values():
            by_status[task.status.value] = by_status.get(task.status.value, 0) + 1
            by_type[task.followup_type.value] = by_type.get(task.followup_type.value, 0) + 1
        
        overdue = sum(1 for t in self.tasks.values() 
                     if t.status == FollowUpStatus.PENDING and t.due_at and t.due_at < datetime.now())
        
        return {
            'total_tasks': total,
            'by_status': by_status,
            'by_type': by_type,
            'overdue': overdue,
            'pending': by_status.get('pending', 0),
            'completed': by_status.get('completed', 0)
        }
    
    def export_to_csv(self, file_path: str = None) -> str:
        """Export all tasks to CSV."""
        if file_path is None:
            file_path = f"followup_export_{datetime.now().strftime('%Y%m%d')}.csv"
        
        import csv
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'id', 'lead_id', 'lead_name', 'followup_type', 'status',
                'scheduled_at', 'due_at', 'completed_at', 'notes', 'outcome',
                'assigned_to', 'created_at', 'updated_at', 'metadata'
            ])
            writer.writeheader()
            for task in self.tasks.values():
                writer.writerow(task.to_dict())
        
        return str(path)
    
    def cleanup_old_tasks(self, days: int = 90) -> int:
        """Archive completed/cancelled tasks older than N days."""
        cutoff = datetime.now() - timedelta(days=days)
        removed = 0
        to_remove = []
        for task_id, task in self.tasks.items():
            if task.status in [FollowUpStatus.COMPLETED, FollowUpStatus.CANCELLED]:
                if task.updated_at < cutoff:
                    to_remove.append(task_id)
        
        for task_id in to_remove:
            del self.tasks[task_id]
            removed += 1
        
        if removed:
            self._save()
        return removed


# Default workflow instance
_workflow = None

def get_workflow(storage_path: str = "followups.json") -> FollowUpWorkflow:
    global _workflow
    if _workflow is None:
        _workflow = FollowUpWorkflow(storage_path)
    return _workflow