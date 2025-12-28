"""
Home repository for Firestore database operations.
"""

from typing import Optional, List
from datetime import datetime
from google.cloud.firestore_v1.base_client import BaseClient

from app.models.home import Home
from app.schemas.home import HomeCreate, HomeUpdate
from app.core.database import HOMES_COLLECTION, ROOMS_COLLECTION, DEVICES_COLLECTION, get_next_id


class HomeRepository:
    """Repository for Home model Firestore operations"""
    
    def __init__(self, db: BaseClient):
        self.db = db
        self.collection = db.collection(HOMES_COLLECTION)
    
    async def create(self, home_data: HomeCreate, owner_id: int) -> Home:
        """
        Create a new home.
        
        Args:
            home_data: Home creation data
            owner_id: Owner user ID
            
        Returns:
            Created home
        """
        # Get next ID
        home_id = await get_next_id(HOMES_COLLECTION)
        
        home = Home(
            id=home_id,
            name=home_data.name,
            description=home_data.description,
            address=home_data.address,
            owner_id=owner_id,
            created_at=datetime.utcnow()
        )
        
        # Save to Firestore
        self.collection.document(str(home_id)).set(home.to_dict())
        
        return home
    
    async def get_by_id(self, home_id: int) -> Optional[Home]:
        """Get home by ID"""
        doc = self.collection.document(str(home_id)).get()
        if doc.exists:
            return Home.from_dict(doc.to_dict())
        return None
    
    async def list_by_owner(self, owner_id: int, skip: int = 0, limit: int = 100) -> List[Home]:
        """List homes owned by a user"""
        docs = self.collection.where("owner_id", "==", owner_id).offset(skip).limit(limit).stream()
        return [Home.from_dict(doc.to_dict()) for doc in docs]
    
    async def update(self, home_id: int, home_data: HomeUpdate) -> Optional[Home]:
        """
        Update home.
        
        Returns:
            Updated home or None if not found
        """
        doc_ref = self.collection.document(str(home_id))
        doc = doc_ref.get()
        
        if not doc.exists:
            return None
        
        home = Home.from_dict(doc.to_dict())
        
        # Update fields if provided
        if home_data.name is not None:
            home.name = home_data.name
        if home_data.description is not None:
            home.description = home_data.description
        if home_data.address is not None:
            home.address = home_data.address
        
        home.updated_at = datetime.utcnow()
        
        doc_ref.set(home.to_dict())
        
        return home
    
    async def delete(self, home_id: int) -> bool:
        """
        Delete home and cascade delete rooms and devices.
        
        Returns:
            True if deleted, False if not found
        """
        doc_ref = self.collection.document(str(home_id))
        doc = doc_ref.get()
        
        if not doc.exists:
            return False
        
        # Cascade delete: find and delete all rooms in this home
        rooms_collection = self.db.collection(ROOMS_COLLECTION)
        rooms = rooms_collection.where("home_id", "==", home_id).stream()
        
        for room_doc in rooms:
            room_data = room_doc.to_dict()
            room_id = room_data.get("id")
            
            # Delete devices in this room
            devices_collection = self.db.collection(DEVICES_COLLECTION)
            devices = devices_collection.where("room_id", "==", room_id).stream()
            for device_doc in devices:
                device_doc.reference.delete()
            
            # Delete the room
            room_doc.reference.delete()
        
        # Delete the home
        doc_ref.delete()
        return True
