# File: app/models/media.py
from sqlalchemy import Column, Integer, String, DateTime, Enum as SqlEnum, Float # Added Float for duration
from enum import Enum
from app.database import Base # Assuming your Base is defined here
from datetime import datetime, timezone

# Enum for Media Types: Image, Video, etc.
# These enums remain the same
class MediaType(Enum):
    IMAGE = "IMAGE"
    VIDEO = "VIDEO"
    AUDIO = "AUDIO"
    DOCUMENT = "DOCUMENT"

# Enum for Media Owner Types: Post, Comment, User, etc.
# These enums remain the same
class MediaOwnerType(Enum):
    POST = "POST"
    COMMENT = "COMMENT"
    USER = "USER"
    CHAT = "CHAT"

# Media Model: Stores media information like URL, type, and the entity it's associated with.
class Media(Base):
    __tablename__ = "media"

    # --- Core Columns (Existing) ---
    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(Integer, nullable=False, index=True) # Added index to owner_id for faster lookups by owner
    owner_type = Column(SqlEnum(MediaOwnerType), nullable=False) # Added name to SqlEnum for some DBs
    media_type = Column(SqlEnum(MediaType), nullable=False) # Added name to SqlEnum
    url = Column(String(1024), nullable=False)  # Increased String length for potentially long Cloudinary URLs
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc)) # Using lambda for default

    # --- New Columns for Cloudinary Metadata ---
    public_id_cloudinary = Column(String(255), nullable=False, unique=True, index=True)
        # Why: Essential for managing the asset on Cloudinary (e.g., deletion).
        # nullable=False: Every media record in your DB should correspond to a Cloudinary asset.
        # unique=True: Ensures no two DB records point to the same Cloudinary asset.
        # index=True: For fast lookups if you need to find a media record by its Cloudinary public_id.
        # String(255): A reasonable length for Cloudinary public_ids.

    original_filename_db = Column(String(512), nullable=True)
        # Why: The original filename uploaded by the user. Useful for display and context.
        # nullable=True: Might not always be critical, or could be very long.
        # String(512): Accommodates longer filenames.

    file_format_db = Column(String(20), nullable=True)
        # Why: The actual format of the file as stored on Cloudinary (e.g., "jpg", "mp4", "pdf").
        # nullable=True: While good to have, might be considered optional.
        # String(20): Sufficient for common format extensions.

    size_bytes_db = Column(Integer, nullable=True)
        # Why: File size in bytes.
        # nullable=True: Metadata might not always be available or critical for all use cases.

    width_px_db = Column(Integer, nullable=True)
        # Why: Width in pixels (for images/videos).
        # nullable=True: Only applicable to visual media.

    height_px_db = Column(Integer, nullable=True)
        # Why: Height in pixels (for images/videos).
        # nullable=True: Only applicable to visual media.

    duration_sec_db = Column(Float, nullable=True)
        # Why: Duration in seconds (for videos/audio).
        # nullable=True: Only applicable to time-based media.

    def __repr__(self):
        return (f"<Media(id={self.id}, owner_id={self.owner_id}, "
                f"media_type='{self.media_type.value if self.media_type else None}', "
                f"public_id='{self.public_id_cloudinary}')>")




# from sqlalchemy import Column, Integer, String, DateTime, Enum as SqlEnum
# from enum import Enum
# from app.database import Base
# from datetime import datetime, timezone



# # Enum for Media Types: Image, Video, etc.
# class MediaType(Enum):
#     IMAGE = "image"
#     VIDEO = "video"
#     AUDIO = "audio"
#     DOCUMENT = "document"  # You can add more media types as needed

# # Enum for Media Owner Types: Post, Comment, User, etc.
# class MediaOwnerType(Enum):
#     POST = "post"
#     COMMENT = "comment"
#     USER = "user"
#     CHAT = "chat"  # You can add more owner types based on new models

# # Media Model: Stores media information like URL, type, and the entity it's associated with.
# class Media(Base):
#     __tablename__ = "media"

#     # Columns
#     id = Column(Integer, primary_key=True, index=True)
#     owner_id = Column(Integer, nullable=False)  # ID of the entity (Post, Comment, etc.)
#     owner_type = Column(SqlEnum(MediaOwnerType), nullable=False)  # Type of entity (Post, Comment, etc.)
#     media_type = Column(SqlEnum(MediaType), nullable=False)  # Type of media (Image, Video, etc.)
#     url = Column(String, nullable=False)  # URL of the media (for storage location)
#     created_at = Column(DateTime, default=datetime.now(timezone.utc))

#     def __repr__(self):
#         return f"<Media(id={self.id}, owner_id={self.owner_id}, media_type='{self.media_type.value}')>"
