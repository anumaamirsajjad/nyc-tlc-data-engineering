import logging
from datetime import date

import requests

from ingestion.config import (
    BASE_URL,
    CHUNK_SIZE,
    CONNECT_TIMEOUT,
    DOWNLOAD_DIR,
    FILE_FORMAT,
    READ_TIMEOUT,
    SUPPORTED_DATASETS,
)
from ingestion.retry import execute_with_retry

# Create a child logger that inherits the parent
# ingestion logger's configuration.
logger = logging.getLogger(__name__)


def validate_parameters(dataset, year, month):

    # Validate the requested dataset.
    if dataset not in SUPPORTED_DATASETS:
        raise ValueError(
            f"Unsupported dataset: {dataset}"
        )

    # Validate parameter data types.
        # Validate parameter data types.
    if not isinstance(year, int) or not isinstance(month, int):
        raise TypeError("Year and month must be integers.")
    # Validate the month range.
    if not 1 <= month <= 12:
        raise ValueError(
            "Month must be between 1 and 12."
        )

    # Validate the year range.
    if not 1 <= year <= date.today().year:
        raise ValueError("Invalid source year.")

    # Prevent requests for future source periods.
    source_period = date(year, month, 1)

    if source_period > date.today():
        raise ValueError(
            "Source period cannot be in the future."
        )


def build_filename(dataset, year, month):

    # Validate parameters before constructing the filename.
    validate_parameters(dataset, year, month)

    filename = (
        f"{dataset}_tripdata_"
        f"{year}-{month:02d}.{FILE_FORMAT}"
    )

    return filename


def build_source_url(dataset, year, month):

    # Generate the source filename.
    filename = build_filename(
        dataset, year, month
    )

    # Construct the complete download URL.
    source_url = f"{BASE_URL}/{filename}"

    return source_url


def _download_once(dataset, year, month):

    # Generate the filename and source URL.
    filename = build_filename(dataset, year, month)

    source_url = build_source_url(
        dataset, year, month
    )

    # Create the local download directory if necessary.
    DOWNLOAD_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # Define the final and temporary file paths.
    file_path = DOWNLOAD_DIR / filename

    temp_path = DOWNLOAD_DIR / f"{filename}.part"

    # Record the beginning of the download operation.
    logger.info(
        "Source download started",
        extra={
            "event": "DOWNLOAD_STARTED",
            "details": {
                "source_url": source_url,
                "filename": filename
            }
        }
    )

    try:

        # Establish a streaming HTTP connection.
        with requests.get(
            source_url,
            stream=True,
            timeout=(CONNECT_TIMEOUT, READ_TIMEOUT)
        ) as response:

            # Raise an exception for unsuccessful HTTP responses.
            response.raise_for_status()

            # Write the downloaded data in chunks.
            with open(temp_path, "wb") as file:

                for chunk in response.iter_content(
                    chunk_size=CHUNK_SIZE
                ):

                    if chunk:
                        file.write(chunk)

        # Replace the final file only after download completion.
        temp_path.replace(file_path)

        # Record successful download and local file size.
        logger.info(
            "Source download completed",
            extra={
                "event": "DOWNLOAD_COMPLETED",
                "details": {
                    "filename": filename,
                    "file_size_bytes": file_path.stat().st_size
                }
            }
        )

        return file_path

    except Exception as error:

        # Remove the incomplete temporary file.
        temp_path.unlink(missing_ok=True)

        # Record the failed download attempt.
        logger.warning(
            "Source download attempt failed",
            extra={
                "event": "DOWNLOAD_ATTEMPT_FAILED",
                "details": {
                    "filename": filename,
                    "error_type": type(error).__name__
                }
            }
        )

        # Propagate the original exception to retry.py.
        raise


def download_file(dataset, year, month):

    # Validate parameters before initiating the download.
    validate_parameters(
        dataset,
        year,
        month
    )

    # Execute the download using the existing retry mechanism.
    return execute_with_retry(
        _download_once,
        dataset,
        year,
        month
    )