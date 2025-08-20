# app/schemas/post.py

from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field
from datetime import datetime # For created_at, updated_at

# Import Enums from your model file
# This assumes PostVisibility is a Python Enum defined in your app/models/post.py
# e.g., from enum import Enum as PythonEnum
#       class PostVisibility(PythonEnum): PUBLIC = "PUBLIC"; FOLLOWERS = "FOLLOWERS"
from app.models.post import PostVisibility

# Import schemas for related data
from app.schemas.user import UserOut
from app.schemas.media import EmbeddedMediaOut, CloudinaryUploadInfo

# --- Base Pydantic model for common Post data ---
class PostBase(BaseModel):
    content: Optional[str] = None
    visibility: PostVisibility = PostVisibility.PUBLIC

    model_config = ConfigDict(
        use_enum_values=True # Ensures 'visibility' enum is handled for schema/serialization
    )

# --- Schema for Client Request to Create a Post ---
class PostCreateRequest(PostBase): # Inherits content, visibility, and model_config from PostBase
    """
    Schema for the client's request to create a new post.
    Includes core post data and optionally, information about pre-uploaded media.
    user_id will be derived from the authenticated user in the API endpoint.
    """
    is_draft: Optional[bool] = True # Client can specify, defaults to True if not provided
    media_items_info: Optional[List[CloudinaryUploadInfo]] = None

    # If defining json_schema_extra, ensure use_enum_values is not inadvertently overridden
    # Pydantic V2 model_config inheritance should merge them.
    model_config = ConfigDict(
        # use_enum_values=True is inherited from PostBase
        json_schema_extra={
            "example": {
                "content": "Check out this amazing view! #travel",
                "visibility": "PUBLIC", # String value will be converted to Enum member
                "is_draft": False,
                "media_items_info": [
                    {
                        "original_upload_filename": "vacation_pic1.jpg",
                        "cloudinary_url": "https://res.cloudinary.com/your_cloud/image/upload/v1/pic1_id.jpg",
                        "public_id": "folder/pic1_id",
                        "resource_type": "image",
                        "format": "jpg",
                        "size_bytes": 102400,
                        "width": 1920,
                        "height": 1080,
                        "duration": None
                    }
                ]
            }
        }
    )

# --- Internal Schema for Creating a Post in CRUD ---
class PostCreateInternal(BaseModel):
    """
    Internal schema for passing data to the crud.post.create_post function.
    user_id is derived from the authenticated user in the endpoint.
    Media association is handled separately by the endpoint after the core Post DB record is created.
    """
    user_id: int
    content: Optional[str] = None
    visibility: PostVisibility
    is_draft: bool

    model_config = ConfigDict(
        use_enum_values=True # For consistent handling of 'visibility' enum
    )

# --- Schema for Reading/Returning Post Data ---
class PostRead(PostBase): # Inherits content, visibility, and model_config from PostBase
    """
    Schema for returning complete post data to the client.
    Includes denormalized counts and resolved relationships for user and media.
    """
    id: int
    user_id: int
    is_draft: bool
    created_at: datetime
    updated_at: datetime

    likes_count: int
    comments_count: int
    shares_count: int

    user: UserOut
    media: List[EmbeddedMediaOut] = []

    model_config = ConfigDict(
        from_attributes=True,
        # use_enum_values=True is inherited from PostBase
        json_schema_extra={
            "example": {
                "id": 101,
                "content": "My latest adventure!",
                "visibility": "PUBLIC",
                "user_id": 1,
                "is_draft": False,
                "created_at": "2023-10-28T10:00:00Z",
                "updated_at": "2023-10-28T10:05:00Z",
                "likes_count": 15,
                "comments_count": 3,
                "shares_count": 1,
                "user": {
                    "id": 1, "email": "user@example.com", "username": "testuser",
                    "bio": "Bio here", "is_active": True, "is_superuser": False,
                    "profile_pictures": []
                },
                "media": [
                    {
                        "id": 201, "media_type": "image",
                        "url": "https://res.cloudinary.com/your_cloud/image/upload/v1/media_id.jpg",
                        "public_id_cloudinary": "folder/media_id",
                        "original_filename_db": "adventure.jpg",
                        "file_format_db": "jpg",
                        "size_bytes_db": 204800,
                        "width_px_db": 1024,
                        "height_px_db": 768,
                        "duration_sec_db": None,
                        "created_at": "2023-10-28T10:00:05Z"
                    }
                ]
            }
        }
    )

