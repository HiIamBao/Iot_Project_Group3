"""Create an initial admin account in Firestore.

Usage (PowerShell):
  cd Webserver/smart-home-be
  python scripts/create_admin_user.py --email admin@example.com --username admin --password "ChangeMe123!"

Notes:
- This script writes to the `users` collection.
- Password is stored hashed using the app's password hashing.
- If a user with the email already exists, it will be updated to is_admin=True.

Security:
- Do NOT commit real admin credentials.
- Use a strong password and store it in a password manager.
"""

import argparse
import asyncio
from datetime import datetime

from app.core.database import get_firestore_client, USERS_COLLECTION, get_next_id
from app.core.security import get_password_hash


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--email", required=True)
    parser.add_argument("--username", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--full-name", default="Admin")
    args = parser.parse_args()

    db = get_firestore_client()
    users = db.collection(USERS_COLLECTION)

    # find by email
    existing = None
    for d in users.where("email", "==", args.email).limit(1).stream():
        existing = d
        break

    hashed = get_password_hash(args.password)

    if existing:
        data = existing.to_dict() or {}
        data.update(
            {
                "username": args.username,
                "full_name": args.full_name,
                "hashed_password": hashed,
                "is_active": True,
                "is_admin": True,
                "updated_at": datetime.utcnow(),
            }
        )
        existing.reference.set(data)
        print(f"Updated existing user {args.email} -> is_admin=True")
        return

    user_id = await get_next_id(USERS_COLLECTION)
    payload = {
        "id": user_id,
        "email": args.email,
        "username": args.username,
        "full_name": args.full_name,
        "hashed_password": hashed,
        "is_active": True,
        "is_admin": True,
        "created_at": datetime.utcnow(),
        "updated_at": None,
    }
    users.document(str(user_id)).set(payload)
    print(f"Created admin user {args.email} with id={user_id}")


if __name__ == "__main__":
    asyncio.run(main())

