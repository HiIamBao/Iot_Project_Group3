"""
Automation Rule schemas for request/response validation.
"""

from typing import Optional, List, Literal
from datetime import datetime
from pydantic import BaseModel, Field, field_validator


# ==========================================
# Action Schema
# ==========================================

class RuleAction(BaseModel):
    """Single action in a rule"""
    type: Literal["light", "buzzer", "servo"] = Field(..., description="Action type")
    value: str = Field(..., description="Action value: 'on'/'off' for light/buzzer, angle for servo")


# ==========================================
# Create/Update Schemas
# ==========================================

class AutomationRuleCreate(BaseModel):
    """Request body for creating a new automation rule"""
    name: str = Field(..., min_length=1, max_length=100, description="Rule name")
    room_id: int = Field(..., gt=0, description="Room ID for trigger and action")
    
    trigger_type: Literal["sensor_threshold", "state_change", "schedule"] = Field(
        ..., description="Type of trigger"
    )
    trigger_sensor: Optional[str] = Field(
        None, description="Sensor to monitor: smoke_level, flame_status, temperature, humidity, motion_status"
    )
    trigger_operator: Optional[Literal["gt", "gte", "lt", "lte", "eq", "neq"]] = Field(
        None, description="Comparison operator"
    )
    trigger_value: Optional[str] = Field(
        None, description="Threshold value or expected state"
    )
    
    schedule_time: Optional[str] = Field(
        None, pattern=r"^([01]?[0-9]|2[0-3]):[0-5][0-9]$", description="Time in HH:MM format"
    )
    schedule_days: Optional[List[Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]]] = Field(
        None, description="Days of week"
    )
    
    actions: List[RuleAction] = Field(..., min_length=1, description="Actions to execute")
    
    @field_validator('trigger_sensor', 'trigger_operator', 'trigger_value')
    @classmethod
    def validate_sensor_fields(cls, v, info):
        """Sensor fields are required for sensor_threshold and state_change triggers"""
        return v
    
    @field_validator('schedule_time', 'schedule_days')
    @classmethod
    def validate_schedule_fields(cls, v, info):
        """Schedule fields are required for schedule triggers"""
        return v
    
    def model_post_init(self, __context) -> None:
        """Cross-field validation after model init"""
        if self.trigger_type in ["sensor_threshold", "state_change"]:
            if not self.trigger_sensor:
                raise ValueError("trigger_sensor is required for sensor/state triggers")
            if not self.trigger_operator:
                raise ValueError("trigger_operator is required for sensor/state triggers")
            if self.trigger_value is None:
                raise ValueError("trigger_value is required for sensor/state triggers")
        
        if self.trigger_type == "schedule":
            if not self.schedule_time:
                raise ValueError("schedule_time is required for schedule triggers")
            if not self.schedule_days:
                raise ValueError("schedule_days is required for schedule triggers")


class AutomationRuleUpdate(BaseModel):
    """Request body for updating an automation rule"""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    is_enabled: Optional[bool] = None
    
    trigger_type: Optional[Literal["sensor_threshold", "state_change", "schedule"]] = None
    trigger_sensor: Optional[str] = None
    trigger_operator: Optional[Literal["gt", "gte", "lt", "lte", "eq", "neq"]] = None
    trigger_value: Optional[str] = None
    
    schedule_time: Optional[str] = Field(None, pattern=r"^([01]?[0-9]|2[0-3]):[0-5][0-9]$")
    schedule_days: Optional[List[Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]]] = None
    
    actions: Optional[List[RuleAction]] = Field(None, min_length=1)


# ==========================================
# Response Schemas
# ==========================================

class AutomationRuleResponse(BaseModel):
    """Response schema for an automation rule"""
    id: int
    name: str
    home_id: int
    room_id: int
    is_enabled: bool
    
    trigger_type: str
    trigger_sensor: Optional[str] = None
    trigger_operator: Optional[str] = None
    trigger_value: Optional[str] = None
    
    schedule_time: Optional[str] = None
    schedule_days: Optional[List[str]] = None
    
    actions: List[RuleAction]
    
    last_triggered: Optional[datetime] = None
    last_result: Optional[str] = None
    trigger_count: int = 0
    
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class AutomationRuleListResponse(BaseModel):
    """Response schema for list of rules"""
    rules: List[AutomationRuleResponse]
    total: int


class ToggleRuleRequest(BaseModel):
    """Request to toggle rule enabled state"""
    is_enabled: bool


class RuleTestResponse(BaseModel):
    """Response for rule test execution"""
    rule_id: int
    condition_met: bool
    actions_executed: List[dict]
    message: str
