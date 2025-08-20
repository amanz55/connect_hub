# app/events/post_events.py

import logging
from sqlalchemy import event
from sqlalchemy.orm import object_session # More direct import

# Import your models
from app.models.post import Post # The model this event listens for
from app.models.media import Media, MediaOwnerType # Related models needed for cleanup

# Optional: If you have a service for Cloudinary deletion to call or enqueue tasks
# from app.services.cloudinary_service import schedule_cloudinary_delete_task # Example

# Set up logger for this module
logger = logging.getLogger(__name__)

@event.listens_for(Post, 'before_delete')
def on_before_post_delete(mapper, connection, target_post: Post): # More generic name
    """
    SQLAlchemy event listener that fires before a Post instance is deleted.
    This handler can perform various cleanup or logging tasks.
    Currently, its primary responsibilities include:
    1. Cleaning up associated Media database records.
    2. (Future) Triggering asynchronous deletion of corresponding files from Cloudinary.
    3. (Future) Other pre-deletion tasks for a Post.
    """
    session = object_session(target_post)

    if not session:
        instance_id_str = str(target_post.id) if hasattr(target_post, 'id') and target_post.id is not None else 'Unknown ID'
        logger.warning(
            f"Post (ID: {instance_id_str}) 'before_delete' event: instance not bound to a session. "
            f"Cannot perform automated cleanup tasks."
        )
        return

    logger.info(
        f"Post ID {target_post.id} 'before_delete' event: Starting pre-deletion tasks."
    )

    try:
        # --- Task 1: Cleanup associated Media records ---
        logger.debug(f"Post ID {target_post.id}: Cleaning up associated media DB records.")
        media_to_delete_query = session.query(Media).filter(
            Media.owner_id == target_post.id,
            Media.owner_type == MediaOwnerType.POST # Use your Python Enum from models.media
        )
        media_items = media_to_delete_query.all()

        if media_items:
            logger.info(f"Post ID {target_post.id}: Found {len(media_items)} media item(s) to delete.")
            for media_item in media_items:
                logger.debug(
                    f"Post ID {target_post.id}: Processing media item ID {media_item.id} "
                    f"(Cloudinary public_id: {media_item.public_id_cloudinary}) for deletion."
                )

                # Placeholder for Cloudinary Deletion (Future Celery Task)
                # if media_item.public_id_cloudinary:
                #     logger.info(f"Post ID {target_post.id}: Scheduling Cloudinary deletion for public_id: {media_item.public_id_cloudinary}")
                #     # schedule_cloudinary_delete_task.delay(media_item.public_id_cloudinary, resource_type_for_cld)

                session.delete(media_item) # Mark Media DB record for deletion
                logger.info(f"Post ID {target_post.id}: Media DB record ID {media_item.id} marked for deletion.")
        else:
            logger.info(f"Post ID {target_post.id}: No associated media items found for deletion.")

        # --- Task 2: (Future) Other pre-deletion logic for Post ---
        # For example, if you needed to update some aggregates or notify other systems synchronously
        # logger.debug(f"Post ID {target_post.id}: Performing other pre-deletion tasks...")
        # ... your other logic here ...


        # Operations are registered with the session. The main transaction will handle commit/rollback.
        logger.info(f"Post ID {target_post.id}: Pre-deletion tasks completed.")

    except Exception as e:
        logger.error(
            f"Error during 'on_before_post_delete' for Post ID {target_post.id}: {e}",
            exc_info=True
        )
        # Re-raising the exception will roll back the entire transaction,
        # including the deletion of the Post itself if an error occurs here.
        raise

# You can add other listeners for the Post model in this file if needed.
# For example: @event.listens_for(Post, 'after_insert')