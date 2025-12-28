"""Pydantic schemas for Admin endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Optional, Literal

from pydantic import BaseModel, ConfigDict, Field


class AdminUserResponse(BaseModel):
    id: int
    email: str
    username: str
    full_name: Optional[str] = None
    is_active: bool = True
    is_admin: bool = False

    model_config = ConfigDict(from_attributes=True)


class AdminHomeResponse(BaseModel):
    id: int
    name: str
    owner_id: int
    description: Optional[str] = None
    address: Optional[str] = None


HomeMemberRole = Literal["owner", "member", "admin", "guest"]


class AssignHomeMemberRequest(BaseModel):
    user_id: int = Field(..., description="Existing user ID")
    role: HomeMemberRole = Field("member")


class AdminHomeMemberResponse(BaseModel):
    user_id: int
    role: HomeMemberRole
    created_at: Optional[datetime] = None
    user: Optional[AdminUserResponse] = None

