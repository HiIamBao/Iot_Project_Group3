"""
Device model representing an IoT device (ESP32).

Maps to a ThingsBoard device ID for telemetry and RPC control.
"""

from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Device:
    """
    IoT Device entity (ESP32).
    
    Maps a room to a ThingsBoard device. The device_id is the
    ThingsBoard device UUID used for telemetry and RPC calls.
    
    IMPORTANT: This model does NOT store telemetry data.
    Telemetry is stored in ThingsBoard and retrieved via API.
    """
    id: int
    name: str
    device_id: str  # ThingsBoard device UUID
    room_id: int
    device_type: str = "ESP32"
    is_active: bool = True
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = None
    
    def to_dict(self) -> dict:
        """Convert to Firestore document format"""
        return {
            "id": self.id,
            "name": self.name,
            "device_id": self.device_id,
            "device_type": self.device_type,
            "is_active": self.is_active,
            "room_id": self.room_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "Device":
        """Create Device from Firestore document"""
        return cls(
            id=data.get("id"),
            name=data.get("name"),
            device_id=data.get("device_id"),
            device_type=data.get("device_type", "ESP32"),
            is_active=data.get("is_active", True),
            room_id=data.get("room_id"),
            created_at=data.get("created_at", datetime.utcnow()),
            updated_at=data.get("updated_at")
        )
    
    def __repr__(self) -> str:
        return f"<Device(id={self.id}, name={self.name}, device_id={self.device_id})>"
