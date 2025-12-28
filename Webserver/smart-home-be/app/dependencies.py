"""
Dependencies for FastAPI routes.
"""

from typing import Annotated
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from google.cloud.firestore_v1.base_client import BaseClient

from app.core.database import get_firestore_client
from app.core.security import decode_access_token
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserResponse

# OAuth2 scheme for token authentication
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


async def get_db() -> BaseClient:
    """
    Dependency for getting Firestore client.
    
    Usage:
        @app.get("/users")
        async def get_users(db = Depends(get_db)):
            ...
    """
    return get_firestore_client()


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[BaseClient, Depends(get_db)]
) -> UserResponse:
    """
    Dependency to get the current authenticated user from JWT token.
    
    Usage:
        @app.get("/me")
        async def get_me(current_user: UserResponse = Depends(get_current_user)):
            return current_user
    
    Raises:
        HTTPException: If token is invalid or user not found
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    # Decode token
    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception
    
    # Get user ID from token
    user_id_str: str = payload.get("sub")
    if user_id_str is None:
        raise credentials_exception
    
    try:
        user_id = int(user_id_str)
    except ValueError:
        raise credentials_exception
    
    # Get user from database
    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(user_id)
    
    if user is None:
        raise credentials_exception
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user"
        )
    
    return UserResponse.model_validate(user)


# Type alias for dependency injection
CurrentUser = Annotated[UserResponse, Depends(get_current_user)]
DatabaseSession = Annotated[BaseClient, Depends(get_db)]
