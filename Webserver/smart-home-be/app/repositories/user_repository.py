"""
User repository for Firestore database operations.
"""

from typing import Optional, List
from datetime import datetime
from google.cloud.firestore_v1.base_client import BaseClient

from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate
from app.core.database import USERS_COLLECTION, get_next_id


class UserRepository:
    """Repository for User model Firestore operations"""
    
    def __init__(self, db: BaseClient):
        self.db = db
        self.collection = db.collection(USERS_COLLECTION)
    
    async def create(self, user_data: UserCreate, hashed_password: str) -> User:
        """
        Create a new user.
        
        Args:
            user_data: User creation data
            hashed_password: Pre-hashed password
            
        Returns:
            Created user
        """
        # Get next ID
        user_id = await get_next_id(USERS_COLLECTION)
        
        user = User(
            id=user_id,
            email=user_data.email,
            username=user_data.username,
            full_name=user_data.full_name,
            hashed_password=hashed_password,
            created_at=datetime.utcnow()
        )
        
        # Save to Firestore using ID as document ID
        self.collection.document(str(user_id)).set(user.to_dict())
        
        return user
    
    async def get_by_id(self, user_id: int) -> Optional[User]:
        """Get user by ID"""
        doc = self.collection.document(str(user_id)).get()
        if doc.exists:
            return User.from_dict(doc.to_dict())
        return None
    
    async def get_by_email(self, email: str) -> Optional[User]:
        """Get user by email"""
        docs = self.collection.where("email", "==", email).limit(1).stream()
        for doc in docs:
            return User.from_dict(doc.to_dict())
        return None
    
    async def get_by_username(self, username: str) -> Optional[User]:
        """Get user by username"""
        docs = self.collection.where("username", "==", username).limit(1).stream()
        for doc in docs:
            return User.from_dict(doc.to_dict())
        return None
    
    async def list(self, skip: int = 0, limit: int = 100) -> List[User]:
        """List users with pagination"""
        docs = self.collection.order_by("id").offset(skip).limit(limit).stream()
        return [User.from_dict(doc.to_dict()) for doc in docs]
    
    async def update(self, user_id: int, user_data: UserUpdate, hashed_password: Optional[str] = None) -> Optional[User]:
        """
        Update user.
        
        Args:
            user_id: User ID
            user_data: Update data
            hashed_password: Optional new hashed password
            
        Returns:
            Updated user or None if not found
        """
        doc_ref = self.collection.document(str(user_id))
        doc = doc_ref.get()
        
        if not doc.exists:
            return None
        
        user = User.from_dict(doc.to_dict())
        
        # Update fields if provided
        if user_data.email is not None:
            user.email = user_data.email
        if user_data.username is not None:
            user.username = user_data.username
        if user_data.full_name is not None:
            user.full_name = user_data.full_name
        if hashed_password is not None:
            user.hashed_password = hashed_password
        
        user.updated_at = datetime.utcnow()
        
        doc_ref.set(user.to_dict())
        
        return user
    
    async def delete(self, user_id: int) -> bool:
        """
        Delete user.
        
        Returns:
            True if deleted, False if not found
        """
        doc_ref = self.collection.document(str(user_id))
        doc = doc_ref.get()
        
        if not doc.exists:
            return False
        
        doc_ref.delete()
        return True
