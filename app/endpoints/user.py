# app/endpoints/users.py
import logging
import app.crud.user as crud
import app.crud.media as media_crud # <--- NEW IMPORT
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import HTMLResponse, RedirectResponse
# from fastapi import status
from sqlalchemy.orm import Session
from app.schemas import user as schemas
from app.dependencies import get_db
from app.core.security import verify_password, create_access_token, create_email_verification_token, decode_email_verification_token
from app.core.utils import send_verification_email
from app.schemas.media import CloudinaryUploadInfo, MediaCreateInternal # <--- NEW IMPORT
from app.models.media import MediaType as DBMediaTypeEnum, MediaOwnerType as DBMediaOwnerTypeEnum # <--- NEW IMPORT for DB Enums
from fastapi.security import OAuth2PasswordRequestForm


router = APIRouter()

# User registration endpoint
logger = logging.getLogger(__name__)

@router.post("/register", response_model=schemas.MessageWithUser, status_code=status.HTTP_201_CREATED)
def register_user(user: schemas.UserCreateRequest, db: Session = Depends(get_db), is_superuser: bool = False):
    try:
        # Check if user already exists
        user_exists = crud.get_user_by_email_or_username(db, email=user.email, username=user.username)
        print(user_exists, "db user")
        if user_exists:
            logger.warning(f"Attempt to register with existing email or username: {user.email} or {user.username}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email or username already registered"
            )


        # Create new user
        core_user_data = schemas.UserCreate(
            email=user.email,
            username=user.username,
            password=user.password,
            bio=user.bio
        )
        new_user = crud.create_user(db=db, user=core_user_data, is_superuser=is_superuser)
        logger.info(f"New user created: {new_user.email}")


        # --- Handle Profile Picture if provided ---
        if user.profile_picture_info:
            logger.info(f"Profile picture info provided for user {new_user.email}")
            profile_pic_info: CloudinaryUploadInfo = user.profile_picture_info

            # Determine MediaType for DB from Cloudinary's resource_type
            db_media_type: DBMediaTypeEnum
            if profile_pic_info.resource_type == "image":
                db_media_type = DBMediaTypeEnum.IMAGE
            elif profile_pic_info.resource_type == "video": # Unlikely for profile pic, but for completeness
                db_media_type = DBMediaTypeEnum.VIDEO
            # Add other mappings if necessary, or raise error for unsupported types for profile_pic
            else:
                logger.warning(f"Unsupported resource_type '{profile_pic_info.resource_type}' for profile picture.")
                # Optionally, raise an error or just skip adding media if type is not 'image'
                # For now, let's assume we only proceed if it's an image for profile_picture_info
                if profile_pic_info.resource_type != "image":
                    # Or you could ignore this media item for profile picture
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Profile picture must be an image. Received type: {profile_pic_info.resource_type}"
                    )


            media_to_create_internal = MediaCreateInternal(
                owner_id=new_user.id, # Link to the newly created user
                owner_type=DBMediaOwnerTypeEnum.USER,
                media_type=db_media_type, # Should be DBMediaTypeEnum.IMAGE
                url=profile_pic_info.cloudinary_url,
                public_id_cloudinary=profile_pic_info.public_id,
                original_filename_db=profile_pic_info.original_upload_filename,
                file_format_db=profile_pic_info.format,
                size_bytes_db=profile_pic_info.size_bytes,
                width_px_db=profile_pic_info.width,
                height_px_db=profile_pic_info.height,
                duration_sec_db=profile_pic_info.duration # Will be None for images
            )
            try:
                created_profile_pic_media = media_crud.create_media(db=db, media_data=media_to_create_internal)
                logger.info(f"Profile picture media record created with ID: {created_profile_pic_media.id} for user {new_user.id}")
                # After creating media, refresh the new_user object if you want the
                # profile_pictures relationship to be populated in the response object.
                # This is because new_user was fetched before its media was created.
                db.refresh(new_user)
            except Exception as media_exc:
                logger.error(f"Failed to create media record for profile picture for user {new_user.id}: {media_exc}")
                # Decide on error handling: User is created, but profile pic media failed.
                # For now, we'll proceed but the user won't have this initial profile pic.
                # In a transactional system, you might roll back user creation.
                # Or, inform the user that the profile picture couldn't be saved.

    except HTTPException as http_exc: # Catch specific HTTP exceptions first
        raise http_exc
    except Exception as e:
        logger.error(f"Database error during registration: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while creating the user."
        )

    except Exception as e:
        logger.error(f"Database error during registration: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while creating the user."
        )

    # Send verification email
    try:
        token = create_email_verification_token({"sub": new_user.email})
        send_verification_email(new_user.email, token)
        logger.info(f"Verification email sent to: {new_user.email}")
    except Exception as e:
        logger.error(f"Failed to send verification email: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="User created but failed to send verification email."
        )

    return {
        "message": "User registered successfully. Please check your email to verify your account.",
        "user": new_user
    }

