"""Home schemas for "accessible homes" responses.

We return the base Home fields plus the user's role in that home.
"""

from typing import Literal, Optional
from datetime import datetime

from pydantic import BaseModel, ConfigDict


HomeRole = Literal["owner", "admin", "member", "guest"]


class HomeAccessibleResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    address: Optional[str] = None
    owner_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    # role of the current user within this home
    role: HomeRole

    model_config = ConfigDict(from_attributes=True)

