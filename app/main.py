import time
import logging
from sqlalchemy.exc import OperationalError
from fastapi import FastAPI
from app import models
from app.endpoints import user, media, post
from app.database import engine, Base
import uvicorn
from app import events

# Logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

logger.info("🚀 APP Starting...")

# Retry DB connection up to 4 times
max_attempts = 4
for attempt in range(1, max_attempts + 1):
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("✅ Database connected")
        break
    except OperationalError as e:
        logger.warning(f"⚠️ Attempt {attempt} failed: {e}")
        if attempt == max_attempts:
            logger.error("❌ Could not connect to the database after several attempts.")
            raise
        time.sleep(2)  # Wait before retrying

# Initialize FastAPI app
app = FastAPI()

# Include the user routes
app.include_router(user.router, prefix="/users", tags=["users"])
app.include_router(media.router, prefix="/media", tags=["media"])
app.include_router(post.router, prefix="/posts", tags=["posts"])

@app.get("/")
def read_root():
    return {"message": "Welcome to the FastAPI boilerplate!"}

logger.info("✅ Ready to accept requests")

# Optional: launch server if run directly
if __name__ == "__main__":
    logger.info("⚙️ Launching server on http://localhost:8000")
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)

