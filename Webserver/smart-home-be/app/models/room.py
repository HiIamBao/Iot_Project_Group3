"""
Room model representing a room within a home.

Each room has exactly one IoT device (ESP32).
"""

from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Room:
    """
    Room entity.
    
    Represents a room within a home. Each room has exactly one
    IoT device (ESP32) for controlling lights and monitoring conditions.
    """
    id: int
    name: str
    home_id: int
    description: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = None
    
    def to_dict(self) -> dict:
        """Convert to Firestore document format"""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "home_id": self.home_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "Room":
        """Create Room from Firestore document"""
        return cls(
            id=data.get("id"),
            name=data.get("name"),
            description=data.get("description"),
            home_id=data.get("home_id"),
            created_at=data.get("created_at", datetime.utcnow()),
            updated_at=data.get("updated_at")
        )
    
    def __repr__(self) -> str:
        return f"<Room(id={self.id}, name={self.name}, home_id={self.home_id})>"
