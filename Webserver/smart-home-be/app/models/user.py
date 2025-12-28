"""
User model for web application users.

NOTE: These are NOT ThingsBoard users. These are end-users of the
Smart Home web application who authenticate with JWT.
"""

from datetime import datetime
from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class User:
    """
    Web application user.
    
    Users can own or be members of multiple homes.
    Authentication is handled via JWT (separate from ThingsBoard).
    """
    id: int
    email: str
    username: str
    hashed_password: str
    full_name: Optional[str] = None
    is_active: bool = True
    is_admin: bool = False
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = None
    
    def to_dict(self) -> dict:
        """Convert to Firestore document format"""
        return {
            "id": self.id,
            "email": self.email,
            "username": self.username,
            "hashed_password": self.hashed_password,
            "full_name": self.full_name,
            "is_active": self.is_active,
            "is_admin": self.is_admin,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "User":
        """Create User from Firestore document"""
        return cls(
            id=data.get("id"),
            email=data.get("email"),
            username=data.get("username"),
            hashed_password=data.get("hashed_password"),
            full_name=data.get("full_name"),
            is_active=data.get("is_active", True),
            is_admin=data.get("is_admin", False),
            created_at=data.get("created_at", datetime.utcnow()),
            updated_at=data.get("updated_at")
        )
    
    def __repr__(self) -> str:
        return f"<User(id={self.id}, email={self.email}, username={self.username})>"
