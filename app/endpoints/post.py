# app/endpoints/post.py

import logging
from typing import List, Optional # Ensure List and Optional are imported

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError # To catch unique constraint violations (double like)

# Dependencies
from app.dependencies import get_db, get_current_active_user

# Schemas
from app.schemas import post as post_schemas, like as like_schemas
from app.schemas.media import CloudinaryUploadInfo, MediaCreateInternal # For creating post with media

# Models (for enums and type hints)
from app.models import user as user_models # For current_user type hint
from app.models.media import MediaType as DBMediaTypeEnum, MediaOwnerType as DBMediaOwnerTypeEnum

# Optional dependencies and visibility enum
from app.dependencies import get_db, get_current_active_user_optional # Use the optional one here
from app.models.post import PostVisibility, Post # Import your PostVisibility Enum from models

# CRUD modules
from app.crud import post as post_crud, media as media_crud, user as user_crud, like as like_crud
from app.schemas.like import LikeCreateInternal as LikeCreateInternalSchema # Explicit schema for like creation

logger = logging.getLogger(__name__)
router = APIRouter() # Prefix and tags will be set in main.py when including this router

# --- Endpoint to Create a New Post ---
@router.post("/", response_model=post_schemas.PostRead, status_code=status.HTTP_201_CREATED)
def create_new_post(
    *, # Enforce keyword-only arguments for clarity
    db: Session = Depends(get_db),
    post_in: post_schemas.PostCreateRequest, # Data from client (content, visibility, is_draft, media_items_info)
    current_user: user_models.User = Depends(get_current_active_user) # Authenticated and active user
):
    """
    Create a new post for the authenticated user.
    - Allows associating pre-uploaded media items (client sends CloudinaryUploadInfo).
    """
    logger.info(f"User '{current_user.email}' (ID: {current_user.id}) attempting to create a new post.")
    logger.debug(f"Incoming post creation data: {post_in.model_dump_json(indent=2, exclude_none=True)}")

    try:
        # 1. Prepare core post data for the PostCreateInternal schema
        #    PostCreateInternal is what post_crud.create_post expects.
        core_post_data = post_schemas.PostCreateInternal(
            user_id=current_user.id,
            content=post_in.content,
            visibility=post_in.visibility, # Assumes PostVisibility enum from request is compatible
            is_draft=post_in.is_draft if post_in.is_draft is not None else True # Default to draft if not specified
        )

        # 2. Create the main Post database record
        created_post_orm = post_crud.create_post(db=db, post_in=core_post_data, user_id=current_user.id)
        logger.info(f"Post record created with ID {created_post_orm.id} for user {current_user.email}.")

        # 3. Handle associated media items, if any were provided
        media_associated_count = 0
        if post_in.media_items_info:
            logger.info(f"Processing {len(post_in.media_items_info)} media items for post ID {created_post_orm.id}.")
            for media_upload_info in post_in.media_items_info:
                # Ensure client sent valid CloudinaryUploadInfo objects
                if not isinstance(media_upload_info, CloudinaryUploadInfo):
                    logger.warning("Received a non-CloudinaryUploadInfo object in media_items_info list. Skipping.")
                    continue # Skip this malformed item

                # Determine the DBMediaTypeEnum based on Cloudinary's resource_type
                db_media_type: Optional[DBMediaTypeEnum] = None
                if media_upload_info.resource_type == "image":
                    db_media_type = DBMediaTypeEnum.IMAGE
                elif media_upload_info.resource_type == "video":
                    db_media_type = DBMediaTypeEnum.VIDEO
                elif media_upload_info.resource_type == "audio":
                    db_media_type = DBMediaTypeEnum.AUDIO
                # Add other mappings (e.g., "raw" for documents) if your app supports them for posts

                if db_media_type is None:
                    logger.warning(
                        f"Unsupported resource_type '{media_upload_info.resource_type}' "
                        f"for media item '{media_upload_info.original_upload_filename}' on post {created_post_orm.id}. Skipping."
                    )
                    continue # Skip unsupported media types

                # Prepare data for creating the Media DB record
                media_to_create_internal = MediaCreateInternal(
                    owner_id=created_post_orm.id,       # Link to the newly created post
                    owner_type=DBMediaOwnerTypeEnum.POST, # Mark as owned by a POST
                    media_type=db_media_type,
                    url=media_upload_info.cloudinary_url, # This is HttpUrl; crud.media.create_media must convert to str()
                    public_id_cloudinary=media_upload_info.public_id,
                    original_filename_db=media_upload_info.original_upload_filename,
                    file_format_db=media_upload_info.format,
                    size_bytes_db=media_upload_info.size_bytes,
                    width_px_db=media_upload_info.width,
                    height_px_db=media_upload_info.height,
                    duration_sec_db=media_upload_info.duration
                )

                try:
                    media_record = media_crud.create_media(db=db, media_data=media_to_create_internal)
                    media_associated_count += 1
                    logger.info(f"Media record ID {media_record.id} (type: {media_record.media_type.value}) created and associated with post {created_post_orm.id}.")
                except HTTPException as http_media_exc: # Catch HTTPExceptions explicitly from media_crud
                    logger.error(
                        f"HTTP error during media record creation for post {created_post_orm.id} "
                        f"(media: {media_upload_info.original_upload_filename}): {http_media_exc.detail}", exc_info=True
                    )
                    # For now, we log and continue. The post is created; this specific media item failed.
                    # In a production system, you might collect these errors or implement transactional rollback.
                except Exception as e_media_create: # Catch other unexpected errors from media_crud
                    logger.error(
                        f"Unexpected error creating media record for post {created_post_orm.id} "
                        f"(media: {media_upload_info.original_upload_filename}): {e_media_create}", exc_info=True
                    )
                    # Same handling consideration as above.

        # 4. Refresh the created_post_orm object if media was associated.
        # This helps ensure that the Post.media relationship (if eager/joined loaded, or if PostRead accesses it)
        # is populated with the newly created media items for the response.
        if media_associated_count > 0:
             db.refresh(created_post_orm)
             logger.debug(f"Refreshed post object ID {created_post_orm.id} after associating {media_associated_count} media item(s).")

        logger.info(f"Post with ID {created_post_orm.id} successfully created by user '{current_user.email}'.")
        return created_post_orm # FastAPI will serialize this using PostRead

    except HTTPException as http_exc:
        # Re-raise HTTPExceptions that were intentionally raised (e.g., 4xx from CRUD or this endpoint)
        logger.info(f"HTTPException caught during post creation by '{current_user.email}': {http_exc.status_code} - {http_exc.detail}")
        raise http_exc
    except Exception as e:
        # Catch any other unexpected errors during the overall post creation process
        logger.error(f"Unexpected error during post creation by user '{current_user.email}': {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while creating the post. Please try again."
        )


