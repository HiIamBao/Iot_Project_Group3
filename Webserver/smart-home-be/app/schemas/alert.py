"""Alert schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


AlertType = Literal["SMOKE", "FIRE", "MOTION"]
AlertSeverity = Literal["INFO", "WARNING", "DANGER", "CRITICAL"]
AlertStatus = Literal["active", "resolved"]


class AlertResponse(BaseModel):
    id: str
    home_id: int
    room_id: Optional[int] = None
    device_id: Optional[str] = None

    type: AlertType
    severity: AlertSeverity
    message: str

    status: AlertStatus = "active"
    is_read: bool = False

    created_at: datetime
    last_updated: Optional[datetime] = None

    raw: Optional[Dict[str, Any]] = None


class AlertsListResponse(BaseModel):
    alerts: List[AlertResponse]
    total: int


class AlertsSummaryResponse(BaseModel):
    unread_count: int = 0
    active_count: int = 0
    by_severity: Dict[AlertSeverity, int] = Field(default_factory=dict)


class AlertUpdateRequest(BaseModel):
    is_read: Optional[bool] = None
    status: Optional[AlertStatus] = None

