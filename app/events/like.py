# app/events/like_events.py

import logging
from sqlalchemy import event, text
from sqlalchemy.orm import object_session, attributes, noload # For getting session and checking attribute history

# Import your models
from app.models.like import Like # The model these events listen for
from app.models.post import Post
from app.models.comment import Comment # Assuming you have this model and it will have likes_count

logger = logging.getLogger(__name__)

@event.listens_for(Like, 'after_insert')
def after_like_insert_update_counts(mapper, connection, target_like: Like):
    """
    After a Like record is inserted, increment the likes_count on the
    associated Post or Comment using a direct SQL update for reliability.
    """
    # Session is not strictly needed if using connection.execute, but can be useful for other things
    # session = object_session(target_like)
    # if not session:
    #     logger.warning(f"Like ID {target_like.id} 'after_insert' event: not bound to a session.")
    #     # If not re-raising, the counter update won't happen.
    #     return

    logger.info(f"Like ID {target_like.id} 'after_insert' event: Preparing to update likes count via direct SQL.")

    try:
        if target_like.post_id:
            logger.debug(f"Like on Post ID {target_like.post_id}. Executing direct SQL update.")
            
            # Construct an UPDATE statement using SQLAlchemy's expression language (safer than raw string)
            # stmt = Post.__table__.update().\
            #     where(Post.__table__.c.id == target_like.post_id).\
            #     values(likes_count=Post.__table__.c.likes_count + 1)
            # connection.execute(stmt)
            
            # Or, using a simpler text-based statement:
            stmt = text("UPDATE posts SET likes_count = likes_count + 1 WHERE id = :post_id")
            result = connection.execute(stmt, {"post_id": target_like.post_id})

            if result.rowcount > 0:
                logger.info(f"Successfully executed direct SQL update for likes_count on Post ID {target_like.post_id}.")
            else:
                logger.warning(f"Direct SQL update for Post ID {target_like.post_id} affected 0 rows (post not found or count already maxed?). Like ID: {target_like.id}")

        elif target_like.comment_id:
            logger.debug(f"Like on Comment ID {target_like.comment_id}. Executing direct SQL update.")
            # Assuming Comment model has a likes_count attribute and table is 'comments'
            if hasattr(Comment, 'likes_count'): # Check if Comment model actually has likes_count
                # stmt = Comment.__table__.update().\
                #     where(Comment.__table__.c.id == target_like.comment_id).\
                #     values(likes_count=Comment.__table__.c.likes_count + 1)
                # connection.execute(stmt)

                stmt = text("UPDATE comments SET likes_count = likes_count + 1 WHERE id = :comment_id")
                result = connection.execute(stmt, {"comment_id": target_like.comment_id})

                if result.rowcount > 0:
                    logger.info(f"Successfully executed direct SQL update for likes_count on Comment ID {target_like.comment_id}.")
                else:
                    logger.warning(f"Direct SQL update for Comment ID {target_like.comment_id} affected 0 rows. Like ID: {target_like.id}")
            else:
                logger.warning(f"Comment model does not have 'likes_count' attribute. Cannot update for Comment ID {target_like.comment_id}.")
        else:
            logger.warning(f"Like ID {target_like.id} has neither post_id nor comment_id. Cannot update counts.")

    except Exception as e:
        logger.error(f"CRITICAL ERROR in 'after_like_insert_update_counts' (direct SQL) for Like ID {target_like.id}: {e}", exc_info=True)
        # Re-raise to ensure the main transaction rolls back
        raise