# --- Endpoint to Get a Specific Post by ID ---
@router.get("/{post_id}", response_model=post_schemas.PostRead)
def get_specific_post_by_id(
    *,
    post_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[user_models.User] = Depends(get_current_active_user_optional) # Use OPTIONAL auth
):
    """
    Retrieve a specific post by its ID.
    - Rule 1: Public posts are visible to anyone (anonymous or authenticated).
    - Rule 2: Followers-only posts are visible to the author, superusers, 
              (and eventually followers - logic simplified for now). Requires auth.
    - Rule 3: Draft posts are only visible to their author or superusers. Requires auth.
    """
    requester_info = f"User '{(current_user.email if current_user else 'Anonymous')}'"
    logger.info(f"{requester_info} attempting to retrieve post with ID {post_id}.")

    post_orm = post_crud.get_post_by_id(db, post_id=post_id)

    if not post_orm:
        logger.warning(f"Post with ID {post_id} not found (requested by {requester_info}).")
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    # --- Authorization Logic ---
    is_author = current_user and (post_orm.user_id == current_user.id)
    is_superuser = current_user and current_user.is_superuser

    # Rule 3: Check for DRAFTS first (most restrictive for non-owners/superusers)
    if post_orm.is_draft:
        if is_author or is_superuser: # Only author or superuser can see drafts
            logger.info(f"{requester_info} authorized to view DRAFT post ID {post_id} (owner or superuser).")
            return post_orm
        else:
            # For drafts not owned/managed by superuser, treat as not found to avoid leaking info
            logger.warning(
                f"{requester_info} (not author/superuser) attempted to access DRAFT post ID {post_id}. Denying."
            )
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    # If not a draft, proceed to visibility checks:
    # Rule 1: PUBLIC posts are visible to anyone.
    if post_orm.visibility == PostVisibility.PUBLIC:
        logger.info(f"Post ID {post_id} is PUBLIC and retrieved successfully by {requester_info}.")
        return post_orm

    # Rule 2: FOLLOWERS-only posts.
    # At this point, the post is NOT a draft and NOT PUBLIC.
    # Access to FOLLOWERS posts requires authentication.
    if post_orm.visibility == PostVisibility.FOLLOWERS:
        if not current_user: # Anonymous user trying to access a non-public, non-draft post
            logger.warning(f"Anonymous user attempted to access FOLLOWERS-only post ID {post_id}. Authentication required.")
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required to view this post")

        # Authenticated user: check if author, superuser, or (eventually) a follower
        # SIMPLIFIED FOR NOW: only author or superuser can see FOLLOWERS posts they don't own.
        # TODO: Add 'or crud.follow.is_user_following(db, current_user.id, post_orm.user_id)'
        if is_author or is_superuser:
            logger.info(f"{requester_info} authorized to view FOLLOWERS post ID {post_id} (owner or superuser).")
            return post_orm
        else:
            # Authenticated user, but not author, not superuser, (and not a follower yet)
            logger.warning(
                f"{requester_info} attempted to access FOLLOWERS post ID {post_id} without follow/owner/superuser permission."
            )
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to view this post")

    # Fallback: If post visibility is neither PUBLIC, nor FOLLOWERS (with auth),
    # and it's not a draft viewable by the user, then it's not accessible.
    # This case should ideally not be hit if all visibility enums are handled.
    logger.error(
        f"Post ID {post_id} reached an unexpected authorization state for {requester_info}. "
        f"Visibility: {post_orm.visibility.value}, Draft: {post_orm.is_draft}"
    )
    # Default to 404 to not leak information about the post's existence if not public/accessible
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found or not accessible")


