from sqlalchemy import Column, Integer, Text, ForeignKey, DateTime, and_, or_, CheckConstraint
from app.database import Base
from datetime import datetime, timezone
from sqlalchemy.orm import relationship, foreign
from app.models.media import Media, MediaOwnerType # Import Media and MediaOwnerType



class Comment(Base):
    __tablename__ = "comments"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    post_id = Column(Integer, ForeignKey("posts.id", ondelete="CASCADE"), nullable=False)
    parent_id = Column(Integer, ForeignKey("comments.id", ondelete="CASCADE"), nullable=True)

    content = Column(Text, nullable=False)
    level = Column(Integer, default=0) # Good for threaded comments
    # Denormalized count columns
    likes_count = Column(Integer, default=0, nullable=False)

    created_at = Column(DateTime, default=datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc))

    # Relationships
    post = relationship("Post", back_populates="comments", lazy="joined")
    user = relationship("User", back_populates="comments", lazy="joined") # Corrected to match User.comments
    parent = relationship("Comment", remote_side=[id], back_populates="replies", lazy="joined")
    replies = relationship("Comment", back_populates="parent", lazy="selectin", cascade="all, delete-orphan")
    media = relationship(
        "Media",
        primaryjoin=lambda: and_(
            Comment.id == foreign(Media.owner_id),
            Media.owner_type == MediaOwnerType.COMMENT # Use the enum member
        ),
        cascade="all, delete-orphan",
        # lazy="selectin" # Example
    )
    likes = relationship("Like", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint(
            or_(
                and_(level == 0, parent_id.is_(None)),  # Translates to: (level = 0 AND parent_id IS NULL)
                and_(level > 0, parent_id.isnot(None)) # Translates to: (level > 0 AND parent_id IS NOT NULL)
            ),
            name="ck_comment_level_parent_consistency"
        ),
    )

    # __table_args__ = (
    #     CheckConstraint(
    #             "(level = 0 AND parent_id IS NULL) OR (level > 0 AND parent_id IS NOT NULL)",
    #             name="ck_comment_level_parent_consistency"
    #         ),
    # )

    def __repr__(self):
        return f"<Comment(id={self.id}, post_id={self.post_id}, user_id={self.user_id}, level={self.level})>"