@event.listens_for(Like, 'after_delete')
def after_like_delete_update_counts(mapper, connection, target_like: Like):
    """
    After a Like record is deleted, decrement the likes_count on the
    associated Post or Comment using a direct SQL update.
    The target_like instance is in a 'deleted' state, but its attributes
    (like post_id, comment_id) are generally still accessible for the event.
    """
    # For 'after_delete', object_session(target_like) might sometimes return None
    # if the instance is fully detached. The 'connection' object is more reliable here.
    # We will use the connection object passed by the event.

    # Extract necessary IDs from the target_like instance BEFORE it's fully gone.
    # These attributes should still be on the instance in the 'deleted' state for this event.
    like_id_for_log = getattr(target_like, 'id', 'Unknown (deleted)') # Get id if still available
    post_id_from_deleted_like = target_like.post_id
    comment_id_from_deleted_like = target_like.comment_id
    user_id_from_deleted_like = target_like.user_id

    logger.info(
        f"Like (ID: {like_id_for_log}, UserID: {user_id_from_deleted_like}, "
        f"PostID: {post_id_from_deleted_like}, CommentID: {comment_id_from_deleted_like}) "
        f"'after_delete' event: Preparing to update likes count via direct SQL."
    )

    try:
        if post_id_from_deleted_like:
            logger.debug(f"Like deletion on Post ID {post_id_from_deleted_like}. Executing direct SQL update for decrement.")
            
            # Use a query that ensures likes_count does not go below 0
            stmt = text("""
                UPDATE posts 
                SET likes_count = CASE 
                                    WHEN likes_count > 0 THEN likes_count - 1 
                                    ELSE 0 
                                  END 
                WHERE id = :post_id
            """)
            # stmt = text("UPDATE posts SET likes_count = GREATEST(0, likes_count - 1) WHERE id = :post_id") # Alternative for some DBs
            
            result = connection.execute(stmt, {"post_id": post_id_from_deleted_like})

            if result.rowcount > 0:
                logger.info(f"Successfully executed direct SQL update to decrement likes_count on Post ID {post_id_from_deleted_like}.")
            else:
                # This can happen if the Post was deleted (e.g., via cascade) before this listener ran,
                # or if the post_id was somehow invalid.
                logger.warning(f"Direct SQL update to decrement likes_count for Post ID {post_id_from_deleted_like} affected 0 rows. Post might have been deleted. Like ID: {like_id_for_log}")

        elif comment_id_from_deleted_like:
            logger.debug(f"Like deletion on Comment ID {comment_id_from_deleted_like}. Executing direct SQL update for decrement.")
            
            # Check if Comment model has 'likes_count'. This check is conceptual here,
            # as we're writing direct SQL. The SQL assumes the 'comments' table has 'likes_count'.
            # If your Comment model definition in Python doesn't have likes_count,
            # that's a discrepancy, but the SQL will run if the DB column exists.
            # For consistency, ensure the Comment model and DB table both have likes_count if this is used.

            stmt = text("""
                UPDATE comments 
                SET likes_count = CASE 
                                    WHEN likes_count > 0 THEN likes_count - 1 
                                    ELSE 0 
                                  END 
                WHERE id = :comment_id
            """)
            # stmt = text("UPDATE comments SET likes_count = GREATEST(0, likes_count - 1) WHERE id = :comment_id")

            result = connection.execute(stmt, {"comment_id": comment_id_from_deleted_like})

            if result.rowcount > 0:
                logger.info(f"Successfully executed direct SQL update to decrement likes_count on Comment ID {comment_id_from_deleted_like}.")
            else:
                logger.warning(f"Direct SQL update to decrement likes_count for Comment ID {comment_id_from_deleted_like} affected 0 rows. Comment might have been deleted. Like ID: {like_id_for_log}")
        else:
            # This path implies the Like object in 'deleted' state had no post_id or comment_id.
            # Given your table constraints (CHECK constraint on Like model for either post_id or comment_id),
            # this should ideally not be reached if the object was valid before deletion.
            logger.warning(f"Deleted Like (ID: {like_id_for_log}) had neither post_id nor comment_id. Cannot update counts.")

    except Exception as e:
        logger.error(
            f"CRITICAL ERROR in 'after_like_delete_update_counts' (direct SQL) for Like (UserID: {user_id_from_deleted_like}, "
            f"PostID: {post_id_from_deleted_like}, CommentID: {comment_id_from_deleted_like}): {e}", exc_info=True
        )
        # Re-raise to ensure the main transaction (that deleted the Like) rolls back if this crucial counter update fails.
        raise

# logger.debug("like_events.py loaded and Like listeners are active.")