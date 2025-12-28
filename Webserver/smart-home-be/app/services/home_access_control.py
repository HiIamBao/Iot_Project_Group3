"""Home access control helpers.

Single source of truth for authorizing access to a home.

Allowed if:
- user is the home owner (home.owner_id == user_id), OR
- user is a member under homes/{homeId}/members/{userId}

Returns:
- 404 if home doesn't exist
- 403 if user not authorized
"""

from fastapi import HTTPException, status
from google.cloud.firestore_v1.base_client import BaseClient

from app.repositories.home_repository import HomeRepository
from app.repositories.home_membership_repository import HomeMembershipRepository


async def verify_home_access(home_id: int, user_id: int, db: BaseClient) -> None:
    home_repo = HomeRepository(db)
    home = await home_repo.get_by_id(home_id)
    if not home:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Home not found")

    if home.owner_id == user_id:
        return

    mem_repo = HomeMembershipRepository(db)
    membership = await mem_repo.get_member(home_id, user_id)
    if membership:
        return

    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this home")

