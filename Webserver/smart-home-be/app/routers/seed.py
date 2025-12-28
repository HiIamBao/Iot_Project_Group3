"""
Seed Router - Development Only

Provides endpoints to seed and reset the database with test data.
Should be disabled in production (only available when DEBUG=true).
"""

from datetime import datetime
from fastapi import APIRouter, HTTPException, status
from app.core.config import get_settings
from app.core.database import (
    get_firestore_client, 
    HOMES_COLLECTION, 
    ROOMS_COLLECTION, 
    DEVICES_COLLECTION,
    COUNTERS_COLLECTION
)

settings = get_settings()
router = APIRouter(prefix="/seed", tags=["Development"])

THINGSBOARD_DEVICE_ID = settings.thingsboard_device_id or "2f484d40-e3a2-11f0-a6fc-1dffa956f056"


@router.post("/init")
async def seed_database(owner_user_id: int = 1):
    """
    Seed the database with initial Home, Room, and Device.
    
    WARNING: Development only! Creates:
    - Home 1: "My Smart Home"  
    - Room 1: "Living Room"
    - Device 1: ESP32 linked to ThingsBoard
    
    Args:
        owner_user_id: The user ID who will own the home (default: 1)
    """
    if not settings.debug:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Seeding is only available in debug mode"
        )
    
    db = get_firestore_client()
    
    # Create Home
    home_id = 1
    db.collection(HOMES_COLLECTION).document(str(home_id)).set({
        "id": home_id,
        "name": "My Smart Home",
        "description": "Primary residence with ESP32 sensors",
        "address": "123 IoT Street",
        "owner_id": owner_user_id,
        "created_at": datetime.utcnow(),
        "updated_at": None,
    })
    
    # Create Room
    room_id = 1
    db.collection(ROOMS_COLLECTION).document(str(room_id)).set({
        "id": room_id,
        "name": "Living Room",
        "description": "Main living area with all sensors",
        "home_id": home_id,
        "created_at": datetime.utcnow(),
        "updated_at": None,
    })
    
    # Create Device
    device_id = 1
    db.collection(DEVICES_COLLECTION).document(str(device_id)).set({
        "id": device_id,
        "name": "ESP32 Smart Controller",
        "device_id": THINGSBOARD_DEVICE_ID,
        "device_type": "ESP32",
        "room_id": room_id,
        "is_active": True,
        "created_at": datetime.utcnow(),
        "updated_at": None,
    })
    
    # Update counters for auto-increment IDs
    db.collection(COUNTERS_COLLECTION).document(HOMES_COLLECTION).set({"count": 1})
    db.collection(COUNTERS_COLLECTION).document(ROOMS_COLLECTION).set({"count": 1})
    db.collection(COUNTERS_COLLECTION).document(DEVICES_COLLECTION).set({"count": 1})
    
    return {
        "success": True,
        "message": "Database seeded successfully",
        "data": {
            "home": {"id": home_id, "name": "My Smart Home"},
            "room": {"id": room_id, "name": "Living Room"},
            "device": {"id": device_id, "thingsboard_id": THINGSBOARD_DEVICE_ID}
        }
    }


@router.delete("/reset")
async def reset_database():
    """
    Reset (delete) all seeded data.
    
    WARNING: Destructive operation! Deletes all homes, rooms, and devices.
    Only available in debug mode.
    """
    if not settings.debug:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Reset is only available in debug mode"
        )
    
    db = get_firestore_client()
    
    deleted_counts = {}
    
    # Delete in reverse order (devices -> rooms -> homes)
    for collection in [DEVICES_COLLECTION, ROOMS_COLLECTION, HOMES_COLLECTION]:
        docs = db.collection(collection).stream()
        count = 0
        for doc in docs:
            doc.reference.delete()
            count += 1
        deleted_counts[collection] = count
    
    return {
        "success": True, 
        "message": "Database reset successfully",
        "deleted": deleted_counts
    }
