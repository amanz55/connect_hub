# app/crud/post.py

import logging # Optional: if you switch print to logger
from typing import List, Optional

from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import func, or_ # For OR conditions in queries and count
from fastapi import HTTPException, status # For raising HTTPExceptions

# Import your SQLAlchemy model and Pydantic schemas
from app.models.post import Post, PostVisibility # Assuming PostVisibility is your Python Enum from models
from app.schemas.post import PostCreateInternal, PostUpdateInternal

# If you want to use proper logging instead of print:
# logger = logging.getLogger(__name__)

# --- CRUD Functions for Post ---

def create_post(db: Session, *, post_in: PostCreateInternal, user_id: int) -> Post:
    """
    Creates a new post record in the database.
    user_id is passed separately as it's derived from the authenticated user.
    """
    try:
        post_data_for_db = {
            "user_id": user_id,
            "content": post_in.content,
            "visibility": post_in.visibility, # Assumes direct compatibility or .value is handled if needed
            "is_draft": post_in.is_draft,
            # Defaults for created_at, updated_at, likes_count, etc., are in the model
        }

        db_post = Post(**post_data_for_db)

        db.add(db_post)
        db.commit()
        db.refresh(db_post)
        # logger.info(f"Post created with ID {db_post.id} by user ID {user_id}") # If using logger
        print(f"Post created with ID {db_post.id} by user ID {user_id}")
        return db_post
    except SQLAlchemyError as e:
        db.rollback()
        print(f"DB Create Post Error for user ID {user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error during post creation."
        )
    except Exception as e: # Catch other potential errors
        db.rollback()
        print(f"General Create Post Error for user ID {user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, # Or 500 if truly unexpected
            detail=f"Error preparing post data for creation: {str(e)}"
        )

def get_post_by_id(db: Session, *, post_id: int) -> Optional[Post]:
    """
    Retrieves a single post by its ID.
    """
    try:
        post = db.query(Post).filter(Post.id == post_id).first()
        # if post:
        #     logger.debug(f"Post retrieved with ID {post_id}")
        # else:
        #     logger.debug(f"No post found with ID {post_id}")
        return post
    except SQLAlchemyError as e:
        print(f"DB Get Post by ID Error for post_id {post_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error retrieving post."
        )
    except Exception as e:
        print(f"General Get Post by ID Error for post_id {post_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error retrieving post: {str(e)}"
        )

