import time
import requests
import logging

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from ingestion.config import (
    MAX_RETRIES,
    BACKOFF_FACTOR
)


# Initialize module-level logger.
logger = logging.getLogger(__name__)


# HTTP status codes representing temporary failures.
RETRYABLE_STATUS_CODES = {
    408,  # Request Timeout
    429,  # Too Many Requests
    500,  # Internal Server Error
    502,  # Bad Gateway
    503,  # Service Unavailable
    504   # Gateway Timeout
}


# ==========================================
# 1. IDENTIFY RETRYABLE ERRORS
# ==========================================

def is_retryable_error(error):

    # SSL certificate errors should not be retried.
    if isinstance(error, requests.exceptions.SSLError):

        return False

    # Check whether an HTTP error is temporary.
    if isinstance(error, requests.exceptions.HTTPError):

        response = error.response

        if response is None:

            return False

        return (
            response.status_code
            in RETRYABLE_STATUS_CODES
        )

    # Network-related errors can be temporary.
    return isinstance(
        error,
        (
            requests.exceptions.ConnectionError,
            requests.exceptions.Timeout,
            requests.exceptions.ChunkedEncodingError
        )
    )


# ==========================================
# 2. HANDLE RETRY-AFTER HEADER
# ==========================================

def get_retry_after(error):

    # Safely retrieve the HTTP response.
    response = getattr(error, "response", None)

    if response is None:

        return None

    # Retrieve the server-requested waiting period.
    retry_after = response.headers.get("Retry-After")

    if not retry_after:

        return None

    # CASE 1:
    # Retry-After contains a number of seconds.
    try:

        return max(0, int(retry_after))

    except ValueError:

        # CASE 2:
        # Retry-After contains an HTTP date.
        try:

            retry_time = parsedate_to_datetime(
                retry_after
            )

            # Ensure timezone information is available.
            if retry_time.tzinfo is None:

                retry_time = retry_time.replace(
                    tzinfo=timezone.utc
                )

            # Calculate remaining waiting time.
            delay = (
                retry_time -
                datetime.now(timezone.utc)
            ).total_seconds()

            return max(0, delay)

        except (ValueError, TypeError, OverflowError):

            # Ignore malformed Retry-After values.
            return None


# ==========================================
# 3. EXECUTE OPERATION WITH RETRIES
# ==========================================

def execute_with_retry(operation, *args, **kwargs):

    # Three retries plus the initial attempt
    # results in four total attempts.
    total_attempts = MAX_RETRIES + 1

    # Safely retrieve the operation name.
    # Ordinary functions have __name__.
    # Mock objects may not have this attribute.
    operation_name = getattr(
        operation,
        "__name__",
        type(operation).__name__
    )

    # Execute until successful or retries are exhausted.
    for attempt in range(1, total_attempts + 1):

        try:

            logger.debug(
                "Executing operation",
                extra={
                    "event": "OPERATION_ATTEMPT",
                    "details": {
                        "operation": operation_name,
                        "attempt": attempt,
                        "total_attempts": total_attempts
                    }
                }
            )

            # Execute the original operation with
            # its positional and keyword arguments.
            result = operation(*args, **kwargs)

            # Record successful recovery after failure.
            if attempt > 1:

                logger.info(
                    "Operation recovered successfully",
                    extra={
                        "event": "RETRY_RECOVERED",
                        "details": {
                            "operation": operation_name,
                            "successful_attempt": attempt
                        }
                    }
                )

            # Stop retrying once the operation succeeds.
            return result

        except Exception as error:

            # ==================================
            # CASE 1: NON-RETRYABLE ERROR
            # ==================================

            if not is_retryable_error(error):

                logger.error(
                    "Non-retryable operation failure",
                    extra={
                        "event": "NON_RETRYABLE_FAILURE",
                        "details": {
                            "operation": operation_name,
                            "attempt": attempt,
                            "error_type": type(error).__name__
                        }
                    }
                )

                # Immediately propagate permanent errors.
                raise

            # ==================================
            # CASE 2: RETRIES EXHAUSTED
            # ==================================

            if attempt == total_attempts:

                logger.error(
                    "Maximum retry attempts exhausted",
                    extra={
                        "event": "RETRIES_EXHAUSTED",
                        "details": {
                            "operation": operation_name,
                            "total_attempts": total_attempts,
                            "error_type": type(error).__name__
                        }
                    }
                )

                # Propagate the final exception.
                raise

            # ==================================
            # CASE 3: TEMPORARY FAILURE
            # ==================================

            # Calculate exponential backoff.
            # With BACKOFF_FACTOR = 2:
            # Attempt 1: 2 seconds
            # Attempt 2: 4 seconds
            # Attempt 3: 8 seconds
            delay = BACKOFF_FACTOR ** attempt

            # Check whether the source has requested
            # a specific waiting period.
            retry_after = get_retry_after(error)

            if retry_after is not None:

                # Respect whichever delay is longer.
                delay = max(delay, retry_after)

            logger.warning(
                "Temporary failure. Retrying operation",
                extra={
                    "event": "RETRY_ATTEMPT",
                    "details": {
                        "operation": operation_name,
                        "failed_attempt": attempt,
                        "next_attempt": attempt + 1,
                        "total_attempts": total_attempts,
                        "retry_delay_seconds": delay,
                        "error_type": type(error).__name__
                    }
                }
            )

            # Wait before attempting the operation again.
            time.sleep(delay)