import hashlib
import logging
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from ingestion.config import (
    CHUNK_SIZE,
    EXPECTED_COLUMN_TYPES,
    REQUIRED_COLUMNS,
    SUPPORTED_DATASETS,
)

# Create a child logger named ingestion.validator.
# It inherits the centralized logging configuration.
logger = logging.getLogger(__name__)

class FileValidationError(Exception):
    pass


def is_compatible_type(actual_type, expected_type):
    
    if expected_type == "integer":

        return pa.types.is_integer(actual_type)

    if expected_type == "numeric":

        return (
            pa.types.is_integer(actual_type)
            or pa.types.is_floating(actual_type)
            or pa.types.is_decimal(actual_type)
        )

    if expected_type == "timestamp":

        return pa.types.is_timestamp(actual_type)

    return False



def calculate_checksum(file_path):
    
    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        while True:

            chunk = file.read(CHUNK_SIZE)

            if not chunk:
                break

            sha256.update(chunk)

    return sha256.hexdigest()


def _validate_file(file_path, dataset):
    
    file_path = Path(file_path)

    # 1. Validate dataset
    if dataset not in SUPPORTED_DATASETS:
        raise FileValidationError(
            f"Unsupported dataset: {dataset}"
        )

    # 2. Check file existence
    if not file_path.is_file():
        raise FileValidationError(
            f"File does not exist: {file_path}"
        )

    # 3. Check file extension
    if file_path.suffix.lower() != ".parquet":
        raise FileValidationError(
            "Invalid file extension. Expected Parquet."
        )

    # 4. Check file size
    file_size = file_path.stat().st_size

    if file_size == 0:
        raise FileValidationError(
            "Downloaded file is empty."
        )

    # 5. Check Parquet readability
    try:

        parquet_file = pq.ParquetFile(file_path)

        schema = parquet_file.schema_arrow

        row_count = parquet_file.metadata.num_rows

        column_count = len(schema.names)

    except Exception as error:

        raise FileValidationError(
            f"Unable to read Parquet file: {error}"
        ) from error

    # 6. Check required columns
    actual_columns = set(schema.names)

    required_columns = set(
        REQUIRED_COLUMNS[dataset]
    )

    missing_columns = required_columns - actual_columns

    if missing_columns:

        raise FileValidationError(
            f"Missing required columns: "
            f"{sorted(missing_columns)}"
        )

    # 7. Check compatible data types
    for column, expected_type in (
        EXPECTED_COLUMN_TYPES[dataset].items()
    ):

        actual_type = schema.field(column).type

        if not is_compatible_type(
            actual_type, expected_type
        ):

            raise FileValidationError(
                f"Incompatible data type for {column}. "
                f"Expected: {expected_type}, "
                f"Actual: {actual_type}"
            )

    # 8. Check record count
    if row_count == 0:

        raise FileValidationError(
            "Parquet file contains no records."
        )

    # 9. Check that all record batches are readable
    try:

        actual_row_count = 0

        for batch in parquet_file.iter_batches(
            batch_size=65536
        ):

            actual_row_count += batch.num_rows

    except Exception as error:

        raise FileValidationError(
            f"Parquet data is unreadable: {error}"
        ) from error

    if actual_row_count != row_count:

        raise FileValidationError(
            "Record count does not match Parquet metadata."
        )

    # 10. Calculate checksum
    checksum = calculate_checksum(file_path)

    # 11. Return validation metadata
    return {
        "filename": file_path.name,
        "file_size_bytes": file_size,
        "row_count": row_count,
        "column_count": column_count,
        "checksum_sha256": checksum,
        "validation_status": "SUCCESS"
    }
    
    
    
    
def validate_file(file_path, dataset):
    
    # Convert the supplied path into a Path object.
    file_path = Path(file_path)

    # Record the beginning of file validation.
    logger.info(
        "File validation started",
        extra={
            "event": "VALIDATION_STARTED",
            "details": {
                "filename": file_path.name,
                "dataset": dataset
            }
        }
    )

    try:

        # Execute our existing validation function.
        # Store the returned metadata in a dictionary.
        validation_metadata = _validate_file(
            file_path,
            dataset
        )

        # Record successful validation and file statistics.
        logger.info(
            "File validation completed successfully",
            extra={
                "event": "VALIDATION_COMPLETED",
                "details": {
                    "filename": file_path.name,

                    "file_size_bytes": validation_metadata[
                        "file_size_bytes"
                    ],

                    "row_count": validation_metadata[
                        "row_count"
                    ],

                    "column_count": validation_metadata[
                        "column_count"
                    ],

                    "checksum_sha256": validation_metadata[
                        "checksum_sha256"
                    ],

                    "validation_status": validation_metadata[
                        "validation_status"
                    ]
                }
            }
        )

        # Return the original validation metadata
        # to the calling module.
        return validation_metadata

    except FileValidationError as error:

        # Record an expected file validation failure.
        # Only record the exception type to avoid
        # exposing potentially sensitive error contents.
        logger.error(
            "File failed validation",
            extra={
                "event": "VALIDATION_FAILED",
                "details": {
                    "filename": file_path.name,
                    "error_type": type(error).__name__
                }
            }
        )

        # Propagate the original exception.
        raise

    except Exception as error:

        # Handle unexpected failures such as
        # filesystem or operating system errors.
        logger.error(
            "Unexpected validation error",
            extra={
                "event": "VALIDATION_UNEXPECTED_ERROR",
                "details": {
                    "filename": file_path.name,
                    "error_type": type(error).__name__
                }
            }
        )

        # Propagate the original exception.
        raise