def get_posts_by_user_id(
    db: Session, *, user_id: int, skip: int = 0, limit: int = 100
) -> List[Post]:
    """
    Retrieves posts created by a specific user, with pagination, ordered by creation date (newest first).
    """
    try:
        posts = (
            db.query(Post)
            .filter(Post.user_id == user_id)
            .order_by(Post.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
        # logger.debug(f"Retrieved {len(posts)} posts for user_id {user_id}, skip {skip}, limit {limit}")
        return posts
    except SQLAlchemyError as e:
        print(f"DB Get Posts by User ID Error for user_id {user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error retrieving user's posts."
        )
    except Exception as e:
        print(f"General Get Posts by User ID Error for user_id {user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error retrieving user's posts: {str(e)}"
        )

def count_posts_by_user_id(db: Session, *, user_id: int) -> int:
    """
    Counts the total number of posts for a specific user.
    """
    try:
        count = db.query(func.count(Post.id)).filter(Post.user_id == user_id).scalar()
        return count if count is not None else 0
    except SQLAlchemyError as e:
        print(f"DB Count Posts by User ID Error for user_id {user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error counting user's posts."
        )
    except Exception as e:
        print(f"General Count Posts by User ID Error for user_id {user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error counting user's posts: {str(e)}"
        )

def update_post(db: Session, *, post_to_update: Post, post_in: PostUpdateInternal) -> Post:
    """
    Updates an existing post using data from PostUpdateInternal.
    Only fields present in post_in are updated.
    """
    try:
        update_data = post_in.model_dump(exclude_unset=True) # Pydantic V2
        # For Pydantic V1: update_data = post_in.dict(exclude_unset=True)

        if not update_data: # No actual data sent for update
            # logger.info(f"No fields to update provided for Post ID {post_to_update.id}")
            print(f"No fields to update provided for Post ID {post_to_update.id}")
            return post_to_update # Return the unchanged post

        for field, value in update_data.items():
            if hasattr(post_to_update, field):
                setattr(post_to_update, field, value)
            # else: # Optional: log if a field in update_data doesn't exist on the model
                # logger.warning(f"Field '{field}' in update data does not exist on Post model.")

        # updated_at is handled by onupdate in the model if defined correctly.
        # If not, you would set it manually here:
        # from datetime import datetime, timezone
        # post_to_update.updated_at = datetime.now(timezone.utc)

        db.add(post_to_update) # Add to session to mark as dirty
        db.commit()
        db.refresh(post_to_update)
        # logger.info(f"Post ID {post_to_update.id} updated.")
        print(f"Post ID {post_to_update.id} updated.")
        return post_to_update
    except SQLAlchemyError as e:
        db.rollback()
        print(f"DB Update Post Error for post_id {post_to_update.id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error during post update."
        )
    except Exception as e:
        db.rollback()
        print(f"General Update Post Error for post_id {post_to_update.id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error preparing post data for update: {str(e)}"
        )

def delete_post(db: Session, *, post_to_delete: Post) -> Post: # Or -> None, or -> bool
    """
    Deletes a post from the database.
    """
    try:
        post_id_before_delete = post_to_delete.id
        db.delete(post_to_delete)
        db.commit()
        # logger.info(f"Post ID {post_id_before_delete} deleted successfully.")
        print(f"Post ID {post_id_before_delete} deleted successfully.")
        return post_to_delete # The object is now in a 'deleted' state in the session
    except SQLAlchemyError as e:
        db.rollback()
        print(f"DB Delete Post Error for post_id {getattr(post_to_delete, 'id', 'UNKNOWN')}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error during post deletion."
        )
    except Exception as e:
        db.rollback()
        print(f"General Delete Post Error for post_id {getattr(post_to_delete, 'id', 'UNKNOWN')}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error during post deletion: {str(e)}"
        )

def get_all_published_public_posts(
    db: Session, *, skip: int = 0, limit: int = 100
) -> List[Post]:
    """
    Retrieves all posts that are not drafts and are public, with pagination.
    Orders by creation date (newest first).
    """
    try:
        posts = (
            db.query(Post)
            .filter(Post.is_draft == False)
            .filter(Post.visibility == PostVisibility.PUBLIC) # Use the Enum member from models
            .order_by(Post.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
        # logger.debug(f"Retrieved {len(posts)} published public posts, skip {skip}, limit {limit}")
        return posts
    except SQLAlchemyError as e:
        print(f"DB Get All Published Public Posts Error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error retrieving published public posts."
        )
    except Exception as e:
        print(f"General Get All Published Public Posts Error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error retrieving published public posts: {str(e)}"
        )

def count_all_published_public_posts(db: Session) -> int:
    """
    Counts the total number of posts that are not drafts and are public.
    """
    try:
        count = (
            db.query(func.count(Post.id))
            .filter(Post.is_draft == False)
            .filter(Post.visibility == PostVisibility.PUBLIC) # Use the Enum member from models
            .scalar()
        )
        return count if count is not None else 0
    except SQLAlchemyError as e:
        print(f"DB Count All Published Public Posts Error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error counting published public posts."
        )
    except Exception as e:
        print(f"General Count All Published Public Posts Error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error counting published public posts: {str(e)}"
        )

def get_public_non_draft_posts_by_user_id(
    db: Session, *, user_id: int, skip: int = 0, limit: int = 100
) -> List[Post]:
    """
    Retrieves public, non-draft posts by a specific user, with pagination.
    Orders by creation date (newest first).
    """
    try:
        posts = (
            db.query(Post)
            .filter(Post.user_id == user_id)
            .filter(Post.is_draft == False)
            .filter(Post.visibility == PostVisibility.PUBLIC)
            .order_by(Post.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
        return posts
    except SQLAlchemyError as e: # Keep your existing error handling style
        # logger.error(f"DB Error getting public non-draft posts for user {user_id}: {e}", exc_info=True)
        print(f"DB Error getting public non-draft posts for user {user_id}: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Database error.")
    # Add general except Exception if that's your pattern

def count_public_non_draft_posts_by_user_id(db: Session, *, user_id: int) -> int:
    """
    Counts the total number of public, non-draft posts for a specific user.
    """
    try:
        count = (
            db.query(func.count(Post.id))
            .filter(Post.user_id == user_id)
            .filter(Post.is_draft == False)
            .filter(Post.visibility == PostVisibility.PUBLIC)
            .scalar()
        )
        return count if count is not None else 0
    except SQLAlchemyError as e:
        # logger.error(f"DB Error counting public non-draft posts for user {user_id}: {e}", exc_info=True)
        print(f"DB Error counting public non-draft posts for user {user_id}: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Database error.")