@router.get("/", response_model=post_schemas.PaginatedPostResponse) # Use your PaginatedPostResponse schema
def get_all_public_posts(
    *,
    db: Session = Depends(get_db),
    skip: int = Query(0, ge=0, description="Number of records to skip for pagination."),
    limit: int = Query(10, gt=0, le=100, description="Maximum number of records to return (max 100).")
    # No authentication needed for this public feed
):
    """
    Retrieve a paginated list of all posts that are public and not drafts.
    This endpoint is publicly accessible.
    """
    logger.info(f"Request to retrieve all published public posts: skip={skip}, limit={limit}")

    try:
        # Fetch the list of posts
        posts_orm_list = post_crud.get_all_published_public_posts(db, skip=skip, limit=limit)

        # Fetch the total count of such posts for pagination metadata
        total_posts_count = post_crud.count_all_published_public_posts(db)

        logger.debug(f"Retrieved {len(posts_orm_list)} posts for public feed. Total available: {total_posts_count}.")

        return post_schemas.PaginatedPostResponse(
            total=total_posts_count,
            skip=skip,
            limit=limit,
            items=posts_orm_list # Pydantic will convert Post ORM objects to PostRead
        )
    except HTTPException as http_exc:
        # This might happen if CRUD functions raise HTTPExceptions directly (though less common for GETs)
        logger.error(f"HTTPException during public posts retrieval: {http_exc.detail}", exc_info=True)
        raise http_exc
    except Exception as e:
        logger.error(f"Unexpected error retrieving all published public posts: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while fetching posts."
        )

