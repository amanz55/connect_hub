from typing import Optional
from passlib.context import CryptContext
from jose import JWTError, jwt
from datetime import datetime, timedelta, timezone
from app.core.config import SECRET_KEY, ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES, EMAIL_VERIFY_EXPIRE_MINUTES

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def hash_password(password):
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: timedelta = None) -> str:
    # Create a copy of the input data to avoid modifying the original
    to_encode = data.copy()

    # Set expiration time, using the default expiry duration if not provided
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))

    to_encode.update({"exp": expire})

    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def create_email_verification_token(data: dict, expires_delta: timedelta = None) -> str:
    to_encode = data.copy()
    print(f"Value of EMAIL_VERIFY_EXPIRE_MINUTES: {EMAIL_VERIFY_EXPIRE_MINUTES}, type: {type(EMAIL_VERIFY_EXPIRE_MINUTES)}")
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=EMAIL_VERIFY_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def decode_email_verification_token(token: str) -> Optional[str]:
    # from jose import JWTError
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload.get("sub")  # email
    except JWTError:
        return None

def decode_access_token(token: str) -> Optional[str]: # Returns subject (e.g., email) or None
    """
    Decodes the JWT access token.
    Returns the subject (e.g., email string) if token is valid and contains 'sub', else None.
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        subject: Optional[str] = payload.get("sub")
        # Optionally, you could add more checks here, e.g., token type if you include 'type' claim
        if subject is None:
            return None # Or raise an exception if 'sub' is strictly mandatory for a valid token
        return subject
    except JWTError: # Catches various errors: ExpiredSignatureError, InvalidSignatureError, etc.
        return None


