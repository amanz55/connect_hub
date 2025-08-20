import time
import logging
from functools import wraps

logger = logging.getLogger(__name__)

def exponential_backoff(max_retries: int = 4, initial_delay: float = 1.0, max_delay: float = 16.0):
    """
    Exponential backoff decorator for retrying a function with increasing delays.

    Parameters:
    - max_retries: Maximum number of retries before giving up.
    - initial_delay: Initial delay before the first retry (in seconds).
    - max_delay: Maximum delay before retrying (in seconds). The delay will be capped to this value.

    Returns:
    - The result of the function if successful.
    - Raises the last caught exception if max_retries is exceeded.
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            retries = 0
            delay = initial_delay

            while retries <= max_retries:
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if retries == max_retries:
                        logger.error(f"Max retries reached for {func.__name__}. Error: {e}")
                        raise e
                    retries += 1
                    logger.warning(f"Attempt {retries} failed for {func.__name__}. Retrying in {delay} seconds...")
                    time.sleep(delay)
                    delay = min(delay * 2, max_delay)  # Exponentially increase delay but cap at max_delay
        return wrapper
    return decorator
