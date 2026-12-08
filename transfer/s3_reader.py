# Retrieves source files from S3.
from pathlib import Path, PurePosixPath

# Reuse existing Phase 3 functionality
from ingestion.s3_client import (
    create_s3_client,
    build_s3_key,
    create_transfer_config,
)

from ingestion.validator import calculate_checksum
from ingestion.source import validate_parameters

from transfer.config import (
    S3_BUCKET,
    TRANSFER_DIR,
    REFERENCE_PREFIX,
)


# ----------------------------------------
# 1. Generate monthly source object key
# ----------------------------------------

def build_source_key(dataset, year, month):
    """Generate the S3 key for a monthly taxi file."""

    validate_parameters(dataset, year, month)

    return build_s3_key(dataset, year, month)


# ----------------------------------------
# 2. Generate reference data object key
# ----------------------------------------

def build_reference_key():
    """Return the Taxi Zone reference object key."""

    return f"{REFERENCE_PREFIX}/taxi_zone_lookup.csv"


# ----------------------------------------
# 3. Retrieve S3 object metadata
# ----------------------------------------

def get_source_metadata(client, object_key):
    """Retrieve metadata before downloading a file."""

    response = client.head_object(
        Bucket=S3_BUCKET,
        Key=object_key
    )

    checksum = response.get(
        "Metadata", {}
    ).get("checksum-sha256")

    if not checksum:
        raise ValueError(
            "Source object has no SHA-256 checksum."
        )

    if response["ContentLength"] <= 0:
        raise ValueError("Source object is empty.")

    return {
        "bucket": S3_BUCKET,
        "object_key": object_key,
        "file_size_bytes": response["ContentLength"],
        "checksum_sha256": checksum,
        "etag": response.get("ETag", "").strip('"'),
        "version_id": response.get("VersionId")
    }


# ----------------------------------------
# 4. Download and verify an S3 file
# ----------------------------------------

def download_source_file(object_key):
    """Download an S3 object and verify its integrity."""

    # Validate the relative object path
    relative_path = PurePosixPath(object_key)

    if (
        not object_key
        or relative_path.is_absolute()
        or ".." in relative_path.parts
        or "\\" in object_key
        or not relative_path.name
    ):
        raise ValueError("Invalid S3 object key.")

    # Establish AWS connection
    client = create_s3_client()

    # Retrieve expected source metadata
    metadata = get_source_metadata(
        client,
        object_key
    )

    # Preserve the original S3 folder structure
    local_path = TRANSFER_DIR.joinpath(
        *relative_path.parts
    )

    local_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Use a temporary file during download
    temporary_path = local_path.with_suffix(
        local_path.suffix + ".part"
    )

    try:

        print(f"Downloading: {object_key}")

        # Download the exact S3 version inspected above
        extra_args = {}

        if metadata["version_id"]:
            extra_args["VersionId"] = (
                metadata["version_id"]
            )

        client.download_file(
            Bucket=S3_BUCKET,
            Key=object_key,
            Filename=str(temporary_path),
            ExtraArgs=extra_args,
            Config=create_transfer_config()
        )

        # Verify downloaded file size
        actual_size = temporary_path.stat().st_size

        if actual_size != metadata["file_size_bytes"]:
            raise ValueError(
                "Downloaded file size mismatch."
            )

        # Calculate SHA-256 from downloaded bytes
        actual_checksum = calculate_checksum(
            temporary_path
        )

        if actual_checksum != metadata["checksum_sha256"]:
            raise ValueError(
                "Downloaded file checksum mismatch."
            )

        # Publish the verified local file
        temporary_path.replace(local_path)

        print("File downloaded successfully.")
        print("File size verification: PASSED")
        print("SHA-256 verification: PASSED")

        return {
            **metadata,
            "local_path": str(local_path),
            "download_status": "SUCCESS"
        }

    except Exception:

        # Remove incomplete or invalid temporary files
        temporary_path.unlink(missing_ok=True)

        raise
    
    