@router.get("/user/{target_user_id}", response_model=post_schemas.PaginatedPostResponse)
def get_posts_by_target_user(
    *,
    target_user_id: int, # The ID of the user whose posts we want to fetch
    db: Session = Depends(get_db),
    current_user: user_models.User = Depends(get_current_active_user), # Requester must be authenticated
    skip: int = Query(0, ge=0, description="Number of records to skip for pagination."),
    limit: int = Query(10, gt=0, le=100, description="Maximum number of records to return (max 100).")
):
    """
    Retrieve a paginated list of posts by a specific target user.
    - Requires authentication for the requester.
    - Visibility rules are applied based on the requester's relationship to the target user:
        - If requester is the target user or a superuser, all posts (including drafts) are visible.
        - Otherwise, only public, non-draft posts of the target user are visible.
          (Follower-specific visibility for other users is a future enhancement).
    """
    logger.info(
        f"User '{current_user.email}' attempting to retrieve posts for target_user_id {target_user_id} "
        f"with skip={skip}, limit={limit}."
    )

    # Optional: Check if the target_user_id actually exists
    target_user = user_crud.get_user_by_id(db, user_id=target_user_id)
    if not target_user:
        logger.warning(f"Target user with ID {target_user_id} not found.")
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target user not found.")

    is_owner = (current_user.id == target_user_id)
    # current_user.is_superuser is available

    posts_orm_list: List[Post] # Explicitly type hint for clarity
    total_posts_count: int

    try:
        if is_owner or current_user.is_superuser:
            # Owner or superuser can see all posts of the target user (including drafts and all visibilities)
            logger.debug(f"Requester is owner or superuser. Fetching all posts for target_user_id {target_user_id}.")
            posts_orm_list = post_crud.get_posts_by_user_id(
                db, user_id=target_user_id, skip=skip, limit=limit
            )
            total_posts_count = post_crud.count_posts_by_user_id(db, user_id=target_user_id)
        else:
            # Other authenticated users can only see PUBLIC, non-draft posts of the target user
            # TODO: When follow logic is implemented, this will also include FOLLOWERS posts if current_user follows target_user_id
            logger.debug(f"Requester is not owner/superuser. Fetching public, non-draft posts for target_user_id {target_user_id}.")
            # We need new CRUD functions for this specific filtered view, or add filters to existing ones.
            # Let's assume/create new CRUD functions for this specific public view of another user's posts.

            posts_orm_list = post_crud.get_public_non_draft_posts_by_user_id( # NEW CRUD function needed
                db, user_id=target_user_id, skip=skip, limit=limit
            )
            total_posts_count = post_crud.count_public_non_draft_posts_by_user_id(db, user_id=target_user_id) # NEW CRUD function needed

        logger.debug(f"Retrieved {len(posts_orm_list)} posts for target_user_id {target_user_id}. Total available (based on permissions): {total_posts_count}.")

        return post_schemas.PaginatedPostResponse(
            total=total_posts_count,
            skip=skip,
            limit=limit,
            items=posts_orm_list
        )
    except HTTPException as http_exc:
        logger.error(f"HTTPException retrieving posts for target_user_id {target_user_id}: {http_exc.detail}", exc_info=True)
        raise http_exc
    except Exception as e:
        logger.error(f"Unexpected error retrieving posts for target_user_id {target_user_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while fetching user's posts."
        )


# --- Endpoint to Update a Post ---
@router.put("/{post_id}", response_model=post_schemas.PostRead)
def update_existing_post(
    *,
    post_id: int,
    post_update_payload: post_schemas.PostUpdateRequest, # Data from client with fields to update
    db: Session = Depends(get_db),
    current_user: user_models.User = Depends(get_current_active_user) # Requester must be authenticated
):
    """
    Update an existing post.
    - A user can only update their own posts.
    - Superusers can update any post.
    - Fields not provided in the request body will not be changed.
    """
    logger.info(f"User '{current_user.email}' (ID: {current_user.id}) attempting to update post ID {post_id}.")
    logger.debug(f"Update payload for post ID {post_id}: {post_update_payload.model_dump_json(exclude_none=True, indent=2)}") # exclude_none to see what's actually sent

    # 1. Fetch the existing post from the database
    post_to_update_orm = post_crud.get_post_by_id(db, post_id=post_id)
    if not post_to_update_orm:
        logger.warning(f"Post ID {post_id} not found for update attempt by user '{current_user.email}'.")
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    # 2. Authorization Check:
    #    User must be the author of the post OR a superuser.
    is_author = (post_to_update_orm.user_id == current_user.id)

    if not (is_author or current_user.is_superuser):
        logger.warning(
            f"User '{current_user.email}' (ID: {current_user.id}) "
            f"attempted to update post ID {post_id} owned by user ID {post_to_update_orm.user_id}. "
            f"Authorization denied (is_author: {is_author}, is_superuser: {current_user.is_superuser})."
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this post"
        )

    logger.info(
        f"User '{current_user.email}' authorized to update post ID {post_id} "
        f"(is_author: {is_author}, is_superuser: {current_user.is_superuser})."
    )

    # 3. Prepare the internal update schema
    # PostUpdateInternal only contains fields directly updatable on the Post model
    # (content, visibility, is_draft)
    update_data_internal = post_schemas.PostUpdateInternal(
        content=post_update_payload.content,
        visibility=post_update_payload.visibility,
        is_draft=post_update_payload.is_draft
    )
    # Note: model_dump(exclude_unset=True) will be used in the CRUD to only apply provided fields.

    # 4. Perform the update using the CRUD function
    try:
        updated_post_orm = post_crud.update_post(
            db=db,
            post_to_update=post_to_update_orm, # Pass the ORM object fetched earlier
            post_in=update_data_internal      # Pass the Pydantic update data
        )
        logger.info(f"Post ID {post_id} successfully updated by user '{current_user.email}'.")

        # The updated_post_orm returned by crud.update_post should have updated 'updated_at'
        # and any changed fields. It's also been refreshed.
        return updated_post_orm

    except HTTPException as http_exc: # If CRUD raises specific HTTPExceptions
        logger.error(f"HTTPException during post update for ID {post_id} by '{current_user.email}': {http_exc.detail}", exc_info=True)
        raise http_exc
    except Exception as e: # Catch other unexpected errors from CRUD or here
        logger.error(f"Unexpected error during post update for ID {post_id} by '{current_user.email}': {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while updating the post."
        )

