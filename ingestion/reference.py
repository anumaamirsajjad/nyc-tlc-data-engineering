import json
import logging
import sys

import pandas as pd
import requests

from ingestion.config import (
    CONNECT_TIMEOUT,
    DOWNLOAD_DIR,
    MANIFEST_PREFIX,
    READ_TIMEOUT,
    REFERENCE_PREFIX,
    S3_BUCKET,
    TAXI_ZONE_URL,
)
from ingestion.idempotency import get_existing_object
from ingestion.logger import configure_logging
from ingestion.manifest import generate_run_id, get_utc_timestamp
from ingestion.retry import execute_with_retry
from ingestion.s3_client import create_s3_client
from ingestion.validator import calculate_checksum

logger = logging.getLogger("ingestion.reference")

FILENAME = "taxi_zone_lookup.csv"

REQUIRED_COLUMNS = {
    "LocationID",
    "Borough",
    "Zone",
    "service_zone"
}


# ==========================================
# 1. DOWNLOAD REFERENCE FILE
# ==========================================

def download_reference():

    DOWNLOAD_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    file_path = DOWNLOAD_DIR / FILENAME

    # Download using configured timeouts.
    response = requests.get(
        TAXI_ZONE_URL,
        timeout=(CONNECT_TIMEOUT, READ_TIMEOUT)
    )

    # Raise an exception for unsuccessful HTTP responses.
    response.raise_for_status()

    # Save the original CSV without transformations.
    file_path.write_bytes(response.content)

    return file_path


# ==========================================
# 2. VALIDATE REFERENCE FILE
# ==========================================

def validate_reference(file_path):

    # Check whether the file exists.
    if not file_path.is_file():

        raise ValueError("Reference file is missing.")

    # Reject empty files.
    if file_path.stat().st_size == 0:

        raise ValueError("Reference file is empty.")

    # Read the CSV using Pandas.
    df = pd.read_csv(file_path)

    # Reject files containing no records.
    if df.empty:

        raise ValueError("Reference file has no records.")

    # Verify required columns.
    missing_columns = (
        REQUIRED_COLUMNS - set(df.columns)
    )

    if missing_columns:

        raise ValueError(
            f"Missing columns: {missing_columns}"
        )

    # Convert LocationID to numeric for validation.
    location_ids = pd.to_numeric(
        df["LocationID"],
        errors="coerce"
    )

    # Reject missing or non-numeric IDs.
    if location_ids.isna().any():

        raise ValueError("Invalid LocationID values.")

    # IDs must be positive whole numbers.
    if (
        (location_ids <= 0).any()
        or (location_ids % 1 != 0).any()
    ):

        raise ValueError("LocationID must be a positive integer.")

    # LocationID must uniquely identify each zone.
    if location_ids.duplicated().any():

        raise ValueError("Duplicate LocationID values.")

    return {
        "file_size_bytes": file_path.stat().st_size,
        "row_count": len(df),
        "column_count": len(df.columns),
        "checksum_sha256": calculate_checksum(file_path)
    }


# ==========================================
# 3. MAIN REFERENCE INGESTION
# ==========================================

def main():

    configure_logging()

    run_id = generate_run_id()

    started_at = get_utc_timestamp()

    object_key = f"{REFERENCE_PREFIX}/{FILENAME}"

    metadata = {}

    remote_object = None

    status = "FAILED"

    error_message = None

    try:

        # Download using our existing retry mechanism.
        file_path = execute_with_retry(
            download_reference
        )

        # Validate the downloaded CSV.
        metadata = validate_reference(file_path)

        logger.info(
            "Reference file validated",
            extra={
                "event": "REFERENCE_VALIDATED",
                "details": {
                    "run_id": run_id,
                    **metadata
                }
            }
        )

        # Reuse our existing authenticated S3 client.
        s3 = create_s3_client()

        # Check whether the reference file already exists.
        existing = get_existing_object(
            s3,
            object_key
        )

        if existing is not None:

            remote_checksum = existing.get(
                "Metadata", {}
            ).get("checksum-sha256")

            # Skip identical files.
            if (
                remote_checksum
                == metadata["checksum_sha256"]
                and existing["ContentLength"]
                == metadata["file_size_bytes"]
            ):

                status = "SKIPPED"

                remote_object = existing

            else:

                # Do not silently overwrite reference data.
                raise ValueError(
                    "Existing reference file differs. "
                    "Manual review required."
                )

        else:

            # Upload the validated reference CSV.
            s3.upload_file(
                Filename=str(file_path),
                Bucket=S3_BUCKET,
                Key=object_key,
                ExtraArgs={
                    "ContentType": "text/csv",
                    "Metadata": {
                        "dataset": "taxi_zones",
                        "checksum-sha256": metadata[
                            "checksum_sha256"
                        ]
                    }
                }
            )

            # Verify the uploaded object's metadata.
            remote_object = s3.head_object(
                Bucket=S3_BUCKET,
                Key=object_key
            )

            if (
                remote_object["ContentLength"]
                != metadata["file_size_bytes"]
            ):

                raise RuntimeError(
                    "Reference file size mismatch."
                )

            if (
                remote_object.get(
                    "Metadata", {}
                ).get("checksum-sha256")
                != metadata["checksum_sha256"]
            ):

                raise RuntimeError(
                    "Reference checksum metadata mismatch."
                )

            status = "SUCCESS"

    # Capture unexpected ingestion failures so that
    # a failure manifest can still be generated.
    except Exception as error:  # noqa: BLE001

        error_message = type(error).__name__

        logger.error(
            "Reference ingestion failed",
            extra={
                "event": "REFERENCE_FAILED",
                "details": {
                    "run_id": run_id,
                    "error_type": error_message
                }
            }
        )

    # ======================================
    # 4. CREATE REFERENCE MANIFEST
    # ======================================

    remote_object = remote_object or {}

    manifest = {
        "run_id": run_id,
        "dataset": "taxi_zones",
        "source_period": None,
        "source_url": TAXI_ZONE_URL,
        "filename": FILENAME,
        "s3_bucket": S3_BUCKET,
        "s3_object_key": (
            object_key
            if status in ("SUCCESS", "SKIPPED")
            else None
        ),
        "target_object_key": object_key,
        **metadata,
        "etag": remote_object.get("ETag"),
        "version_id": remote_object.get("VersionId"),
        "started_at": started_at,
        "completed_at": get_utc_timestamp(),
        "status": status,
        "error_message": error_message
    }

    manifest_key = (
        f"{MANIFEST_PREFIX}/taxi_zones/"
        f"run_{run_id}.json"
    )

    # Save the audit record to S3.
    try:

        s3 = create_s3_client()

        s3.put_object(
            Bucket=S3_BUCKET,
            Key=manifest_key,
            Body=json.dumps(
                manifest,
                indent=4
            ).encode("utf-8"),
            ContentType="application/json",
            IfNoneMatch="*"
        )

    # Capture manifest persistence failures and return
    # a nonzero exit code when auditing cannot be confirmed.
    except Exception as error:  # noqa: BLE001

        logger.error(
            "Reference manifest could not be saved",
            extra={
                "event": "REFERENCE_MANIFEST_FAILED",
                "details": {
                    "run_id": run_id,
                    "error_type": type(error).__name__
                }
            }
        )

        return 1

    logger.info(
        "Reference ingestion finished",
        extra={
            "event": "REFERENCE_COMPLETED",
            "details": manifest
        }
    )

    return 0 if status in ("SUCCESS", "SKIPPED") else 1


if __name__ == "__main__":

    sys.exit(main())