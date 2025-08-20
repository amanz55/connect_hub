# app/crud/like.py

import logging # Optional: if you switch print to logger
from typing import List, Optional

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError # IntegrityError for unique constraint violations
from sqlalchemy import func # For count queries
from fastapi import HTTPException, status

# Import your SQLAlchemy model and Pydantic schemas
from app.models.like import Like # Your SQLAlchemy Like model
from app.schemas.like import LikeCreateInternal # Your Pydantic schema for creation

# If using proper logging:
# logger = logging.getLogger(__name__)

# --- CRUD Functions for Like ---

def create_like(db: Session, *, like_in: LikeCreateInternal) -> Like:
    """
    Creates a new like record in the database.
    The like_in schema should have user_id and EITHER post_id OR comment_id populated.
    """
    try:
        db_like_item_data = like_in.model_dump()
        db_like = Like(**db_like_item_data)
        db.add(db_like)
        db.commit()
        db.refresh(db_like)
        print(f"Like record created with ID {db_like.id} by user ID {like_in.user_id}")
        return db_like
    except IntegrityError as e:
        db.rollback()
        print(f"DB Create Like IntegrityError (likely already liked): {e}")
        # This specific error should ideally be caught by the endpoint to return a 409 or 400
        raise # Re-raise for the endpoint to handle specifically
    except SQLAlchemyError as e:
        db.rollback()
        print(f"DB Create Like SQLAlchemyError: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error during like creation."
        )
    except Exception as e:
        db.rollback()
        print(f"General Create Like Error: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error preparing like data for creation: {str(e)}"
        )

def get_like(
    db: Session, *, user_id: int, post_id: Optional[int] = None, comment_id: Optional[int] = None
) -> Optional[Like]:
    """
    Retrieves a specific like based on user_id and either post_id or comment_id.
    """
    try:
        query = db.query(Like).filter(Like.user_id == user_id)
        if post_id is not None:
            query = query.filter(Like.post_id == post_id)
        elif comment_id is not None:
            query = query.filter(Like.comment_id == comment_id)
        else:
            # This indicates a programming error if called without a target
            print("Programming error in get_like: Neither post_id nor comment_id provided.")
            # Consider raising ValueError or similar if this path is critical
            return None

        like = query.first()
        return like
    except SQLAlchemyError as e:
        print(f"DB Get Like Error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error retrieving like."
        )
    except Exception as e:
        print(f"General Get Like Error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error retrieving like: {str(e)}"
        )

def delete_like(db: Session, *, like_to_delete: Like) -> Like:
    """
    Deletes a like record from the database.
    The like_to_delete ORM object should be fetched by the service/endpoint layer first.
    """
    try:
        like_id_before_delete = like_to_delete.id
        user_id_of_like = like_to_delete.user_id
        db.delete(like_to_delete)
        db.commit()
        print(f"Like ID {like_id_before_delete} from user ID {user_id_of_like} deleted successfully.")
        return like_to_delete
    except SQLAlchemyError as e:
        db.rollback()
        print(f"DB Delete Like Error for like_id {getattr(like_to_delete, 'id', 'UNKNOWN')}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error during like deletion."
        )
    except Exception as e:
        db.rollback()
        print(f"General Delete Like Error for like_id {getattr(like_to_delete, 'id', 'UNKNOWN')}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error during like deletion: {str(e)}"
        )

def get_likes_for_post(
    db: Session, *, post_id: int, skip: int = 0, limit: int = 100
) -> List[Like]:
    """
    Retrieves a paginated list of likes for a specific post.
    """
    try:
        likes = (
            db.query(Like)
            .filter(Like.post_id == post_id)
            .order_by(Like.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
        print(f"Retrieved {len(likes)} likes for post_id {post_id}, skip {skip}, limit {limit}")
        return likes
    except SQLAlchemyError as e:
        print(f"DB Get Likes for Post Error for post_id {post_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error retrieving likes for post."
        )
    except Exception as e:
        print(f"General Get Likes for Post Error for post_id {post_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error retrieving likes for post: {str(e)}"
        )

def count_likes_for_post(db: Session, *, post_id: int) -> int:
    """
    Counts the total number of likes for a specific post.
    """
    try:
        count = db.query(func.count(Like.id)).filter(Like.post_id == post_id).scalar()
        return count if count is not None else 0
    except SQLAlchemyError as e:
        print(f"DB Count Likes for Post Error for post_id {post_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error counting likes for post."
        )
    except Exception as e:
        print(f"General Count Likes for Post Error for post_id {post_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error counting likes for post: {str(e)}"
        )

# --- Similar functions for Comment Likes ---

def get_likes_for_comment(
    db: Session, *, comment_id: int, skip: int = 0, limit: int = 100
) -> List[Like]:
    """
    Retrieves a paginated list of likes for a specific comment.
    """
    try:
        likes = (
            db.query(Like)
            .filter(Like.comment_id == comment_id)
            .order_by(Like.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
        print(f"Retrieved {len(likes)} likes for comment_id {comment_id}, skip {skip}, limit {limit}")
        return likes
    except SQLAlchemyError as e:
        print(f"DB Get Likes for Comment Error for comment_id {comment_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error retrieving likes for comment."
        )
    except Exception as e:
        print(f"General Get Likes for Comment Error for comment_id {comment_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error retrieving likes for comment: {str(e)}"
        )

def count_likes_for_comment(db: Session, *, comment_id: int) -> int:
    """
    Counts the total number of likes for a specific comment.
    """
    try:
        count = db.query(func.count(Like.id)).filter(Like.comment_id == comment_id).scalar()
        return count if count is not None else 0
    except SQLAlchemyError as e:
        print(f"DB Count Likes for Comment Error for comment_id {comment_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error counting likes for comment."
        )
    except Exception as e:
        print(f"General Count Likes for Comment Error for comment_id {comment_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error counting likes for comment: {str(e)}"
        )