# --- Schema for Client Request to Update a Post ---
class PostUpdateRequest(BaseModel):
    """
    Schema for the client's request to update an existing post.
    All fields are optional.
    """
    content: Optional[str] = None
    visibility: Optional[PostVisibility] = None
    is_draft: Optional[bool] = None

    model_config = ConfigDict(
        use_enum_values=True, # For 'visibility' enum
        json_schema_extra={
            "example": {
                "content": "An updated thought on my adventure!",
                "visibility": "FOLLOWERS",
                "is_draft": False
            }
        }
    )

# --- Internal Schema for Updating a Post in CRUD ---
class PostUpdateInternal(BaseModel):
    """
    Internal schema for passing data to the crud.post.update_post function.
    Contains only the fields that can be directly updated on the Post model.
    """
    content: Optional[str] = None
    visibility: Optional[PostVisibility] = None
    is_draft: Optional[bool] = None

    model_config = ConfigDict(
        use_enum_values=True # For 'visibility' enum
    )


class PaginatedPostResponse(BaseModel):
    """
    Represents a paginated list of posts.
    """
    total: int = Field(..., description="Total number of posts matching the query criteria.")
    skip: int = Field(..., description="Number of items skipped (offset for the current page).")
    limit: int = Field(..., description="Maximum number of items requested and returned in this page.")
    items: List[PostRead] = Field(..., description="The list of post items for the current page.")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "total": 125,
                "skip": 20,
                "limit": 10,
                "items": [
                    { # Example of one PostRead item
                        "id": 101,
                        "content": "My first amazing adventure post!",
                        "visibility": "PUBLIC", # Enum value due to PostRead's config
                        "user_id": 1,
                        "is_draft": False,
                        "created_at": "2023-10-28T10:00:00Z",
                        "updated_at": "2023-10-28T10:05:00Z",
                        "likes_count": 15,
                        "comments_count": 3,
                        "shares_count": 1,
                        "user": {
                            "id": 1,
                            "email": "user@example.com",
                            "username": "testuser",
                            "bio": "Bio here",
                            "is_active": True,
                            "is_superuser": False,
                            "profile_pictures": [] # Assuming EmbeddedMediaOut for profile_pictures
                        },
                        "media": [
                            {
                                "id": 201,
                                "media_type": "image", # Enum value due to EmbeddedMediaOut's config
                                "url": "https://res.cloudinary.com/your_cloud/image/upload/v1/media_id.jpg",
                                "public_id_cloudinary": "folder/media_id",
                                "original_filename_db": "adventure.jpg",
                                "file_format_db": "jpg",
                                "size_bytes_db": 204800,
                                "width_px_db": 1024,
                                "height_px_db": 768,
                                "duration_sec_db": None,
                                "created_at": "2023-10-28T10:00:05Z"
                            }
                        ]
                    },
                    { # Another example PostRead item
                        "id": 102,
                        "content": "Another public thought.",
                        "visibility": "PUBLIC",
                        "user_id": 2,
                        "is_draft": False,
                        "created_at": "2023-10-29T11:00:00Z",
                        "updated_at": "2023-10-29T11:00:00Z",
                        "likes_count": 5,
                        "comments_count": 0,
                        "shares_count": 0,
                        "user": {
                            "id": 2,
                            "email": "user2@example.com",
                            "username": "anotheruser",
                            "bio": "Another bio.",
                            "is_active": True,
                            "is_superuser": False,
                            "profile_pictures": []
                        },
                        "media": []
                    }
                    # ... more PostRead items up to 'limit'
                ]
            }
        }
    )