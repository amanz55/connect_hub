# app/models/user.py

from sqlalchemy import Column, Integer, String, Boolean, and_
from app.database import Base
from sqlalchemy.orm import relationship, foreign
from app.models.media import Media, MediaOwnerType, MediaType

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    bio = Column(String, nullable=True)
    username = Column(String, unique=True, index=True, nullable=False)
    posts = relationship("Post", back_populates="user", lazy="selectin", cascade="all, delete-orphan")
    comments = relationship("Comment", back_populates="user", lazy="selectin", cascade="all, delete-orphan") # Added
    likes = relationship("Like", back_populates="user", lazy="selectin", cascade="all, delete-orphan") # Added
    profile_pictures = relationship(
        "Media",
        primaryjoin=lambda: and_(
            User.id == foreign(Media.owner_id),
            Media.owner_type == MediaOwnerType.USER, # Assuming you use USER type for profile pics
            Media.media_type == MediaType.IMAGE    # Further filter to only images for this relationship
        ),
        order_by=Media.created_at.desc(), # Order by creation date, newest first
        # uselist=False, # If a user has only ONE profile picture, if not which is out case then it is True and we can omit it.
        lazy="selectin", # I'm saying I almost always load the images when I request for the user so fetch them too.
        cascade="all, delete-orphan" # If deleting user deletes their profile pictures
        # back_populates="user_owner" # If you define a Media.user_owner relationship
    )
    hashed_password = Column(String, nullable=False)
    is_active = Column(Boolean, default=False)
    is_superuser = Column(Boolean, default=False)
