from dotenv import load_dotenv
import os

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY", "secret")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "")
ALGORITHM = os.getenv("ALGORITHM", "")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", ""))
EMAIL_VERIFY_EXPIRE_MINUTES = int(os.getenv("EMAIL_VERIFY_EXPIRE_MINUTES", ""))
