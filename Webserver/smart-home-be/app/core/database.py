"""
Database configuration for Firebase Firestore.

Uses Firebase Admin SDK for Firestore database operations.
"""

import firebase_admin
from firebase_admin import credentials, firestore
from google.cloud.firestore_v1 import AsyncClient
from app.core.config import get_settings

settings = get_settings()

# Initialize Firebase Admin SDK
_firebase_app = None
_firestore_client = None
_async_firestore_client = None


def get_firebase_app():
    """
    Get or initialize Firebase app.
    """
    global _firebase_app
    if _firebase_app is None:
        cred = credentials.Certificate(settings.firebase_credentials_path)
        _firebase_app = firebase_admin.initialize_app(cred)
    return _firebase_app


def get_firestore_client():
    """
    Get Firestore client (synchronous).
    """
    global _firestore_client
    if _firestore_client is None:
        get_firebase_app()  # Ensure app is initialized
        _firestore_client = firestore.client()
    return _firestore_client


async def get_db():
    """
    Dependency for getting Firestore client.
    
    Usage in FastAPI:
        @app.get("/users")
        async def get_users(db = Depends(get_db)):
            users_ref = db.collection('users')
            docs = users_ref.stream()
            return [doc.to_dict() for doc in docs]
    """
    return get_firestore_client()


# Collection names
USERS_COLLECTION = "users"
HOMES_COLLECTION = "homes"
ROOMS_COLLECTION = "rooms"
DEVICES_COLLECTION = "devices"
AUTOMATIONS_COLLECTION = "automations"
COUNTERS_COLLECTION = "counters"


async def get_next_id(collection_name: str) -> int:
    """
    Get the next auto-increment ID for a collection.
    Firestore doesn't have auto-increment, so we manage it manually.
    """
    db = get_firestore_client()
    counter_ref = db.collection(COUNTERS_COLLECTION).document(collection_name)
    
    # Use transaction for atomic increment
    @firestore.transactional
    def increment_counter(transaction, counter_ref):
        snapshot = counter_ref.get(transaction=transaction)
        if snapshot.exists:
            new_count = snapshot.get('count') + 1
        else:
            new_count = 1
        transaction.set(counter_ref, {'count': new_count})
        return new_count
    
    transaction = db.transaction()
    return increment_counter(transaction, counter_ref)
