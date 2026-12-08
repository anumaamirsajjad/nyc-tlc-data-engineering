# ==========================================
# IMPORTS
# ==========================================

# Converts Python dictionaries into JSON.
import json

# Generates unique execution identifiers.
import uuid

# Generates structured application logs.
import logging

# Handles UTC timestamps and duration calculations.
from datetime import datetime, timezone

# Import centralized configuration variables.
from ingestion.config import (
    S3_BUCKET,
    MANIFEST_PREFIX,
    MANIFEST_FORMAT,
    INGESTION_STATUSES
)

# Import source-related helper functions.
from ingestion.source import (
    build_filename,
    build_source_url
)

# Import the authenticated S3 client.
from ingestion.s3_client import create_s3_client

# Create a child logger named ingestion.manifest.
logger = logging.getLogger(__name__)

# Used for flushing file contents to disk.
import os

# Import the local fallback directory.
from ingestion.config import LOCAL_MANIFEST_DIR
# ==========================================
# 1. GENERATE A UNIQUE RUN ID
# ==========================================

def generate_run_id():

    # uuid4() generates a random unique identifier.
    # str() converts the UUID object into a string.
    return str(uuid.uuid4())


# ==========================================
# 2. GENERATE UTC TIMESTAMP
# ==========================================

def get_utc_timestamp():

    # Retrieve the current time in UTC.
    # isoformat() converts it into a standardized string.
    return datetime.now(timezone.utc).isoformat()


# ==========================================
# 3. CREATE INGESTION MANIFEST
# ==========================================

def create_manifest(
    run_id,
    dataset,
    year,
    month,
    started_at,
    status,
    validation_metadata=None,
    upload_metadata=None,
    error_message=None
):

    # Verify that the supplied status is supported.
    if status not in INGESTION_STATUSES:

        raise ValueError(
            f"Invalid ingestion status: {status}"
        )

    # Replace missing metadata with empty dictionaries.
    # This allows safe access using .get().
    validation_metadata = validation_metadata or {}
    upload_metadata = upload_metadata or {}

    # Additional checks for successful ingestion.
    if status == "SUCCESS":

        # The source file must pass validation.
        if validation_metadata.get(
            "validation_status"
        ) != "SUCCESS":

            raise ValueError(
                "Successful manifest requires validation."
            )

        # The S3 upload must be successfully verified.
        if upload_metadata.get(
        "upload_status"
    ) not in ("SUCCESS", "EXISTING_VERIFIED"):
            raise ValueError(
                "Successful manifest requires verified upload."
            )

    # Record the ingestion completion timestamp.
    completed_at = get_utc_timestamp()

    # Convert timestamp strings into datetime objects.
    start_time = datetime.fromisoformat(started_at)
    end_time = datetime.fromisoformat(completed_at)

    # Calculate execution duration in seconds.
    duration_seconds = round(
        (end_time - start_time).total_seconds(),
        3
    )

    # Construct the ingestion audit dictionary.
    manifest = {

        # Unique execution identifier.
        "run_id": run_id,

        # Dataset being processed.
        "dataset": dataset,

        # Format the source period as YYYY-MM.
        "source_period": f"{year}-{month:02d}",

        # Original source download URL.
        "source_url": build_source_url(
            dataset,
            year,
            month
        ),

        # Expected source filename.
        "filename": build_filename(
            dataset,
            year,
            month
        ),

        # Destination S3 bucket.
        "s3_bucket": S3_BUCKET,

        # Object path inside S3.
        "s3_object_key": upload_metadata.get(
            "object_key"
        ),

        # Complete S3 object URI.
        "s3_uri": upload_metadata.get(
            "s3_uri"
        ),

        # Validated file size in bytes.
        "file_size_bytes": validation_metadata.get(
            "file_size_bytes"
        ),

        # Total number of source records.
        "row_count": validation_metadata.get(
            "row_count"
        ),

        # Total number of source columns.
        "column_count": validation_metadata.get(
            "column_count"
        ),

        # SHA-256 checksum calculated during validation.
        "checksum_sha256": validation_metadata.get(
            "checksum_sha256"
        ),

        # S3 entity tag.
        "etag": upload_metadata.get("etag"),

        # Specific S3 object version.
        "version_id": upload_metadata.get(
            "version_id"
        ),

        # Execution start and completion timestamps.
        "started_at": started_at,
        "completed_at": completed_at,

        # Total execution duration.
        "duration_seconds": duration_seconds,

        # Final ingestion outcome.
        "status": status,

        # Optional failure description.
        "error_message": error_message
    }

    # Record manifest creation in structured logs.
    logger.info(
        "Ingestion manifest created",
        extra={
            "event": "MANIFEST_CREATED",
            "details": {
                "run_id": run_id,
                "dataset": dataset,
                "source_period": f"{year}-{month:02d}",
                "ingestion_status": status,
                "duration_seconds": duration_seconds
            }
        }
    )

    # Return the manifest dictionary.
    # This function does not upload anything to S3.
    return manifest


# ==========================================
# 4. BUILD MANIFEST S3 OBJECT KEY
# ==========================================

def build_manifest_key(
    dataset,
    year,
    month,
    run_id
):

    # Validate the dataset and source period using
    # the existing source filename function.
    build_filename(dataset, year, month)

    # Generate a unique S3 path for this manifest.
    manifest_key = (
        f"{MANIFEST_PREFIX}/{dataset}/"
        f"year={year}/"
        f"month={month:02d}/"
        f"run_{run_id}.{MANIFEST_FORMAT}"
    )

    # Return the generated S3 object key.
    return manifest_key


# ==========================================
# 5. SAVE MANIFEST TO S3
# ==========================================

