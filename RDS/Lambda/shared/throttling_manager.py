"""
Throttling management utilities for AWS API calls.
Implements exponential backoff and rate limiting.
"""
import time
import logging
from functools import wraps
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


def retry_with_backoff(max_retries=5, initial_delay=1, backoff_factor=2, max_delay=60):
    """
    Decorator for retrying functions with exponential backoff.

    Args:
        max_retries: Maximum number of retry attempts
        initial_delay: Initial delay in seconds
        backoff_factor: Multiplier for delay on each retry
        max_delay: Maximum delay between retries in seconds
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            delay = initial_delay
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except ClientError as e:
                    error_code = e.response.get('Error', {}).get('Code', '')

                    # Only retry on throttling errors
                    if error_code in ['Throttling', 'ThrottlingException', 'TooManyRequestsException',
                                     'RequestLimitExceeded', 'ProvisionedThroughputExceededException']:
                        last_exception = e

                        if attempt < max_retries:
                            sleep_time = min(delay, max_delay)
                            logger.warning(
                                f"Throttled on attempt {attempt + 1}/{max_retries + 1}. "
                                f"Retrying in {sleep_time}s... Error: {error_code}"
                            )
                            time.sleep(sleep_time)
                            delay *= backoff_factor
                        else:
                            logger.error(f"Max retries exceeded after {max_retries} attempts")
                            raise
                    else:
                        # Don't retry on other errors
                        raise
                except Exception as e:
                    # Don't retry on non-ClientError exceptions
                    logger.error(f"Non-retryable error: {e}")
                    raise

            # If we get here, all retries failed
            if last_exception:
                raise last_exception

        return wrapper
    return decorator


class ThrottlingManager:
    """Manages API call throttling with configurable delays."""

    def __init__(self, min_delay=0.5, max_delay=2.0):
        """
        Initialize throttling manager.

        Args:
            min_delay: Minimum delay between API calls in seconds
            max_delay: Maximum delay between API calls in seconds
        """
        self.min_delay = min_delay
        self.max_delay = max_delay
        self.last_call_time = 0

    def wait(self, delay=None):
        """
        Wait before making the next API call.

        Args:
            delay: Custom delay in seconds (uses min_delay if not specified)
        """
        current_time = time.time()
        time_since_last_call = current_time - self.last_call_time

        wait_time = delay or self.min_delay

        if time_since_last_call < wait_time:
            sleep_duration = wait_time - time_since_last_call
            logger.debug(f"Throttling: sleeping for {sleep_duration:.2f}s")
            time.sleep(sleep_duration)

        self.last_call_time = time.time()
