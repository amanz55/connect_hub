# app/schemas/media.py
from enum import Enum as PyEnum
from typing import List, Optional, Dict
from pydantic import BaseModel, HttpUrl, ConfigDict
from datetime import datetime

# --- Pydantic Enums (Mirroring SQLAlchemy Enums from your models.media) ---
# These should align with the string values if your DB enums are just strings,
# or you can import your actual Python enums from models if they are defined there.

class MediaType(str, PyEnum):
    IMAGE = "IMAGE"
    VIDEO = "VIDEO"
    AUDIO = "AUDIO"
    DOCUMENT = "DOCUMENT"

class MediaOwnerType(str, PyEnum):
    POST = "POST"
    COMMENT = "COMMENT"
    USER = "USER"
    CHAT = "CHAT"

# --- Schemas for Step 1: Cloudinary Upload Process (Client -> Backend -> Cloudinary -> Backend -> Client) ---

class CloudinaryUploadInfo(BaseModel):
    """
    Detailed information about a single file successfully uploaded to Cloudinary.
    This is returned by the Step 1 (Cloudinary upload) endpoint for each successful file.
    This schema is also used by the client to send information about pre-uploaded
    media when creating an entity (e.g., User, Post).
    """
    original_upload_filename: str
    cloudinary_url: HttpUrl
    public_id: str
    resource_type: str # e.g., "image", "video", "raw" from Cloudinary
    format: str        # e.g., "jpg", "mp4", "pdf" from Cloudinary
    size_bytes: int
    width: Optional[int] = None
    height: Optional[int] = None
    duration: Optional[float] = None

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "original_upload_filename": "travel_image.jpeg",
                "cloudinary_url": "https://res.cloudinary.com/your_cloud_name/image/upload/v1625000000/my_folder/sample_public_id.jpeg",
                "public_id": "my_folder/sample_public_id",
                "resource_type": "image",
                "format": "jpeg",
                "size_bytes": 1048576,
                "width": 1920,
                "height": 1080,
                "duration": None
            }
        }
    )

class BatchCloudinaryUploadResponse(BaseModel):
    """
    Overall response from the Step 1 (Cloudinary upload) endpoint,
    summarizing the outcome of uploading multiple files.
    """
    succeeded_uploads: List[CloudinaryUploadInfo]
    failed_uploads: Dict[str, str] # Key: original_upload_filename, Value: error_message
    total_processed: int
    total_succeeded: int

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "succeeded_uploads": [
                    { # Example of one CloudinaryUploadInfo item
                        "original_upload_filename": "product_video.mp4",
                        "cloudinary_url": "https://res.cloudinary.com/your_cloud_name/video/upload/v1625000001/my_folder/video_public_id.mp4",
                        "public_id": "my_folder/video_public_id",
                        "resource_type": "video",
                        "format": "mp4",
                        "size_bytes": 5242880,
                        "width": 1280,
                        "height": 720,
                        "duration": 30.5
                    }
                ],
                "failed_uploads": {"oversized_image.png": "File size too large."},
                "total_processed": 2,
                "total_succeeded": 1
            }
        }
    )

# --- Schema for Internal DB Record Creation (Used by CRUD functions) ---

class MediaCreateInternal(BaseModel):
    """
    Internal schema used by CRUD functions to create a Media record in the database.
    This is typically populated from CloudinaryUploadInfo and owner details.
    The 'id' field is NOT included here as it's database-generated.
    """
    owner_id: int
    owner_type: MediaOwnerType # Pydantic enum
    media_type: MediaType    # Pydantic enum
    url: HttpUrl             # The Cloudinary secure_url
    public_id_cloudinary: str
    original_filename_db: Optional[str] = None
    file_format_db: Optional[str] = None
    size_bytes_db: Optional[int] = None
    width_px_db: Optional[int] = None
    height_px_db: Optional[int] = None
    duration_sec_db: Optional[float] = None

    # model_config = ConfigDict(...) # Add example if needed for internal clarity
    model_config = ConfigDict(
        use_enum_values=True # <--- ADDED
    )


# --- Schemas for API Output (Representing Media Records from DB) ---

class MediaOut(BaseModel):
    """
    Represents a Media database record when returned by the API (e.g., GET /media/{id}).
    Includes owner details, suitable for contexts where this information is needed.
    """
    id: int
    owner_id: int
    owner_type: MediaOwnerType
    media_type: MediaType
    url: HttpUrl
    public_id_cloudinary: str
    original_filename_db: Optional[str] = None
    file_format_db: Optional[str] = None
    size_bytes_db: Optional[int] = None
    width_px_db: Optional[int] = None
    height_px_db: Optional[int] = None
    duration_sec_db: Optional[float] = None
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
        use_enum_values=True,
        json_schema_extra={
            "example": {
                "id": 123, "owner_id": 45, "owner_type": "user", "media_type": "image",
                "url": "https://res.cloudinary.com/your_cloud/image/upload/v1/example_public_id.jpg",
                "public_id_cloudinary": "user_profiles/user45_avatar",
                "original_filename_db": "my_avatar.png", "file_format_db": "png",
                "size_bytes_db": 256000, "width_px_db": 500, "height_px_db": 500,
                "duration_sec_db": None, "created_at": "2024-06-27T12:30:00Z"
            }
        }
    )

class EmbeddedMediaOut(BaseModel):
    """
    Represents a Media DB record when embedded in another entity's response (e.g., User's profile pic, Post's media).
    Omits owner_id and owner_type as they are contextually implied by the parent entity.
    """
    id: int
    media_type: MediaType
    url: HttpUrl
    public_id_cloudinary: str
    original_filename_db: Optional[str] = None
    file_format_db: Optional[str] = None
    size_bytes_db: Optional[int] = None
    width_px_db: Optional[int] = None
    height_px_db: Optional[int] = None
    duration_sec_db: Optional[float] = None
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
        use_enum_values=True,
        json_schema_extra={
            "example": {
                "id": 123, "media_type": "image",
                "url": "https://res.cloudinary.com/your_cloud/image/upload/v1/example_public_id.jpg",
                "public_id_cloudinary": "user_profiles/user45_avatar",
                "original_filename_db": "my_avatar.png", "file_format_db": "png",
                "size_bytes_db": 256000, "width_px_db": 500, "height_px_db": 500,
                "duration_sec_db": None, "created_at": "2024-06-27T12:30:00Z"
            }
        }
    )

# --- Paginated List Response for Media ---

class PaginatedMediaResponse(BaseModel):
    """
    Standard paginated response structure for lists of Media objects.
    The 'items' field uses MediaOut by default, which includes owner details.
    Adjust to List[EmbeddedMediaOut] if the context implies ownership.
    """
    total: int
    skip: int
    limit: int
    items: List[MediaOut] # Or List[EmbeddedMediaOut] if more appropriate for the endpoint

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "total": 150, "skip": 20, "limit": 10,
                "items": [
                    { # Example of one MediaOut item in the list
                        "id": 145, "owner_id": 78, "owner_type": "post", "media_type": "video",
                        "url": "https://res.cloudinary.com/your_cloud/video/upload/v1/example_vid_id.mp4",
                        "public_id_cloudinary": "posts/post78_video",
                        "original_filename_db": "conference_talk.mp4", "file_format_db": "mp4",
                        "size_bytes_db": 15728640, "width_px_db": 1920, "height_px_db": 1080,
                        "duration_sec_db": 120.75, "created_at": "2024-06-27T14:00:00Z"
                    }
                ]
            }
        }
    )