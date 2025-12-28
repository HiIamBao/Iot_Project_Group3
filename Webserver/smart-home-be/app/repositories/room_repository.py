"""
Room repository for Firestore database operations.
"""

from typing import Optional, List
from datetime import datetime
from google.cloud.firestore_v1.base_client import BaseClient

from app.models.room import Room
from app.schemas.room import RoomCreate, RoomUpdate
from app.core.database import ROOMS_COLLECTION, DEVICES_COLLECTION, get_next_id


class RoomRepository:
    """Repository for Room model Firestore operations"""

    def __init__(self, db: BaseClient):
        self.db = db
        self.collection = db.collection(ROOMS_COLLECTION)

    async def create(self, room_data: RoomCreate, home_id: int) -> Room:
        """
        Create a new room.

        Args:
            room_data: Room creation data
            home_id: Home ID

        Returns:
            Created room
        """
        # Get next ID
        room_id = await get_next_id(ROOMS_COLLECTION)

        room = Room(
            id=room_id,
            name=room_data.name,
            description=room_data.description,
            home_id=home_id,
            created_at=datetime.utcnow()
        )

        # Save to Firestore
        self.collection.document(str(room_id)).set(room.to_dict())

        return room

    async def get_by_id(self, room_id: int) -> Optional[Room]:
        """Get room by ID"""
        doc = self.collection.document(str(room_id)).get()
        if doc.exists:
            return Room.from_dict(doc.to_dict())
        return None

    async def list_by_home(self, home_id: int, skip: int = 0, limit: int = 100) -> List[Room]:
        """List rooms in a home"""
        docs = self.collection.where("home_id", "==", home_id).offset(skip).limit(limit).stream()
        return [Room.from_dict(doc.to_dict()) for doc in docs]

    async def list_all(self, limit: int = 1000) -> List[Room]:
        """List all rooms (used by background evaluation loops)."""
        docs = self.collection.limit(limit).stream()
        return [Room.from_dict(doc.to_dict()) for doc in docs]

    async def update(self, room_id: int, room_data: RoomUpdate) -> Optional[Room]:
        """
        Update room.

        Returns:
            Updated room or None if not found
        """
        doc_ref = self.collection.document(str(room_id))
        doc = doc_ref.get()

        if not doc.exists:
            return None

        room = Room.from_dict(doc.to_dict())

        # Update fields if provided
        if room_data.name is not None:
            room.name = room_data.name
        if room_data.description is not None:
            room.description = room_data.description

        room.updated_at = datetime.utcnow()

        doc_ref.set(room.to_dict())

        return room

    async def delete(self, room_id: int) -> bool:
        """
        Delete room and cascade delete devices.

        Returns:
            True if deleted, False if not found
        """
        doc_ref = self.collection.document(str(room_id))
        doc = doc_ref.get()

        if not doc.exists:
            return False

        # Cascade delete: find and delete devices in this room
        devices_collection = self.db.collection(DEVICES_COLLECTION)
        devices = devices_collection.where("room_id", "==", room_id).stream()

        for device_doc in devices:
            device_doc.reference.delete()

        # Delete the room
        doc_ref.delete()
        return True