# User login endpoint (simplified)
@router.post("/login", response_model=schemas.LoginResponse)
def login_user( # Function name kept as login_user
    form_data: OAuth2PasswordRequestForm = Depends(), # Changed to accept form data
    db: Session = Depends(get_db)
):
    try:
        # Use form_data.username as the email, and form_data.password for the password
        db_user = crud.get_user_by_email(db, email=form_data.username)

        if not db_user or not verify_password(form_data.password, db_user.hashed_password):
            # logger.warning(f"Invalid credentials for username (email): {form_data.username}")
            raise HTTPException(status_code=400, detail="Invalid credentials") # Kept your original detail

        # Token is issued regardless of db_user.is_active here.
        # The get_current_active_user dependency will check is_active for protected routes.
        access_token = create_access_token(data={"sub": db_user.email})

        return {
            "message": "Login successful",
            "access_token": access_token,
            "token_type": "bearer",
            "user": db_user # This will be serialized by UserOut
        }

    except HTTPException as http_exc:
        # Re-raise known HTTP exceptions
        raise http_exc

    except Exception as e:
        # logging.error(f"Login failed for {form_data.username}: {e}", exc_info=True) # Added exc_info if using logger
        # Using form_data.username in log message if available, else fallback or omit
        username_for_log = form_data.username if hasattr(form_data, 'username') else "N/A"
        logging.error(f"Login failed for {username_for_log}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error during login.")


@router.get("/verify-email", response_class=HTMLResponse)
def verify_email(token: str, db: Session = Depends(get_db)):
    email = decode_email_verification_token(token)
    print(email, "This is the email used")
    if not email:
        raise HTTPException(status_code=400, detail="Invalid or expired token")

    user = crud.get_user_by_email(db, email=email)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if not user.is_active:
        user.is_active = True
        db.commit()
    # return RedirectResponse(url="http://localhost:8080/login", status_code=302) When I have fully working frontend!
    return HTMLResponse(content="""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>Email Verified</title>
        <style>
            body {
                background-color: #f4f4f4;
                font-family: Arial, sans-serif;
                text-align: center;
                padding-top: 100px;
            }
            .container {
                background-color: white;
                padding: 40px;
                margin: auto;
                width: 50%;
                border-radius: 10px;
                box-shadow: 0 4px 6px rgba(0,0,0,0.1);
            }
            h1 {
                color: green;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>Email Verified Successfully ✅</h1>
            <p>You can now <a href="http://localhost:8080/login">login</a> to your account.</p>
        </div>
    </body>
    </html>
    """, status_code=200)


@router.get("/{user_id}", response_model=schemas.UserOut)
def get_user(user_id: int, db: Session = Depends(get_db)):
    try:
        db_user = crud.get_user_by_id(db, user_id)
        if not db_user:
            raise HTTPException(status_code=404, detail="User not found")
        return db_user

    except HTTPException as http_exc:
        raise http_exc

    except Exception as e:
        logging.error(f"Failed to retrieve user with ID {user_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error while fetching user.")