# --- Endpoint to Delete a Post ---
@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_existing_post( # Renamed function for clarity
    *,
    post_id: int,
    db: Session = Depends(get_db),
    current_user: user_models.User = Depends(get_current_active_user) # Requester must be authenticated
):
    """
    Delete an existing post.
    - A user can only delete their own posts.
    - Superusers can delete any post.
    - Returns HTTP 204 No Content on successful deletion.
    """
    logger.info(f"User '{current_user.email}' (ID: {current_user.id}) attempting to delete post ID {post_id}.")

    # 1. Fetch the existing post from the database
    post_to_delete_orm = post_crud.get_post_by_id(db, post_id=post_id)
    if not post_to_delete_orm:
        logger.warning(f"Post ID {post_id} not found for deletion attempt by user '{current_user.email}'.")
        # Return 404 even if it's an auth issue for non-existent resource to avoid leaking info
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    # 2. Authorization Check:
    #    User must be the author of the post OR a superuser.
    is_author = (post_to_delete_orm.user_id == current_user.id)

    if not (is_author or current_user.is_superuser):
        logger.warning(
            f"User '{current_user.email}' (ID: {current_user.id}) "
            f"attempted to delete post ID {post_id} owned by user ID {post_to_delete_orm.user_id}. "
            f"Authorization denied (is_author: {is_author}, is_superuser: {current_user.is_superuser})."
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, # 403 Forbidden for authorization failure
            detail="Not authorized to delete this post"
        )

    logger.info(
        f"User '{current_user.email}' authorized to delete post ID {post_id} "
        f"(is_author: {is_author}, is_superuser: {current_user.is_superuser})."
    )

    # 3. Perform the deletion using the CRUD function
    try:
        # post_crud.delete_post expects the ORM object
        deleted_post_orm = post_crud.delete_post(db=db, post_to_delete=post_to_delete_orm)

        # The CRUD function might return the deleted object (now in a 'deleted' state) or None/True.
        # For a 204 response, we don't return a body.
        logger.info(f"Post ID {post_id} (formerly owned by user ID {deleted_post_orm.user_id}) successfully deleted by user '{current_user.email}'.")

        # No explicit return value needed for 204 No Content.
        # FastAPI handles this if the function completes without returning a body.
        return # Or return Response(status_code=status.HTTP_204_NO_CONTENT)

    except HTTPException as http_exc: # If CRUD raises specific HTTPExceptions
        logger.error(f"HTTPException during post deletion for ID {post_id} by '{current_user.email}': {http_exc.detail}", exc_info=True)
        raise http_exc
    except Exception as e: # Catch other unexpected errors from CRUD or here
        logger.error(f"Unexpected error during post deletion for ID {post_id} by '{current_user.email}': {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while deleting the post."
        )


