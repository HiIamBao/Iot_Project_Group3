"""
Home model representing a physical home/house.

A home is owned by a user and contains multiple rooms.
"""

from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Home:
    """
    Home entity.
    
    Represents a physical home/house that contains multiple rooms.
    Each home is owned by one user but can have multiple members.
    """
    id: int
    name: str
    owner_id: int
    description: Optional[str] = None
    address: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = None
    
    def to_dict(self) -> dict:
        """Convert to Firestore document format"""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "address": self.address,
            "owner_id": self.owner_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "Home":
        """Create Home from Firestore document"""
        return cls(
            id=data.get("id"),
            name=data.get("name"),
            description=data.get("description"),
            address=data.get("address"),
            owner_id=data.get("owner_id"),
            created_at=data.get("created_at", datetime.utcnow()),
            updated_at=data.get("updated_at")
        )
    
    def __repr__(self) -> str:
        return f"<Home(id={self.id}, name={self.name}, owner_id={self.owner_id})>"
