"""Firestore repository for home memberships.

Data model:
- homes/{homeId}/members/{userId}
  { user_id, role, created_at }

We store a subcollection under each home to keep membership close to the home.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from google.cloud.firestore_v1.base_client import BaseClient


class HomeMembershipRepository:
    def __init__(self, db: BaseClient):
        self.db = db

    def _members_col(self, home_id: int):
        return self.db.collection("homes").document(str(home_id)).collection("members")

    async def list_members(self, home_id: int, limit: int = 200) -> List[Dict[str, Any]]:
        docs = self._members_col(home_id).limit(limit).stream()
        out: List[Dict[str, Any]] = []
        for d in docs:
            data = d.to_dict() or {}
            out.append({"user_id": int(d.id), **data})
        return out

    async def get_member(self, home_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        doc = self._members_col(home_id).document(str(user_id)).get()
        if not doc.exists:
            return None
        data = doc.to_dict() or {}
        return {"user_id": user_id, **data}

    async def add_member(self, home_id: int, user_id: int, role: str) -> Dict[str, Any]:
        payload = {
            "user_id": user_id,
            "role": role,
            "created_at": datetime.utcnow(),
        }
        self._members_col(home_id).document(str(user_id)).set(payload)
        return payload

    async def remove_member(self, home_id: int, user_id: int) -> bool:
        ref = self._members_col(home_id).document(str(user_id))
        doc = ref.get()
        if not doc.exists:
            return False
        ref.delete()
        return True