# --- Endpoint to LIKE a Post ---
@router.post("/{post_id}/like", response_model=like_schemas.LikeActionResponse, status_code=status.HTTP_201_CREATED)
def like_a_post(
    *,
    post_id: int,
    db: Session = Depends(get_db),
    current_user: user_models.User = Depends(get_current_active_user) # Liking requires auth
):
    """
    Allows an authenticated user to like a specific post.
    Idempotent: If already liked, returns current state (or could be a 200 OK).
    """
    logger.info(f"User '{current_user.email}' (ID: {current_user.id}) attempting to like post ID {post_id}.")

    # 1. Check if the post exists and is "likeable"
    #    (e.g., not a draft by someone else, or if specific visibility rules apply for liking)
    post_to_like = post_crud.get_post_by_id(db, post_id=post_id)
    if not post_to_like:
        logger.warning(f"Post ID {post_id} not found for like attempt by user '{current_user.email}'.")
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    # Basic likeability check: (Expand this as needed based on your app's rules)
    # For now, let's assume a user can like any non-draft post they can see, or any draft they own.
    is_author = current_user.id == post_to_like.user_id
    if post_to_like.is_draft and not (is_author or current_user.is_superuser):
        logger.warning(f"User '{current_user.email}' attempted to like a draft (ID: {post_id}) they do not own.")
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot like this post.")
    # Add more checks here if needed (e.g., can't like a FOLLOWERS post if not following - though liking is often more permissive)

    # 2. Prepare data for creating the Like record
    like_data_internal = LikeCreateInternalSchema(
        user_id=current_user.id,
        post_id=post_id,
        comment_id=None # This like is for a post
    )

    # 3. Attempt to create the Like record
    try:
        like_crud.create_like(db=db, like_in=like_data_internal)
        # The 'after_insert' event on Like model will handle incrementing Post.likes_count

        # For the response, fetch the updated post to get the new likes_count
        # This relies on the event listener having updated the count and the session being up-to-date.
        # A db.refresh(post_to_like) might be needed if the event listener modified it in a way
        # that isn't immediately reflected in the post_to_like object here without a refresh.
        # Given the listener updates post_to_like.likes_count and adds it to session,
        # it should be okay after the commit within create_like.
        db.refresh(post_to_like) # Refresh to get the updated likes_count from the event listener

        logger.info(f"User '{current_user.email}' successfully liked post ID {post_id}. New count: {post_to_like.likes_count}")
        return like_schemas.LikeActionResponse(
            message="Post successfully liked.",
            target_id=post_id,
            target_type=like_schemas.LikeTargetType.POST,
            action="liked",
            current_likes_count=post_to_like.likes_count
        )
    except IntegrityError: # Caught from crud.like.create_like if unique constraint violated
        db.rollback() # Ensure rollback if CRUD didn't or if error happens before CRUD's rollback
        logger.info(f"User '{current_user.email}' already liked post ID {post_id}. No action taken.")
        # Optionally, still return the current like count or a specific "already liked" message
        db.refresh(post_to_like) # Refresh to ensure we have the most current count
        return like_schemas.LikeActionResponse(
            message="Post was already liked by this user.",
            target_id=post_id,
            target_type=like_schemas.LikeTargetType.POST,
            action="liked", # Still "liked" as the state is liked
            current_likes_count=post_to_like.likes_count
        )
    except HTTPException as http_exc:
        logger.error(f"HTTPException during like action for post {post_id} by '{current_user.email}': {http_exc.detail}", exc_info=True)
        raise http_exc
    except Exception as e:
        logger.error(f"Unexpected error during like action for post {post_id} by '{current_user.email}': {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while liking the post."
        )


