from sqlalchemy import Column, Integer, ForeignKey, DateTime
from enum import Enum
from app.database import Base
from datetime import datetime, timezone
from sqlalchemy import UniqueConstraint, CheckConstraint
from sqlalchemy.orm import relationship


class LikeTargetType(Enum):
    POST = "POST"
    COMMENT = "COMMENT"



class Like(Base):
    __tablename__ = "likes"

    # Columns
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    post_id = Column(Integer, ForeignKey("posts.id", ondelete="CASCADE"), nullable=True)
    comment_id = Column(Integer, ForeignKey("comments.id", ondelete="CASCADE"), nullable=True)
    created_at = Column(DateTime, default=datetime.now(timezone.utc))

    # Relationships
    user = relationship(
        "User",
        lazy="joined",
        # If you have a User.likes relationship, add back_populates:
        back_populates="likes"
    )  # A user can have many likes

    # Ensuring a user can't like the same post or comment multiple times
    __table_args__ = (
        # Unique constraints for like-unlike behavior (a user can only like once per post/comment)
        UniqueConstraint("user_id", "post_id", name="uix_user_post_like"),
        UniqueConstraint("user_id", "comment_id", name="uix_user_comment_like"),
        CheckConstraint(
            "(post_id IS NOT NULL AND comment_id IS NULL) OR (post_id IS NULL AND comment_id IS NOT NULL)",
            name="check_like_either_post_or_comment"
        ),
    )

    def __repr__(self):
        return f"<Like(id={self.id}, user_id={self.user_id}, post_id={self.post_id}, comment_id={self.comment_id})>"