def save_manifest(manifest):

    # Retrieve the dataset from the manifest.
    dataset = manifest["dataset"]

    # Split the source period into year and month.
    # map(int, ...) converts both values into integers.
    year, month = map(
        int,
        manifest["source_period"].split("-")
    )

    # Retrieve the unique execution identifier.
    run_id = manifest["run_id"]

    # Generate the destination S3 object key.
    manifest_key = build_manifest_key(
        dataset,
        year,
        month,
        run_id
    )

    # Convert the dictionary into formatted JSON.
    manifest_json = json.dumps(
        manifest,
        indent=4
    )

    # Record the beginning of manifest persistence.
    logger.info(
        "Saving ingestion manifest to S3",
        extra={
            "event": "MANIFEST_SAVE_STARTED",
            "details": {
                "bucket": S3_BUCKET,
                "manifest_key": manifest_key,
                "ingestion_status": manifest["status"]
            }
        }
    )

    try:

        # Initialize the authenticated S3 client.
        s3 = create_s3_client()

        # Upload the JSON manifest directly to S3.
        s3.put_object(
            Bucket=S3_BUCKET,
            Key=manifest_key,

            # Convert the JSON string into bytes.
            Body=manifest_json.encode("utf-8"),

            # Identify the uploaded file as JSON.
            ContentType="application/json",

            # Prevent overwriting an existing manifest.
            IfNoneMatch="*"
        )

        # Construct the complete manifest S3 URI.
        manifest_uri = (
            f"s3://{S3_BUCKET}/{manifest_key}"
        )

        # Record successful manifest persistence.
        logger.info(
            "Ingestion manifest saved successfully",
            extra={
                "event": "MANIFEST_SAVED",
                "details": {
                    "manifest_uri": manifest_uri,
                    "ingestion_status": manifest["status"]
                }
            }
        )

        # Return the saved manifest location.
        return manifest_uri

    except Exception as error:

        # Record the manifest persistence failure.
        logger.error(
            "Failed to save ingestion manifest",
            extra={
                "event": "MANIFEST_SAVE_FAILED",
                "details": {
                    "manifest_key": manifest_key,
                    "error_type": type(error).__name__
                }
            }
        )

        # Propagate the original exception.
        raise
    
    
# ==========================================
# 6. SAVE MANIFEST LOCALLY AS A FALLBACK
# ==========================================

def save_manifest_locally(manifest):

    # Extract the dataset and source period.
    dataset = manifest["dataset"]

    year, month = map(
        int,
        manifest["source_period"].split("-")
    )

    # Extract the unique execution identifier.
    run_id = manifest["run_id"]


    # ======================================
    # BUILD LOCAL DIRECTORY
    # ======================================

    # Organize local manifests using the same
    # partition structure as our S3 manifests.

    manifest_directory = (
        LOCAL_MANIFEST_DIR
        / dataset
        / f"year={year}"
        / f"month={month:02d}"
    )

    # Create the directory and missing parents.
    manifest_directory.mkdir(
        parents=True,
        exist_ok=True
    )


    # ======================================
    # BUILD FILE PATHS
    # ======================================

    # Final destination of the JSON manifest.
    manifest_path = (
        manifest_directory
        / f"run_{run_id}.{MANIFEST_FORMAT}"
    )

    # Temporary path used during file writing.
    temp_path = manifest_path.with_suffix(
        ".json.part"
    )


    # ======================================
    # RECORD FALLBACK START
    # ======================================

    logger.warning(
        "Saving ingestion manifest locally",
        extra={
            "event": "LOCAL_MANIFEST_SAVE_STARTED",
            "details": {
                "run_id": run_id,
                "manifest_path": str(manifest_path),
                "ingestion_status": manifest["status"]
            }
        }
    )


    try:

        # ==================================
        # WRITE MANIFEST TO TEMPORARY FILE
        # ==================================

        with open(
            temp_path,
            "w",
            encoding="utf-8"
        ) as file:

            # Convert the dictionary into JSON
            # and write it directly to the file.

            json.dump(
                manifest,
                file,
                indent=4,
                ensure_ascii=False
            )

            # Flush Python's internal write buffer.
            file.flush()

            # Request that the operating system
            # flush the file contents to storage.
            os.fsync(file.fileno())


        # ==================================
        # FINALIZE THE MANIFEST FILE
        # ==================================

        # Replace the final path only after
        # writing has completed successfully.

        temp_path.replace(manifest_path)


        # ==================================
        # RECORD SUCCESSFUL LOCAL SAVE
        # ==================================

        logger.info(
            "Ingestion manifest preserved locally",
            extra={
                "event": "LOCAL_MANIFEST_SAVED",
                "details": {
                    "run_id": run_id,
                    "manifest_path": str(manifest_path),
                    "ingestion_status": manifest["status"]
                }
            }
        )

        # Return the saved local file path.
        return manifest_path


    except Exception as error:

        # Attempt to remove any incomplete file.
        # A cleanup failure must not hide the
        # original manifest persistence error.

        try:

            temp_path.unlink(missing_ok=True)

        except OSError as cleanup_error:

            logger.warning(
                "Temporary manifest cleanup failed",
                extra={
                    "event": "LOCAL_MANIFEST_CLEANUP_FAILED",
                    "details": {
                        "error_type": type(
                            cleanup_error
                        ).__name__
                    }
                }
            )

        # Record the original persistence failure.
        logger.error(
            "Local manifest persistence failed",
            extra={
                "event": "LOCAL_MANIFEST_SAVE_FAILED",
                "details": {
                    "run_id": run_id,
                    "error_type": type(error).__name__
                }
            }
        )

        # Propagate the original exception.
        raise