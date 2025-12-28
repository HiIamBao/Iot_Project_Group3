"""Admin router.

Admin-only endpoints for user/home management.

Endpoints:
- GET /admin/users
- GET /admin/homes
- GET /admin/homes/{home_id}/members
- POST /admin/homes/{home_id}/members
- DELETE /admin/homes/{home_id}/members/{user_id}

Security:
Requires authentication and current_user.is_admin == True.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies import CurrentUser, DatabaseSession
from app.repositories.home_membership_repository import HomeMembershipRepository
from app.repositories.home_repository import HomeRepository
from app.repositories.user_repository import UserRepository
from app.schemas.admin import (
    AdminHomeMemberResponse,
    AdminHomeResponse,
    AdminUserResponse,
    AssignHomeMemberRequest,
)

router = APIRouter(prefix="/admin", tags=["Admin"])


async def require_admin(current_user: CurrentUser):
    """Ensure the authenticated user is an admin."""
    if not getattr(current_user, "is_admin", False):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return current_user


@router.get("/users", response_model=List[AdminUserResponse])
async def list_users(
    db: DatabaseSession,
    current_user=Depends(require_admin),
    q: Optional[str] = None,
    skip: int = 0,
    limit: int = 200,
):
    repo = UserRepository(db)
    users = await repo.list(skip=skip, limit=limit)

    if q:
        ql = q.lower()
        users = [
            u
            for u in users
            if (u.email and ql in u.email.lower())
            or (u.username and ql in u.username.lower())
            or (u.full_name and ql in u.full_name.lower())
        ]

    return [AdminUserResponse.model_validate(u) for u in users]


@router.get("/homes", response_model=List[AdminHomeResponse])
async def list_homes(
    db: DatabaseSession,
    current_user=Depends(require_admin),
    skip: int = 0,
    limit: int = 200,
):
    # HomeRepository only supports list_by_owner; admin needs list all.
    # We query Firestore directly via collection scan.
    homes_col = db.collection("homes").order_by("id").offset(skip).limit(limit)
    docs = homes_col.stream()
    out: List[AdminHomeResponse] = []
    for d in docs:
        data = d.to_dict() or {}
        out.append(AdminHomeResponse.model_validate(data))
    return out


@router.get("/homes/{home_id}/members", response_model=List[AdminHomeMemberResponse])
async def list_home_members(
    home_id: int,
    db: DatabaseSession,
    current_user=Depends(require_admin),
):
    # Validate home exists
    home_repo = HomeRepository(db)
    home = await home_repo.get_by_id(home_id)
    if not home:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Home not found")

    mem_repo = HomeMembershipRepository(db)
    members = await mem_repo.list_members(home_id)

    user_repo = UserRepository(db)
    enriched: List[AdminHomeMemberResponse] = []
    for m in members:
        user = await user_repo.get_by_id(int(m["user_id"]))
        enriched.append(
            AdminHomeMemberResponse(
                user_id=int(m["user_id"]),
                role=m.get("role", "member"),
                created_at=m.get("created_at"),
                user=AdminUserResponse.model_validate(user) if user else None,
            )
        )
    return enriched


@router.post(
    "/homes/{home_id}/members",
    response_model=AdminHomeMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
async def assign_user_to_home(
    home_id: int,
    body: AssignHomeMemberRequest,
    db: DatabaseSession,
    current_user=Depends(require_admin),
):
    home_repo = HomeRepository(db)
    if not await home_repo.get_by_id(home_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Home not found")

    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(body.user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    mem_repo = HomeMembershipRepository(db)
    existing = await mem_repo.get_member(home_id, body.user_id)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User is already a member of this home",
        )

    created = await mem_repo.add_member(home_id, body.user_id, body.role)
    return AdminHomeMemberResponse(
        user_id=body.user_id,
        role=created.get("role"),
        created_at=created.get("created_at"),
        user=AdminUserResponse.model_validate(user),
    )


@router.delete("/homes/{home_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_user_from_home(
    home_id: int,
    user_id: int,
    db: DatabaseSession,
    current_user=Depends(require_admin),
):
    # Validate home exists
    home_repo = HomeRepository(db)
    if not await home_repo.get_by_id(home_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Home not found")

    mem_repo = HomeMembershipRepository(db)
    removed = await mem_repo.remove_member(home_id, user_id)
    if not removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership not found")

