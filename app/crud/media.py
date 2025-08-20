from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import func # For count
from fastapi import HTTPException, status
from typing import Optional, List

from app.models.media import Media
from app.schemas.media import MediaCreateInternal

# --- Internal Pydantic Schema for Creating Media Records ---
# This schema defines the data required by the create_media CRUD function.
# It will be populated by other services (e.g., post creation service)
# after they've processed CloudinaryUploadInfo and determined owner details.



    # If your Pydantic version supports it and it's helpful for your ORM:
    # model_config = {"from_attributes": True}


def create_media(db: Session, media_data: MediaCreateInternal) -> Media:
    """
    Creates a new media record in the database.
    This function is intended to be called by other services/endpoints
    after media has been uploaded to Cloudinary and owner information is known.
    """
    try:
        # Ensure enums are passed correctly if needed (Pydantic should handle if types match)
        # The Pydantic model MediaCreateInternal should use the same enum types as the DB model.
        db_model_kwargs = {
            "owner_id": media_data.owner_id,
            "owner_type": media_data.owner_type,
            "media_type": media_data.media_type,
            "url": str(media_data.url),  # Convert HttpUrl to string HERE
            "public_id_cloudinary": media_data.public_id_cloudinary,
            "original_filename_db": media_data.original_filename_db,
            "file_format_db": media_data.file_format_db,
            "size_bytes_db": media_data.size_bytes_db,
            "width_px_db": media_data.width_px_db,
            "height_px_db": media_data.height_px_db,
            "duration_sec_db": media_data.duration_sec_db
        }
        db_media = Media(**db_model_kwargs) # Pydantic V2
        # For Pydantic V1: db_media = Media(**media_data.dict())

        db.add(db_media)
        db.commit()
        db.refresh(db_media)
        return db_media
    except SQLAlchemyError as e:
        db.rollback()
        # Log the detailed error e for debugging
        print(f"DB Create Media Error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error during media creation."
        )
    except Exception as e: # Catch other potential errors like Pydantic validation if types mismatch badly
        db.rollback()
        print(f"General Create Media Error: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, # Or 500 if it's an unexpected internal error
            detail=f"Error preparing media data for creation: {str(e)}"
        )


def get_media_by_id(db: Session, media_id: int) -> Optional[Media]:
    """
    Retrieves a single media item by its primary key ID.
    """
    try:
        return db.query(Media).filter(Media.id == media_id).first()
    except SQLAlchemyError as e:
        print(f"DB Get Media By ID Error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error retrieving media by ID."
        )


def get_all_media(db: Session, skip: int = 0, limit: int = 100) -> List[Media]:
    """
    Retrieves a list of media items with pagination.
    """
    try:
        return db.query(Media).order_by(Media.created_at.desc()).offset(skip).limit(limit).all()
    except SQLAlchemyError as e:
        print(f"DB Get All Media Error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error retrieving media list."
        )


def get_total_media_count(db: Session) -> int:
    """
    Retrieves the total number of media items in the database.
    """
    try:
        return db.query(func.count(Media.id)).scalar() or 0
    except SQLAlchemyError as e:
        print(f"DB Get Total Media Count Error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error retrieving total media count."
        )

def delete_media(db: Session, media_id: int) -> bool: # Changed return to bool for clearer status
    """
    Deletes a media item from the database by its ID.
    Returns True if deletion was successful, False otherwise (e.g., if not found).
    The calling endpoint should handle Cloudinary deletion.
    """
    try:
        media_to_delete = db.query(Media).filter(Media.id == media_id).first()
        if not media_to_delete:
            # Let the endpoint raise the 404, or raise it here.
            # For consistency with how the endpoint was trying to use get_media_by_id first,
            # it's probably better if this CRUD just indicates not found.
            return False # Not found

        db.delete(media_to_delete)
        db.commit()
        return True # Successfully deleted
    except SQLAlchemyError as e:
        db.rollback()
        print(f"DB Delete Media Error: {e}")
        # It's generally better to let the endpoint handle HTTP exceptions based on service layer outcome
        # rather than raising HTTPExceptions directly from deep CRUD layer for non-DB errors.
        # However, for DB errors, raising a generic 500 is common.
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error occurred while deleting media."
        )