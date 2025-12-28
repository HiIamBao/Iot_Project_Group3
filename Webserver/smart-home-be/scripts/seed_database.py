"""
Database Seed Script

Populates Firestore with initial data for testing:
- 1 Home ("My Smart Home")
- 1 Room ("Living Room")  
- 1 Device (ESP32 linked to ThingsBoard)

Usage:
    cd Webserver/smart-home-be
    python scripts/seed_database.py
"""

import sys
sys.path.insert(0, '.')

from datetime import datetime
from app.core.database import (
    get_firestore_client, 
    get_firebase_app, 
    HOMES_COLLECTION, 
    ROOMS_COLLECTION, 
    DEVICES_COLLECTION, 
    COUNTERS_COLLECTION
)
from app.core.config import get_settings

settings = get_settings()

# ThingsBoard Device ID (from your ESP32/ThingsBoard Cloud)
THINGSBOARD_DEVICE_ID = settings.thingsboard_device_id or "2f484d40-e3a2-11f0-a6fc-1dffa956f056"

# Owner user ID (use 1 for first user, or check your users collection)
OWNER_USER_ID = 1


def seed_database():
    """Seed the database with initial data."""
    
    # Initialize Firebase
    get_firebase_app()
    db = get_firestore_client()
    
    print("🌱 Seeding database...")
    
    # 1. Create Home
    home_id = 1
    home_data = {
        "id": home_id,
        "name": "My Smart Home",
        "description": "Primary residence with ESP32 sensors",
        "address": "123 IoT Street",
        "owner_id": OWNER_USER_ID,
        "created_at": datetime.utcnow(),
        "updated_at": None
    }
    db.collection(HOMES_COLLECTION).document(str(home_id)).set(home_data)
    print(f"✅ Created Home: {home_data['name']} (ID: {home_id})")
    
    # 2. Create Room
    room_id = 1
    room_data = {
        "id": room_id,
        "name": "Living Room",
        "description": "Main living area with all sensors",
        "home_id": home_id,
        "created_at": datetime.utcnow(),
        "updated_at": None
    }
    db.collection(ROOMS_COLLECTION).document(str(room_id)).set(room_data)
    print(f"✅ Created Room: {room_data['name']} (ID: {room_id})")
    
    # 3. Create Device (links ThingsBoard to Room)
    device_id = 1
    device_data = {
        "id": device_id,
        "name": "ESP32 Smart Controller",
        "device_id": THINGSBOARD_DEVICE_ID,  # ThingsBoard UUID
        "device_type": "ESP32",
        "room_id": room_id,
        "is_active": True,
        "created_at": datetime.utcnow(),
        "updated_at": None
    }
    db.collection(DEVICES_COLLECTION).document(str(device_id)).set(device_data)
    print(f"✅ Created Device: {device_data['name']} (ThingsBoard ID: {THINGSBOARD_DEVICE_ID})")
    
    # 4. Update counters for auto-increment IDs
    db.collection(COUNTERS_COLLECTION).document(HOMES_COLLECTION).set({"count": home_id})
    db.collection(COUNTERS_COLLECTION).document(ROOMS_COLLECTION).set({"count": room_id})
    db.collection(COUNTERS_COLLECTION).document(DEVICES_COLLECTION).set({"count": device_id})
    print("✅ Updated ID counters")
    
    print("\n🎉 Database seeded successfully!")
    print(f"\nData structure:")
    print(f"  Home 1: My Smart Home")
    print(f"    └── Room 1: Living Room")
    print(f"          └── Device 1: ESP32 (ThingsBoard: {THINGSBOARD_DEVICE_ID})")


if __name__ == "__main__":
    seed_database()
