from pathlib import Path
from ingestion.config import QUARANTINE_PREFIX
import logging
from ingestion.source import validate_parameters

import boto3

from botocore.config import Config
from boto3.s3.transfer import TransferConfig

from ingestion.config import (
    AWS_REGION,
    AWS_PROFILE,
    S3_BUCKET,
    RAW_PREFIX,
    CONNECT_TIMEOUT,
    READ_TIMEOUT,
    MAX_RETRIES,
    MULTIPART_THRESHOLD,
    MULTIPART_CHUNK_SIZE,
    MAX_CONCURRENCY
)

from ingestion.source import build_filename
from ingestion.validator import calculate_checksum


# Create a child logger named ingestion.s3_client.
logger = logging.getLogger(__name__)


def create_s3_client():
    
    session = boto3.Session(
        profile_name=AWS_PROFILE,
        region_name=AWS_REGION
    )

    client_config = Config(
        connect_timeout=CONNECT_TIMEOUT,
        read_timeout=READ_TIMEOUT,
        retries={
            "total_max_attempts": MAX_RETRIES + 1,
            "mode": "standard"
        }
    )

    s3 = session.client(
        "s3",
        config=client_config
    )

    return s3



def build_s3_key(dataset, year, month):
    
    filename = build_filename(
        dataset, year, month
    )

    object_key = (
        f"{RAW_PREFIX}/{dataset}/"
        f"year={year}/"
        f"month={month:02d}/"
        f"{filename}"
    )

    return object_key



def create_transfer_config():
    
    transfer_config = TransferConfig(
        multipart_threshold=MULTIPART_THRESHOLD,
        multipart_chunksize=MULTIPART_CHUNK_SIZE,
        max_concurrency=MAX_CONCURRENCY,
        use_threads=True
    )

    return transfer_config


def _upload_file(
    file_path,
    dataset,
    year,
    month,
    validation_metadata
):

    file_path = Path(file_path)

    # 1. Confirm successful validation
    if validation_metadata.get(
        "validation_status"
    ) != "SUCCESS":

        raise ValueError(
            "File must pass validation before upload."
        )

    # 2. Confirm file exists
    if not file_path.is_file():

        raise FileNotFoundError(
            f"File not found: {file_path}"
        )

    # 3. Confirm correct filename
    expected_filename = build_filename(
        dataset, year, month
    )

    if file_path.name != expected_filename:

        raise ValueError(
            "Filename does not match source period."
        )

    # 4. Confirm file has not changed
    local_size = file_path.stat().st_size

    if local_size != validation_metadata["file_size_bytes"]:

        raise ValueError(
            "File size changed after validation."
        )

    local_checksum = calculate_checksum(file_path)

    if local_checksum != validation_metadata["checksum_sha256"]:

        raise ValueError(
            "File contents changed after validation."
        )

    # 5. Generate S3 object key
    object_key = build_s3_key(
        dataset, year, month
    )

    # 6. Initialize S3 client
    s3 = create_s3_client()

    # 7. Configure transfer
    transfer_config = create_transfer_config()

    # 8. Upload file
    # Record the beginning of the S3 upload.
    logger.info(
        "S3 upload started",
        extra={
            "event": "UPLOAD_STARTED",
            "details": {
                "filename": file_path.name,
                "bucket": S3_BUCKET,
                "object_key": object_key,
                "file_size_bytes": local_size,

                # Determine whether the file meets
                # our configured multipart threshold.
                "multipart_enabled": (
                    local_size >= MULTIPART_THRESHOLD
                )
            }
        }
    )

    s3.upload_file(
        Filename=str(file_path),
        Bucket=S3_BUCKET,
        Key=object_key,
        ExtraArgs={
            "ContentType": "application/octet-stream",
            "Metadata": {
                "dataset": dataset,
                "source-year": str(year),
                "source-month": f"{month:02d}",
                "checksum-sha256": local_checksum
            }
        },
        Config=transfer_config
    )


        # The upload operation has returned successfully.
    # We now need to verify the uploaded object.
    logger.info(
        "Verifying uploaded S3 object",
        extra={
            "event": "UPLOAD_VERIFICATION_STARTED",
            "details": {
                "bucket": S3_BUCKET,
                "object_key": object_key
            }
        }
    )

    # 9. Retrieve uploaded object metadata
    response = s3.head_object(
        Bucket=S3_BUCKET,
        Key=object_key
    )

    # 10. Verify uploaded object size
    if response["ContentLength"] != local_size:

        raise RuntimeError(
            "S3 object size does not match local file."
        )

    # 11. Verify stored checksum metadata
    remote_checksum = response.get(
        "Metadata", {}
    ).get("checksum-sha256")

    if remote_checksum != local_checksum:

        raise RuntimeError(
            "S3 checksum metadata does not match."
        )

    s3_uri = f"s3://{S3_BUCKET}/{object_key}"

        # Record successful upload and verification.
    logger.info(
        "S3 upload completed and verified",
        extra={
            "event": "UPLOAD_COMPLETED",
            "details": {
                "filename": file_path.name,
                "s3_uri": s3_uri,

                # Size of the uploaded S3 object.
                "file_size_bytes": response[
                    "ContentLength"
                ],

                # SHA-256 checksum stored in S3 metadata.
                "checksum_sha256": remote_checksum,

                # Remove surrounding quotation marks
                # from the returned ETag.
                "etag": response["ETag"].strip('"'),

                # Retrieve the S3 object version ID.
                "version_id": response.get(
                    "VersionId"
                )
            }
        }
    )

    # 12. Return upload metadata
    return {
        "bucket": S3_BUCKET,
        "object_key": object_key,
        "s3_uri": s3_uri,
        "file_size_bytes": response["ContentLength"],
        "checksum_sha256": remote_checksum,
        "etag": response["ETag"].strip('"'),
        "version_id": response.get("VersionId"),
        "upload_status": "SUCCESS"
    }
    
    
    
