
import logging
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer # Import base class
from sqlalchemy.orm import Session

# Assuming these are your correct import paths:
from app.database import SessionLocal
from app.core.security import decode_access_token
from app.crud import user as user_crud
from app.models import user as user_models

logger = logging.getLogger(__name__)

# --- OAuth2 Password Bearer Schemes ---
# Scheme for mandatory authentication (FastAPI raises 401 if token missing/invalid)
oauth2_scheme_mandatory = OAuth2PasswordBearer(tokenUrl="/users/login")

# Scheme for optional authentication (FastAPI allows request to proceed, token will be None if missing/invalid)
oauth2_scheme_optional = OAuth2PasswordBearer(tokenUrl="/users/login", auto_error=False) # auto_error=False is key

# --- Database Dependency ---
def get_db():
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- Authentication Dependencies ---
async def get_current_active_user( # Your existing mandatory authentication
    token: str = Depends(oauth2_scheme_mandatory),
    db: Session = Depends(get_db)
) -> user_models.User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    user_identifier: Optional[str] = decode_access_token(token=token)
    if user_identifier is None:
        logger.warning("Mandatory token decoding failed or no user identifier.")
        raise credentials_exception

    user = user_crud.get_user_by_email(db, email=user_identifier) # Or by ID if your 'sub' is ID
    if user is None:
        logger.warning(f"User (from mandatory token) with identifier '{user_identifier}' not found.")
        raise credentials_exception

    if not user.is_active:
        logger.warning(f"User (from mandatory token) {user.email} is inactive. Access denied.")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Inactive user")

    logger.info(f"Authenticated active user (mandatory): {user.email} (ID: {user.id})")
    return user

async def get_current_active_user_optional( # New function for optional authentication
    token: Optional[str] = Depends(oauth2_scheme_optional), # Uses the optional scheme
    db: Session = Depends(get_db)
) -> Optional[user_models.User]:
    """
    Optionally retrieves the current active user from a JWT token.
    - If no token is provided, or if the token is invalid, returns None.
    - If a token is provided for an inactive user, returns None.
    """
    if not token:
        logger.debug("No token provided for optional authentication, proceeding as anonymous.")
        return None

    user_identifier: Optional[str] = decode_access_token(token=token)
    if user_identifier is None:
        logger.debug("Optional token provided but was invalid or could not be decoded.")
        return None

    user = user_crud.get_user_by_email(db, email=user_identifier) # Or by ID if your 'sub' is ID
    if user is None:
        logger.debug(f"User for identifier '{user_identifier}' (from optional token) not found in DB.")
        return None

    if not user.is_active:
        logger.debug(f"User {user.email} (from optional token) is inactive, treating as anonymous.")
        return None

    logger.debug(f"Optional authentication successful for active user: {user.email} (ID: {user.id})")
    return user

# Optional: get_current_active_superuser (can be added if needed)
# async def get_current_active_superuser(...):