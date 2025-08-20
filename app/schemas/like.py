# app/schemas/like.py

from typing import Optional, Annotated # Ensure List is imported
from pydantic import BaseModel, ConfigDict, conint, Field
from datetime import datetime
from enum import Enum as PythonEnum

# Import UserOut for nested representation in LikeRead
# and EmbeddedMediaOut for the profile_pictures example within UserOut
from .user import UserOut
# from .media import EmbeddedMediaOut # Assuming EmbeddedMediaOut is in app/schemas/media.py

# --- Pydantic Enum for Like Target Type ---
class LikeTargetType(str, PythonEnum):
    POST = "POST"
    COMMENT = "COMMENT"

# --- Schema for Client's Request to Like/Unlike an Entity ---
class LikeActionRequest(BaseModel):
    target_id: Annotated[int, conint(gt=0)] = Field(
        ...,
        description="The ID of the post or comment being liked/unliked."
    )
    target_type: LikeTargetType = Field(
        ...,
        description="The type of the entity being targeted (e.g., 'POST', 'COMMENT')."
    )

    model_config = ConfigDict(
        use_enum_values=True,
        json_schema_extra={
            "example": {
                "target_id": 123,
                "target_type": "POST" # Example: Liking a Post
            }
        }
    )

# --- Internal Schema for Creating a Like Record in the Database (for CRUD functions) ---
class LikeCreateInternal(BaseModel):
    user_id: int
    post_id: Optional[int] = None
    comment_id: Optional[int] = None

    model_config = ConfigDict(
        json_schema_extra={
            "example_like_post": { # Example for liking a post
                "user_id": 101,
                "post_id": 202,
                "comment_id": None
            },
            "example_like_comment": { # Example for liking a comment
                "user_id": 102,
                "post_id": None,
                "comment_id": 303
            }
        }
    )

# --- Schema for API Output when a Like Record is Read from the Database ---
class LikeRead(BaseModel):
    id: int
    user_id: int
    post_id: Optional[int] = None
    comment_id: Optional[int] = None
    created_at: datetime
    user: UserOut # User who made the like (eagerly loaded via lazy="joined")

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "user_id": 101,
                "post_id": 202, # Example: This like is for a post
                "comment_id": None,
                "created_at": "2023-10-29T10:00:00Z",
                "user": { # Example of UserOut structure
                    "id": 101,
                    "email": "liker@example.com",
                    "username": "liker_user",
                    "bio": "I like things!",
                    "is_active": True,
                    "is_superuser": False,
                    "profile_pictures": [ # Example if user has profile pictures
                        {
                            "id": 301,
                            "media_type": "image",
                            "url": "https://res.cloudinary.com/your_cloud/image/upload/v1/profile_pic_id.jpg",
                            "public_id_cloudinary": "user_profiles/liker_user_avatar",
                            "original_filename_db": "avatar.png",
                            "file_format_db": "png",
                            "size_bytes_db": 50000,
                            "width_px_db": 200,
                            "height_px_db": 200,
                            "duration_sec_db": None,
                            "created_at": "2023-01-15T10:00:00Z"
                        }
                    ]
                }
            }
        }
    )

# --- Schema for a Standardized Success Response after a Like/Unlike Action ---
class LikeActionResponse(BaseModel):
    message: str = Field(..., description="A confirmation message for the action performed.")
    target_id: int = Field(..., description="The ID of the entity that was liked/unliked.")
    target_type: LikeTargetType = Field(..., description="The type of the entity that was liked/unliked.")
    action: str = Field(..., description="The action performed (e.g., 'liked', 'unliked').")
    current_likes_count: Optional[int] = Field(
        None,
        description="The new total number of likes for the target entity after this action."
    )

    model_config = ConfigDict(
        use_enum_values=True, # For target_type enum
        json_schema_extra={
            "example": {
                "message": "Post successfully liked.",
                "target_id": 123,
                "target_type": "POST",
                "action": "liked",
                "current_likes_count": 15
            }
        }
    )