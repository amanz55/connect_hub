from sqlalchemy import Column, Integer, Text, ForeignKey, DateTime, Boolean, Enum as SqlEnum, and_
from sqlalchemy.orm import relationship, foreign
from datetime import datetime, timezone
from enum import Enum
from app.database import Base
from app.models.media import Media, MediaOwnerType # Import Media and MediaOwnerType



class PostVisibility(Enum):
    PUBLIC = "PUBLIC"
    FOLLOWERS = "FOLLOWERS"

class Post(Base):
    __tablename__ = "posts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    content = Column(Text, nullable=True)
    visibility = Column(SqlEnum(PostVisibility), default=PostVisibility.PUBLIC, nullable=False)
    is_draft = Column(Boolean, default=True, nullable=False)

    created_at = Column(DateTime, default=datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc))

    # ✅ Denormalized count columns (NEW)
    likes_count = Column(Integer, default=0, nullable=False)
    comments_count = Column(Integer, default=0, nullable=False)
    shares_count = Column(Integer, default=0, nullable=False)

    # Relationships
    user = relationship("User", back_populates="posts", lazy="joined") # I almost always need the user object while fetching for post so fetch it too.
    comments = relationship("Comment", back_populates="post", lazy="selectin", cascade="all, delete-orphan") # I almost always need the comments and they are many hence selectin.
    media = relationship(
        "Media",
        primaryjoin=lambda: and_(
            Post.id == foreign(Media.owner_id),
            Media.owner_type == MediaOwnerType.POST # Use the enum member from your Media model
        ),
        cascade="all, delete-orphan",
        # Consider adding a loading strategy if you frequently access Post.media
        lazy="selectin" # Example: use selectin loading
        # You might also need to define a back_populates on the Media side if you want
        # Media.post_owner = relationship("Post", primaryjoin=...)
        # but for one-way (Post -> Media), this is sufficient.
    )
    likes = relationship("Like", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Post(id={self.id}, user_id={self.user_id}, visibility='{self.visibility.value}')>"
    # def __str__(self):
    #     return f"Post(id={self.id}, user_id={self.user_id}, visibility='{self.visibility.value}')"
    # def __hash__(self):
    #     return hash((self.id, self.user_id, self.visibility))
    # def __eq__(self, other):
    #     if not isinstance(other, Post):
    #         return NotImplemented
    #     return (self.id, self.user_id, self.visibility) == (other.id, other.user_id, other.visibility)
    # def __ne__(self, other):
    #     if not isinstance(other, Post):
    #         return NotImplemented
    #     return (self.id, self.user_id, self.visibility) != (other.id, other.user_id, other.visibility)
    # def __lt__(self, other):
    #     if not isinstance(other, Post):
    #         return NotImplemented
    #     return (self.id, self.user_id, self.visibility) < (other.id, other.user_id, other.visibility)
    # def __le__(self, other):
    #     if not isinstance(other, Post):
    #         return NotImplemented
    #     return (self.id, self.user_id, self.visibility) <= (other.id, other.user_id, other.visibility)
    # def __gt__(self, other):
    #     if not isinstance(other, Post):
    #         return NotImplemented
    #     return (self.id, self.user_id, self.visibility) > (other.id, other.user_id, other.visibility)
    # def __ge__(self, other):
    #     if not isinstance(other, Post):
    #         return NotImplemented
    #     return (self.id, self.user_id, self.visibility) >= (other.id, other.user_id, other.visibility)
    # def __bool__(self):
    #     return bool(self.id)
    # def __len__(self):
    #     return len(self.id)
    # def __contains__(self, item):
    #     return item in (self.id, self.user_id, self.visibility)
    # def __iter__(self):
    #     yield self.id
    #     yield self.user_id
    #     yield self.visibility
    # def __reversed__(self):
    #     yield self.visibility
    #     yield self.user_id
    #     yield self.id
    # def __format__(self, format_spec):
    #     return f"Post(id={self.id}, user_id={self.user_id}, visibility='{self.visibility.value}')"
    # def __sizeof__(self):
    #     return super().__sizeof__() + sum(map(len, self.__dict__.values()))
    # def __dir__(self):
    #     return super().__dir__() + list(self.__dict__.keys())
    # def __getattr__(self, name):
    #     if name in self.__dict__:
    #         return self.__dict__[name]
    #     raise AttributeError(f"{self.__class__.__name__} object has no attribute '{name}'")
    # def __setattr__(self, name, value):
    #     if name in self.__dict__:
    #         self.__dict__[name] = value
    #     else:
    #         raise AttributeError(f"{self.__class__.__name__} object has no attribute '{name}'")
    # def __delattr__(self, name):
    #     if name in self.__dict__:
    #         del self.__dict__[name]
    #     else:
    #         raise AttributeError(f"{self.__class__.__name__} object has no attribute '{name}'")
    # def __copy__(self):
    #     return Post(
    #         id=self.id,
    #         user_id=self.user_id,
    #         content=self.content,
    #         visibility=self.visibility,
    #         is_draft=self.is_draft,
    #         created_at=self.created_at,
    #         updated_at=self.updated_at,
    #         likes_count=self.likes_count,
    #         comments_count=self.comments_count,
    #         shares_count=self.shares_count
    #     )
    # def __deepcopy__(self, memo):
    #     return Post(
    #         id=self.id,
    #         user_id=self.user_id,
    #         content=self.content,
    #         visibility=self.visibility,
    #         is_draft=self.is_draft,
    #         created_at=self.created_at,
    #         updated_at=self.updated_at,
    #         likes_count=self.likes_count,
    #         comments_count=self.comments_count,
    #         shares_count=self.shares_count
    #     )