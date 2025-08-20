
from fastapi import APIRouter, Depends, HTTPException, status, Query, File, UploadFile
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from typing import List, Dict

# Database and CRUD
from app.dependencies import get_db
import app.crud.media as media_crud
from app.models.media import MediaType # Import your DB Enum for mapping

# Updated Schemas from app.schemas.media
from app.schemas.media import (
    MediaOut,
    PaginatedMediaResponse,
    CloudinaryUploadInfo,
    BatchCloudinaryUploadResponse,
    # MediaType as PydanticMediaTypeEnum # Not strictly needed here if mapping to DB enum
)

# Cloudinary specific imports
import cloudinary
import cloudinary.uploader
# import cloudinary.api # Uncomment if using Admin API features directly

import os
from dotenv import load_dotenv

# Load environment variables from .env file for Cloudinary credentials
load_dotenv()

# --- Cloudinary Configuration ---
# Ensure this is robust and happens once at application startup.
# For this example, it's here, but in a real app, move to main.py or a config module.
if not all([os.getenv("CLOUDINARY_CLOUD_NAME"), os.getenv("CLOUDINARY_API_KEY"), os.getenv("CLOUDINARY_API_SECRET")]):
    print("Warning: CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, or CLOUDINARY_API_SECRET environment variables are not set.")
    # Depending on your app's strictness, you might raise an error or disable Cloudinary features.
else:
    try:
        cloudinary.config(
            cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
            api_key=os.getenv("CLOUDINARY_API_KEY"),
            api_secret=os.getenv("CLOUDINARY_API_SECRET"),
            secure=True,
        )
    except Exception as e:
        print(f"Error configuring Cloudinary: {e}")
        # Handle this error appropriately (e.g., log and exit, or disable Cloudinary dependent features)


router = APIRouter() # Prefix and tags will be handled in main.py

# --- Cloudinary Upload Constants (Consider moving to a config file) ---
IMAGE_MAX_BYTES = 7 * 1024 * 1024    # 7MB
VIDEO_MAX_BYTES = 50 * 1024 * 1024   # 50MB
# Max size for other types like audio, documents
AUDIO_MAX_BYTES = 20 * 1024 * 1024   # 20MB Example
DOCUMENT_MAX_BYTES = 15 * 1024 * 1024 # 15MB Example
DEFAULT_MAX_BYTES = 10 * 1024 * 1024 # Default fallback if type is ambiguous or not specifically limited


# Helper to determine Cloudinary resource_type for deletion based on your DB MediaType
def get_cloudinary_delete_resource_type(db_media_type: MediaType) -> str:
    if db_media_type == MediaType.IMAGE:
        return "image"
    elif db_media_type == MediaType.VIDEO:
        return "video"
    # Cloudinary often stores audio files with resource_type "video" if they have video-like codecs,
    # or "raw" if they are simpler audio formats. Deletion needs the correct one.
    # This might require storing Cloudinary's original resource_type at creation.
    # For simplicity here, we assume audio might be 'video' for deletion context.
    # A more robust solution would be to store the original Cloudinary resource_type.
    elif db_media_type == MediaType.AUDIO:
        return "video" # Or "raw", depending on how Cloudinary stores your audio
    elif db_media_type == MediaType.DOCUMENT:
        return "raw"
    return "raw" # Default fallback


