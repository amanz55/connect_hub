# app/crud/users.py

from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from app.models.user import User
from app.schemas.user import UserCreate
from app.core.security import hash_password
from fastapi import HTTPException, status


def create_user(db: Session, user: UserCreate, is_superuser: bool = False) -> User:
    print(hash_password(user.password), "hashed password")
    try:
        db_user = User(
            email=user.email,
            username=user.username,
            bio=user.bio,
            hashed_password=hash_password(user.password),
            is_active=False,
            is_superuser=is_superuser,
        )
        db.add(db_user)
        db.commit()
        print(db_user.__dict__, "db user in create_user")
        db.refresh(db_user)
        return db_user
    except SQLAlchemyError as e:
        db.rollback()
        print(f"SQLAlchemyError: {e}")  # Add this line for debugging
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error during user creation."
        )


def get_user_by_email(db: Session, email: str) -> User | None:
    try:
        return db.query(User).filter(User.email == email).first()
    except SQLAlchemyError as e:
        print(f"SQLAlchemyError while retrieving user by email: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while retrieving user by email."
        )


def get_user_by_id(db: Session, user_id: int) -> User | None:
    try:
        return db.query(User).filter(User.id == user_id).first()
    except SQLAlchemyError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while retrieving user by ID."
        )


def get_user_by_username(db: Session, username: str) -> User | None:
    try:
        return db.query(User).filter(User.username == username).first()
    except SQLAlchemyError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while retrieving user by username."
        )


def get_user_by_email_or_username(db: Session, username: str, email: str) -> User | None:
    """
    Retrieve a user by email or username.
    """
    try:
        return db.query(User).filter(
            (User.email == email) | (User.username == username)
        ).first()
    except SQLAlchemyError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while retrieving user by email or username."
        )



