"""
Automation Rule model for the rules engine.

Represents an automation rule that triggers actions based on sensor conditions or schedules.
"""

from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional, List


@dataclass
class AutomationRule:
    """
    Automation Rule entity.
    
    Defines IF-THEN rules for device automation:
    - Trigger: sensor threshold, state change, or time schedule
    - Actions: control light, buzzer, or servo
    """
    id: int
    name: str
    home_id: int
    room_id: int  # Room/device to trigger on AND act on (single device mode)
    is_enabled: bool = True
    
    # Trigger configuration
    trigger_type: str = "sensor_threshold"  # 'sensor_threshold' | 'state_change' | 'schedule'
    trigger_sensor: Optional[str] = None    # 'smoke_level' | 'flame_status' | 'temperature' | 'motion_status' | 'humidity'
    trigger_operator: Optional[str] = None  # 'gt' | 'gte' | 'lt' | 'lte' | 'eq' | 'neq'
    trigger_value: Optional[str] = None     # Threshold value or expected state
    
    # Schedule trigger (for trigger_type='schedule')
    schedule_time: Optional[str] = None     # HH:MM format (24-hour)
    schedule_days: Optional[List[str]] = None  # ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']
    
    # Actions - list of action dicts
    # Example: [{"type": "light", "value": "on"}, {"type": "buzzer", "value": "on"}]
    actions: List[dict] = field(default_factory=list)
    
    # Audit trail
    last_triggered: Optional[datetime] = None
    last_result: Optional[str] = None  # 'success' | 'failed' | 'skipped'
    trigger_count: int = 0
    
    # Timestamps
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = None
    
    def to_dict(self) -> dict:
        """Convert to Firestore document format"""
        return {
            "id": self.id,
            "name": self.name,
            "home_id": self.home_id,
            "room_id": self.room_id,
            "is_enabled": self.is_enabled,
            "trigger_type": self.trigger_type,
            "trigger_sensor": self.trigger_sensor,
            "trigger_operator": self.trigger_operator,
            "trigger_value": self.trigger_value,
            "schedule_time": self.schedule_time,
            "schedule_days": self.schedule_days,
            "actions": self.actions,
            "last_triggered": self.last_triggered,
            "last_result": self.last_result,
            "trigger_count": self.trigger_count,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "AutomationRule":
        """Create AutomationRule from Firestore document"""
        return cls(
            id=data.get("id"),
            name=data.get("name"),
            home_id=data.get("home_id"),
            room_id=data.get("room_id"),
            is_enabled=data.get("is_enabled", True),
            trigger_type=data.get("trigger_type", "sensor_threshold"),
            trigger_sensor=data.get("trigger_sensor"),
            trigger_operator=data.get("trigger_operator"),
            trigger_value=data.get("trigger_value"),
            schedule_time=data.get("schedule_time"),
            schedule_days=data.get("schedule_days"),
            actions=data.get("actions", []),
            last_triggered=data.get("last_triggered"),
            last_result=data.get("last_result"),
            trigger_count=data.get("trigger_count", 0),
            created_at=data.get("created_at", datetime.utcnow()),
            updated_at=data.get("updated_at")
        )
    
    def __repr__(self) -> str:
        return f"<AutomationRule(id={self.id}, name={self.name}, enabled={self.is_enabled})>"
