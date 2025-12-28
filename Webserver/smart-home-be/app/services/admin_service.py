"""Admin service for user/home assignment management."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from fastapi import HTTPException, status
from google.cloud.firestore_v1.base_client import BaseClient

from app.repositories.user_repository import UserRepository
from app.repositories.home_repository import HomeRepository
from app.repositories.home_membership_repository import HomeMembershipRepository


HomeRole = Literal["owner", "member"]


class AdminService:
    def __init__(self, db: BaseClient):
        self.users = UserRepository(db)
        self.homes = HomeRepository(db)
        self.memberships = HomeMembershipRepository(db)

    async def list_users(self, limit: int = 200) -> List[Dict[str, Any]]:
        # UserRepository doesn't expose list_all, so we stream Firestore directly via repo internals.
        docs = self.users.collection.limit(limit).stream()  # type: ignore
        return [{"id": d.to_dict().get("id"), **(d.to_dict() or {})} for d in docs]

    async def list_homes(self, limit: int = 200) -> List[Dict[str, Any]]:
        docs = self.homes.collection.limit(limit).stream()  # type: ignore
        return [{"id": d.to_dict().get("id"), **(d.to_dict() or {})} for d in docs]

    async def assign_user_to_home(self, home_id: int, user_id: int, role: HomeRole) -> Dict[str, Any]:
        home = await self.homes.get_by_id(home_id)
        if not home:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Home not found")

        user = await self.users.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        existing = await self.memberships.get_member(home_id, user_id)
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User already assigned to this home")

        # If role=owner, also set home.owner_id
        if role == "owner":
            await self.homes.update(home_id, type("_", (), {"name": None, "description": None})())  # no-op
            # set owner_id directly
            self.homes.collection.document(str(home_id)).update({"owner_id": user_id})  # type: ignore

        payload = await self.memberships.add_member(home_id, user_id, role)
        return {"home_id": home_id, **payload}

    async def remove_user_from_home(self, home_id: int, user_id: int) -> None:
        home = await self.homes.get_by_id(home_id)
        if not home:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Home not found")

        ok = await self.memberships.remove_member(home_id, user_id)
        if not ok:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership not found")

    async def list_home_members(self, home_id: int) -> List[Dict[str, Any]]:
        home = await self.homes.get_by_id(home_id)
        if not home:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Home not found")
        return await self.memberships.list_members(home_id)

