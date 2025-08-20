import smtplib
import ssl
import time
from email.message import EmailMessage
import logging
from app.core.config import SMTP_USERNAME, SMTP_PASSWORD
from app.decorators.request_handling import exponential_backoff

logger = logging.getLogger(__name__)

# Apply the decorator for exponential backoff
@exponential_backoff(max_retries=4, initial_delay=2, max_delay=8)
def send_verification_email(recipient_email: str, token: str):
    """
    Send a verification email to the user with the provided token.
    This function is decorated with exponential backoff to retry on failure.
    """
    subject = "Verify your email"
    verification_url = f"http://localhost:8000/users/verify-email?token={token}"

    body = f"""
    Hi there,

    Please click the link below to verify your email and activate your account:
    {verification_url}

    If you didn't sign up for this, please ignore this email.

    Thanks,
    Your App Team
    """

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = SMTP_USERNAME
    msg["To"] = recipient_email
    msg.set_content(body)

    try:
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
            server.login(SMTP_USERNAME, SMTP_PASSWORD)
            server.send_message(msg)
        logger.info(f"Verification email sent to {recipient_email}")
    except Exception as e:
        logger.error(f"Failed to send verification email to {recipient_email}: {e}")
        raise Exception("Failed to send email")