@router.post(
    "/upload-to-cloudinary/", # Path for Step 1
    response_model=BatchCloudinaryUploadResponse,
    status_code=status.HTTP_200_OK
)
async def upload_files_to_cloudinary( # Renamed function to be more descriptive
    media_files: List[UploadFile] = File(..., description="One or more files to upload to Cloudinary.")
):
    """
    Uploads one or more files directly to Cloudinary.
    Returns details of successful uploads and any failures.
    Does not interact with the local application database.
    """
    if not media_files: # Should be caught by FastAPI if `File(...)`
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No files were sent.")

    if not cloudinary.config().api_key: # Check if Cloudinary is configured
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Cloudinary service is not configured.")

    succeeded_uploads: List[CloudinaryUploadInfo] = []
    failed_uploads: Dict[str, str] = {}

    for file in media_files:
        try:
            # Determine appropriate max_bytes based on content type or filename extension
            current_max_bytes = DEFAULT_MAX_BYTES
            content_type_lower = (file.content_type or "").lower()
            filename_lower = (file.filename or "").lower()

            # Crude type detection for size limits based on common extensions/MIME types
            # This logic can be expanded or refined.
            if "image/" in content_type_lower or any(filename_lower.endswith(ext) for ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp']):
                current_max_bytes = IMAGE_MAX_BYTES
            elif "video/" in content_type_lower or any(filename_lower.endswith(ext) for ext in ['.mp4', '.mov', '.avi', '.mkv', '.webm']):
                current_max_bytes = VIDEO_MAX_BYTES
            elif "audio/" in content_type_lower or any(filename_lower.endswith(ext) for ext in ['.mp3', '.wav', '.ogg', '.m4a']):
                current_max_bytes = AUDIO_MAX_BYTES
            elif "application/pdf" in content_type_lower or \
                 any(filename_lower.endswith(ext) for ext in ['.pdf', '.doc', '.docx', '.txt', '.xls', '.xlsx', '.ppt', '.pptx']):
                current_max_bytes = DOCUMENT_MAX_BYTES

            # Consider pre-checking file size if critical, though Cloudinary will also check.
            # E.g., by reading into a temp buffer or checking file.spooled_file_size
            # For now, relying on Cloudinary's `max_bytes` in `upload_options`.

            upload_options = {
                "resource_type": "auto",
                "folder": "app_general_uploads", # Consider making this configurable or dynamic
                # More specific allowed_formats can be useful for validation
                "allowed_formats": [
                    "jpg", "jpeg", "png", "gif", "webp", # Images
                    "mp4", "mov", "avi", "mkv", "webm", # Videos
                    "mp3", "wav", "ogg", "m4a",         # Audio
                    "pdf", "doc", "docx", "txt", "xls", "xlsx", "ppt", "pptx" # Documents
                ],
                "max_bytes": current_max_bytes,
                "unique_filename": True, # Cloudinary will generate a unique part for the public_id
                "overwrite": False,
            }

            cloudinary_result = cloudinary.uploader.upload(file.file, **upload_options)

            succeeded_uploads.append(CloudinaryUploadInfo(
                original_upload_filename=file.filename,
                cloudinary_url=cloudinary_result.get("secure_url"),
                public_id=cloudinary_result.get("public_id"),
                resource_type=cloudinary_result.get("resource_type"),
                format=cloudinary_result.get("format"),
                size_bytes=cloudinary_result.get("bytes"),
                width=cloudinary_result.get("width"),
                height=cloudinary_result.get("height"),
                duration=cloudinary_result.get("duration")
            ))

        except cloudinary.exceptions.Error as e:
            failed_uploads[file.filename or f"unknown_file_{len(failed_uploads)}"] = f"Cloudinary error: {str(e)}"
        except Exception as e:
            failed_uploads[file.filename or f"unknown_file_{len(failed_uploads)}"] = f"Unexpected error: {str(e)}"
        finally:
            await file.close()

    return BatchCloudinaryUploadResponse(
        succeeded_uploads=succeeded_uploads,
        failed_uploads=failed_uploads,
        total_processed=len(media_files),
        total_succeeded=len(succeeded_uploads)
    )

@router.get("/{media_id}", response_model=MediaOut, status_code=status.HTTP_200_OK)
def get_media_by_id(media_id: int, db: Session = Depends(get_db)):
    """
    Retrieve a media item from the database by its ID.
    """
    try:
        media = media_crud.get_media_by_id(db, media_id=media_id)
        if not media:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Media with id {media_id} not found."
            )
        return media
    except SQLAlchemyError as e:
        # Log e for server-side debugging
        print(f"Database error in get_media_by_id: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error occurred while retrieving media."
        )
    except Exception as e:
        print(f"Unexpected error in get_media_by_id: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred."
        )