# --- Endpoint to UNLIKE a Post ---
@router.delete("/{post_id}/like", response_model=like_schemas.LikeActionResponse, status_code=status.HTTP_200_OK) # 204 is also common for delete
def unlike_a_post(
    *,
    post_id: int,
    db: Session = Depends(get_db),
    current_user: user_models.User = Depends(get_current_active_user) # Unliking requires auth
):
    """
    Allows an authenticated user to unlike (remove their like from) a specific post.
    Idempotent: If not liked, returns current state (or could be a 404 for the like).
    """
    logger.info(f"User '{current_user.email}' (ID: {current_user.id}) attempting to unlike post ID {post_id}.")

    # 1. Check if the post itself exists (optional, but good practice)
    post_to_unlike = post_crud.get_post_by_id(db, post_id=post_id)
    if not post_to_unlike:
        logger.warning(f"Post ID {post_id} not found for unlike attempt by user '{current_user.email}'.")
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    # 2. Find the specific like record to delete
    like_to_delete = like_crud.get_like(db, user_id=current_user.id, post_id=post_id)

    if not like_to_delete:
        logger.info(f"User '{current_user.email}' had not liked post ID {post_id}. No unlike action taken.")
        # It's common to return success even if there was no like, as the desired state (not liked) is achieved.
        # Or, you could raise a 404 Not Found for the "like" itself.
        # For now, let's return success with the current count.
        db.refresh(post_to_unlike) # Ensure count is fresh
        return like_schemas.LikeActionResponse(
            message="Post was not liked by this user or already unliked.",
            target_id=post_id,
            target_type=like_schemas.LikeTargetType.POST,
            action="unliked",
            current_likes_count=post_to_unlike.likes_count
        )

    # 3. Perform the deletion
    try:
        like_crud.delete_like(db=db, like_to_delete=like_to_delete)
        # The 'after_delete' event on Like model will handle decrementing Post.likes_count

        db.refresh(post_to_unlike) # Refresh to get the updated likes_count

        logger.info(f"User '{current_user.email}' successfully unliked post ID {post_id}. New count: {post_to_unlike.likes_count}")
        return like_schemas.LikeActionResponse(
            message="Post successfully unliked.",
            target_id=post_id,
            target_type=like_schemas.LikeTargetType.POST,
            action="unliked",
            current_likes_count=post_to_unlike.likes_count
        )
    except HTTPException as http_exc:
        logger.error(f"HTTPException during unlike action for post {post_id} by '{current_user.email}': {http_exc.detail}", exc_info=True)
        raise http_exc
    except Exception as e:
        logger.error(f"Unexpected error during unlike action for post {post_id} by '{current_user.email}': {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while unliking the post."
        )


# --- Endpoint to List Users who Liked a Post ---
# Assuming you have a PaginatedLikeResponse schema similar to PaginatedPostResponse
# from app.schemas.like import PaginatedLikeResponse # Define this if needed
# For now, returning List[LikeRead] for simplicity.
@router.get("/{post_id}/likes", response_model=List[like_schemas.LikeRead])
def get_likers_of_a_post(
    *,
    post_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[user_models.User] = Depends(get_current_active_user_optional), # Optional auth
    skip: int = Query(0, ge=0, description="Number of records to skip."),
    limit: int = Query(20, gt=0, le=100, description="Maximum number of records to return.") # Default limit to 20
):
    """
    Retrieve a paginated list of users who liked a specific post.
    - Visibility of the post itself should be checked first.
    """
    logger.info(f"Request to list likers for post ID {post_id} by user '{(current_user.email if current_user else 'Anonymous')}'.")

    # 1. Check if the post exists and if the current user can view it
    #    (Reusing logic similar to get_specific_post_by_id)
    post_orm = post_crud.get_post_by_id(db, post_id=post_id)
    if not post_orm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    # Authorization check for viewing the post (and thus its likes)
    is_author = current_user and (post_orm.user_id == current_user.id)
    is_superuser = current_user and current_user.is_superuser

    can_view_post = False
    if post_orm.is_draft:
        if is_author or is_superuser:
            can_view_post = True
    elif post_orm.visibility == PostVisibility.PUBLIC:
        can_view_post = True
    elif post_orm.visibility == PostVisibility.FOLLOWERS:
        if not current_user: # Anonymous can't see follower-only
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required to view this post's likes.")
        if is_author or is_superuser: # TODO: Add follower check
            can_view_post = True
    if not can_view_post:
        logger.warning(f"User '{(current_user.email if current_user else 'Anonymous')}' not authorized to view post ID {post_id}, thus cannot view its likes.")
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to view this post's likes.")

    # 2. Fetch the likes for the post
    try:
        likes_list_orm = like_crud.get_likes_for_post(db, post_id=post_id, skip=skip, limit=limit)
        # If you want a paginated response object:
        # total_likes = like_crud.count_likes_for_post(db, post_id=post_id)
        # return YourPaginatedLikeResponseSchema(total=total_likes, skip=skip, limit=limit, items=likes_list_orm)

        logger.info(f"Retrieved {len(likes_list_orm)} likes for post ID {post_id}.")
        return likes_list_orm # Each Like ORM object will be serialized by LikeRead (which includes UserOut)

    except HTTPException as http_exc:
        raise http_exc
    except Exception as e:
        logger.error(f"Unexpected error retrieving likes for post {post_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while fetching likes."
        )