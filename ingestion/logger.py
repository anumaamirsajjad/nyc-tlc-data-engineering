# Import Python's built-in logging library.
import logging

# Used to convert log dictionaries into JSON strings.
import json

# Used to generate UTC timestamps.
from datetime import datetime, timezone

# Automatically rotates log files when they reach
# a configured size limit.
from logging.handlers import RotatingFileHandler

# Stores execution context for the current ingestion run.
from contextvars import ContextVar

# Import centralized logging configuration.
from ingestion.config import (
    LOG_DIR,
    LOG_LEVEL,
    LOG_FILENAME,
    LOG_MAX_BYTES,
    LOG_BACKUP_COUNT
)


# Create a context variable to store ingestion run details.
# Initially, no run context is available.
run_context = ContextVar(
    "run_context",
    default=None
)


def set_run_context(run_id, dataset, year, month):

    # Store information that should appear in every
    # log generated during this ingestion execution.
    return run_context.set({
        "run_id": run_id,
        "dataset": dataset,
        "source_period": f"{year}-{month:02d}"
    })


def clear_run_context(token):

    # Restore the previous context after execution ends.
    run_context.reset(token)


# Define a custom formatter by inheriting from
# Python's built-in logging.Formatter class.
class JSONFormatter(logging.Formatter):

    # Override the parent's format() method.
    # record contains information about a logging event.
    def format(self, record):

        # Retrieve the current ingestion context.
        # Use an empty dictionary if no context exists.
        context = run_context.get() or {}

        # Construct a dictionary representing the log.
        log_entry = {

            # record.created contains the event timestamp
            # as seconds since the Unix epoch.
            "timestamp": datetime.fromtimestamp(
                record.created,
                tz=timezone.utc
            ).isoformat(),

            # Severity name, e.g. INFO or ERROR.
            "level": record.levelname,

            # Name of the logger that generated the event.
            "module": record.name,

            # Retrieve the ingestion run ID.
            "run_id": context.get("run_id"),

            # Retrieve the dataset being processed.
            "dataset": context.get("dataset"),

            # Retrieve the source year and month.
            "source_period": context.get("source_period"),

            # getattr() retrieves an object's attribute.
            # GENERAL is the fallback if event is missing.
            "event": getattr(
                record,
                "event",
                "GENERAL"
            ),

            # Retrieve the formatted log message.
            "message": record.getMessage(),

            # Retrieve optional additional information.
            "details": getattr(
                record,
                "details",
                {}
            )
        }

        # Check whether exception information is available.
        if record.exc_info:

            # Record the exception class name without
            # exposing the complete raw exception message.
            log_entry["error_type"] = (
                record.exc_info[0].__name__
            )

        # Convert the dictionary into a JSON string.
        # No indentation keeps each event on one line.
        return json.dumps(
            log_entry,
            ensure_ascii=False,
            default=str
        )


def configure_logging():

    # Create the logs directory if it does not exist.
    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # Retrieve the parent logger for our ingestion package.
    logger = logging.getLogger("ingestion")

    # Set the minimum severity level.
    logger.setLevel(LOG_LEVEL)

    # Prevent logs from also being passed to the root logger.
    # This helps avoid duplicate log messages.
    logger.propagate = False

    # If handlers already exist, return the configured logger.
    # This prevents adding duplicate handlers when the
    # function is called multiple times.
    if logger.handlers:
        return logger

    # Create an instance of our custom JSON formatter.
    formatter = JSONFormatter()

    # ==========================================
    # Console Handler
    # ==========================================

    # StreamHandler displays logs in the terminal.
    console_handler = logging.StreamHandler()

    # Apply the configured logging level.
    console_handler.setLevel(LOG_LEVEL)

    # Apply our JSON formatting rules.
    console_handler.setFormatter(formatter)

    # ==========================================
    # File Handler
    # ==========================================

    # The / operator joins Path objects with filenames.
    log_file = LOG_DIR / LOG_FILENAME

    # Create a rotating file handler.
    file_handler = RotatingFileHandler(

        # Destination of the log file.
        filename=log_file,

        # Rotate when the file reaches this size.
        maxBytes=LOG_MAX_BYTES,

        # Number of rotated backups to retain.
        backupCount=LOG_BACKUP_COUNT,

        # Character encoding used when writing logs.
        encoding="utf-8"
    )

    # Apply the configured logging level.
    file_handler.setLevel(LOG_LEVEL)

    # Apply the JSON formatter.
    file_handler.setFormatter(formatter)

    # Attach both handlers to the application logger.
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    # Return the fully configured logger.
    return logger