@router.get("/", response_model=PaginatedMediaResponse, status_code=status.HTTP_200_OK)
def get_all_media(
    skip: int = Query(0, ge=0, description="Number of records to skip for pagination."),
    limit: int = Query(10, gt=0, le=100, description="Maximum number of records to return."),
    db: Session = Depends(get_db)
):
    """
    Retrieve a paginated list of media items from the database.
    """
    try:
        media_list = media_crud.get_all_media(db, skip=skip, limit=limit)
        # Ensure your CRUD layer has a function to get the total count for proper pagination
        total_media_count = media_crud.get_total_media_count(db) # Implement this in media_crud

        return PaginatedMediaResponse(
            total=total_media_count,
            skip=skip,
            limit=limit,
            items=media_list
        )
    except SQLAlchemyError as e:
        print(f"Database error in get_all_media: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error occurred while fetching media list."
        )
    except Exception as e:
        print(f"Unexpected error in get_all_media: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred."
        )

@router.delete("/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_media(media_id: int, db: Session = Depends(get_db)):
    """
    Delete a media item from the database and its corresponding asset from Cloudinary.
    """
    if not cloudinary.config().api_key: # Check if Cloudinary is configured for deletion
        # Log this: attempting to delete without Cloudinary configured might leave orphaned files.
        print("Warning: Attempting to delete media, but Cloudinary service is not configured. Asset may not be deleted from Cloudinary.")
        # Depending on policy, you might raise an error or allow DB deletion only.
        # For now, we'll proceed with DB deletion but log the warning.

    try:
        media_to_delete = media_crud.get_media_by_id(db, media_id=media_id)
        if not media_to_delete:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Media with id {media_id} not found for deletion."
            )

        public_id_to_delete_from_cloudinary = media_to_delete.public_id_cloudinary

        # Step 1: Attempt to delete from Cloudinary if configured and public_id exists
        if cloudinary.config().api_key and public_id_to_delete_from_cloudinary:
            try:
                # Determine the Cloudinary resource_type for deletion
                # This requires your DB Media.media_type to be reliably mapped
                # Or, ideally, store Cloudinary's original resource_type in your DB model.
                cloudinary_resource_type_for_delete = get_cloudinary_delete_resource_type(media_to_delete.media_type)

                print(f"Attempting to delete from Cloudinary: public_id='{public_id_to_delete_from_cloudinary}', resource_type='{cloudinary_resource_type_for_delete}'")

                delete_result = cloudinary.uploader.destroy(
                    public_id_to_delete_from_cloudinary,
                    resource_type=cloudinary_resource_type_for_delete
                )

                if delete_result.get('result') not in ['ok', 'not found']:
                    # Log this: Cloudinary deletion failed or had an unexpected response
                    # Consider how to handle this: Is it a critical failure?
                    print(f"Warning: Cloudinary deletion for public_id {public_id_to_delete_from_cloudinary} resulted in: {delete_result.get('result')}")
                    # For now, we will proceed to delete the DB record.
                    # In a stricter system, you might raise an error here if Cloudinary deletion is mandatory.
            except cloudinary.exceptions.Error as ce:
                print(f"Cloudinary API error during deletion of public_id {public_id_to_delete_from_cloudinary}: {ce}")
                # Depending on policy, you might raise an HTTPException or just log and proceed.
                # If Cloudinary deletion fails, you might end up with an orphaned file in Cloudinary.
            except Exception as e_cld: # Other unexpected errors during Cloudinary op
                print(f"Unexpected error during Cloudinary deletion for {public_id_to_delete_from_cloudinary}: {e_cld}")


        # Step 2: Delete from database
        # media_crud.delete_media should handle the actual deletion from DB
        # and raise an error if it fails (e.g., if the record was already deleted by another request)
        deleted_in_db = media_crud.delete_media(db, media_id=media_id) # Assuming crud returns True/False or raises

        if not deleted_in_db: # If crud indicates deletion failed (and didn't raise 404 earlier)
            # This case might be redundant if get_media_by_id already confirmed existence
            # and crud.delete_media raises its own 404 if not found at delete time.
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to delete media record from database after Cloudinary operation.")

        # HTTP 204 No Content is returned automatically by FastAPI on success if no body is returned.
        return

    except HTTPException as http_exc:
        raise http_exc # Reraise HTTPExceptions (like 404 from get_media_by_id)
    except SQLAlchemyError as e:
        print(f"Database error in delete_media: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error occurred while deleting media."
        )
    except Exception as e:
        print(f"Unexpected error in delete_media: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during media deletion."
        )