def _quarantine_file(
    file_path,
    dataset,
    year,
    month,
    run_id
):

    validate_parameters(
        dataset,
        year,
        month
    )

    file_path = Path(file_path)

    if not file_path.is_file():

        raise FileNotFoundError(
            f"File not found: {file_path}"
        )

    object_key = (
        f"{QUARANTINE_PREFIX}/{dataset}/"
        f"year={year}/"
        f"month={month:02d}/"
        f"run_id={run_id}/"
        f"{file_path.name}"
    )

    s3 = create_s3_client()


            # Record the beginning of the quarantine operation.
    logger.warning(
        "Moving invalid file into quarantine",
        extra={
            "event": "QUARANTINE_STARTED",
            "details": {
                "filename": file_path.name,
                "bucket": S3_BUCKET,
                "quarantine_key": object_key,
                "file_size_bytes": file_path.stat().st_size
            }
        }
    )
    s3.upload_file(
        Filename=str(file_path),
        Bucket=S3_BUCKET,
        Key=object_key,
        Config=create_transfer_config(),
        ExtraArgs={
            "ContentType": "application/octet-stream",
            "Metadata": {
                "dataset": dataset,
                "source-year": str(year),
                "source-month": f"{month:02d}",
                "run-id": run_id
            }
        }
    )

    response = s3.head_object(
        Bucket=S3_BUCKET,
        Key=object_key
    )

    if response["ContentLength"] != file_path.stat().st_size:

        raise RuntimeError(
            "Quarantine upload size mismatch."
        )

    quarantine_uri = (
        f"s3://{S3_BUCKET}/{object_key}"
    )

        # Record successful quarantine and verification.
    logger.info(
        "File successfully quarantined",
        extra={
            "event": "QUARANTINE_COMPLETED",
            "details": {
                "filename": file_path.name,
                "quarantine_uri": quarantine_uri,
                "file_size_bytes": response[
                    "ContentLength"
                ]
            }
        }
    )

    return {
        "quarantine_uri": quarantine_uri,
        "quarantine_key": object_key,
        "quarantine_status": "SUCCESS"
    }
    
    
    
def upload_file(
    file_path,
    dataset,
    year,
    month,
    validation_metadata
):

    try:

        # Execute the original upload function.
        return _upload_file(
            file_path,
            dataset,
            year,
            month,
            validation_metadata
        )

    except Exception as error:

        # Record the failure without exposing
        # the complete raw exception message.
        logger.error(
            "S3 upload or verification failed",
            extra={
                "event": "UPLOAD_FAILED",
                "details": {
                    "filename": Path(file_path).name,
                    "error_type": type(error).__name__
                }
            }
        )

        # Propagate the original exception
        # to the calling application.
        raise
    
    
    
def quarantine_file(
    file_path,
    dataset,
    year,
    month,
    run_id
):

    try:

        # Execute the original quarantine operation.
        return _quarantine_file(
            file_path,
            dataset,
            year,
            month,
            run_id
        )

    except Exception as error:

        # Record failure of the quarantine mechanism.
        logger.error(
            "File quarantine failed",
            extra={
                "event": "QUARANTINE_FAILED",
                "details": {
                    "filename": Path(file_path).name,
                    "error_type": type(error).__name__
                }
            }
        )

        # Notify the calling application of the failure.
        raise