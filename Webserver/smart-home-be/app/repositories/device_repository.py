"""
Device repository for Firestore database operations.
"""

from typing import Optional
from datetime import datetime
from google.cloud.firestore_v1.base_client import BaseClient

from app.models.device import Device
from app.schemas.device import DeviceCreate, DeviceUpdate
from app.core.database import DEVICES_COLLECTION, get_next_id


class DeviceRepository:
    """Repository for Device model Firestore operations"""
    
    def __init__(self, db: BaseClient):
        self.db = db
        self.collection = db.collection(DEVICES_COLLECTION)
    
    async def create(self, device_data: DeviceCreate, room_id: int) -> Device:
        """
        Create/link a new device.
        
        Args:
            device_data: Device creation data
            room_id: Room ID
            
        Returns:
            Created device
        """
        # Get next ID
        device_id = await get_next_id(DEVICES_COLLECTION)
        
        device = Device(
            id=device_id,
            name=device_data.name,
            device_id=device_data.device_id,
            device_type=device_data.device_type,
            room_id=room_id,
            created_at=datetime.utcnow()
        )
        
        # Save to Firestore
        self.collection.document(str(device_id)).set(device.to_dict())
        
        return device
    
    async def get_by_id(self, device_id: int) -> Optional[Device]:
        """Get device by internal ID"""
        doc = self.collection.document(str(device_id)).get()
        if doc.exists:
            return Device.from_dict(doc.to_dict())
        return None
    
    async def get_by_room(self, room_id: int) -> Optional[Device]:
        """Get device by room ID (one-to-one relationship)"""
        docs = self.collection.where("room_id", "==", room_id).limit(1).stream()
        for doc in docs:
            return Device.from_dict(doc.to_dict())
        return None
    
    async def get_by_thingsboard_id(self, tb_device_id: str) -> Optional[Device]:
        """Get device by ThingsBoard device ID"""
        docs = self.collection.where("device_id", "==", tb_device_id).limit(1).stream()
        for doc in docs:
            return Device.from_dict(doc.to_dict())
        return None
    
    async def update(self, device_id: int, device_data: DeviceUpdate) -> Optional[Device]:
        """
        Update device.
        
        Returns:
            Updated device or None if not found
        """
        doc_ref = self.collection.document(str(device_id))
        doc = doc_ref.get()
        
        if not doc.exists:
            return None
        
        device = Device.from_dict(doc.to_dict())
        
        # Update fields if provided
        if device_data.name is not None:
            device.name = device_data.name
        if device_data.device_type is not None:
            device.device_type = device_data.device_type
        if device_data.is_active is not None:
            device.is_active = device_data.is_active
        
        device.updated_at = datetime.utcnow()
        
        doc_ref.set(device.to_dict())
        
        return device
    
    async def delete(self, device_id: int) -> bool:
        """
        Delete/unlink device.
        
        Returns:
            True if deleted, False if not found
        """
        doc_ref = self.collection.document(str(device_id))
        doc = doc_ref.get()
        
        if not doc.exists:
            return False
        
        doc_ref.delete()
        return True
