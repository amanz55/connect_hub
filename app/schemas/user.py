from typing import Optional, List
from app.schemas.media import CloudinaryUploadInfo, EmbeddedMediaOut  # Assuming this is the correct import path
from pydantic import BaseModel, EmailStr, Field, ConfigDict


# Shared base
class UserBase(BaseModel):
    email: EmailStr
    username: str
    bio: Optional[str] = None

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "john.doe@example.com",
                "username": "johnny",
                "bio": "Hello, I'm John Doe!"
            }
        }
    )


class UserCreate(UserBase):
    password: str

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "john.doe@example.com",
                "username": "johnny",
                "password": "strongpassword123",
                "bio": "Hello, I'm John Doe!"
            }
        }
    )

class UserCreateRequest(UserCreate): # Inherits email, username, bio, password
    """
    Schema for the request body when creating a new user.
    Includes core user details and optionally, information about a
    pre-uploaded profile picture (CloudinaryUploadInfo from Step 2 of your flow).
    """
    profile_picture_info: Optional[CloudinaryUploadInfo] = None # <-- NEW FIELD

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "jane.doe@example.com",
                "username": "janey",
                "password": "supersecretpassword",
                "bio": "Loves hiking and FastAPI!",
                "profile_picture_info": { # Example if a profile picture was pre-uploaded
                    "original_upload_filename": "avatar.png",
                    "cloudinary_url": "https://res.cloudinary.com/your_cloud/image/upload/v1/avatar_public_id.png",
                    "public_id": "folder/avatar_public_id",
                    "resource_type": "image",
                    "format": "png",
                    "size_bytes": 12345,
                    "width": 200,
                    "height": 200,
                    "duration": None # Not applicable for images
                }
            }
        }
    )


class UserLogin(BaseModel):
    email: EmailStr
    password: str

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "john.doe@example.com",
                "password": "strongpassword123"
            }
        }
    )


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    username: Optional[str] = None
    password: Optional[str] = None
    is_active: Optional[bool] = None
    bio: Optional[str] = None

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "new.john@example.com",
                "username": "johnny_updated",
                "bio": "Updated bio",
                "password": "newsecurepass456",
                "is_active": True
            }
        }
    )


class UserOut(UserBase):
    id: int
    is_active: bool
    is_superuser: bool
    profile_pictures: Optional[List[EmbeddedMediaOut]] = None # <-- NEW: For profile pictures

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "email": "john.doe@example.com",
                "username": "johnny",
                "bio": "Hello, I'm John Doe!",
                "is_active": True,
                "is_superuser": False,
                "profile_pictures": [
                    {
                        "id": 101,
                        "media_type": "image",
                        "url": "https://res.cloudinary.com/...",
                        "public_id_cloudinary": "folder/latest_profile_id",
                        # ... other EmbeddedMediaOut fields ...
                        "created_at": "2023-10-28T10:00:00Z"
                    },
                    {
                        "id": 101,
                        "media_type": "image",
                        "url": "https://res.cloudinary.com/...",
                        "public_id_cloudinary": "folder/latest_profile_id",
                        # ... other EmbeddedMediaOut fields ...
                        "created_at": "2023-10-28T10:00:00Z"
                    }
                ]
            }
        }
    )


class UserInDB(UserOut):
    hashed_password: str

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": 1,
                "email": "john.doe@example.com",
                "username": "johnny",
                "is_active": True,
                "is_superuser": False,
                "profile_pictures": [], # Example if no profile pictures
                "hashed_password": "$2b$12$abcdefg..."  # bcrypt example
            }
        }
    )


# 🎯 Formal response with message for registration, login, etc.
class MessageWithUser(BaseModel):
    message: str
    user: UserOut

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "message": "User successfully registered",
                "user": {
                    "id": 1,
                    "email": "john.doe@example.com",
                    "username": "johnny",
                    "bio": "A short bio here.", # Added bio
                    "is_active": True,
                    "is_superuser": False,
                    "profile_pictures": [] # Added profile_pictures
                }
            }
        }
    )


class LoginResponse(BaseModel):
    message: str
    access_token: str
    token_type: str = Field(default="bearer")
    user: UserOut

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "message": "Login successful",
                "access_token": "eyJhbGciOiJIUzI1NiIsInR...",
                "token_type": "bearer",
                "user": {
                    "id": 1,
                    "email": "john.doe@example.com",
                    "username": "johnny",
                    "bio": "Welcome back!", # Added bio
                    "is_active": True,
                    "is_superuser": False,
                    "profile_pictures": [] # Added profile_pictures
                }
            }
        }
    )
