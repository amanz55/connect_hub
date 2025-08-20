# app/events/__init__.py

import logging

# Import each event module from this package.
# This ensures that the @event.listens_for decorators within these modules
# are executed, registering the listeners with SQLAlchemy when this package is loaded.
from . import post, like  # Import post and like events
# from . import media_events  # Uncomment when you create media_events.py
# from . import user_events   # Uncomment when you create user_events.py
# Add other event modules here as you create them

# Set up a logger for this package (optional, but good for confirming it loaded)
logger = logging.getLogger(__name__)
logger.info("Application event listeners package initialized (e.g., app.events.__init__ executed).")