# Coordinates the complete transfer process.
import argparse
import hashlib
import sys
from pathlib import Path

from transfer.config import (
    CHUNK_SIZE,
    SUPPORTED_DATASETS,
)
from transfer.databricks_client import (
    build_volume_path,
    create_databricks_client,
    get_file_metadata,
    upload_file,
)
from transfer.s3_reader import (
    build_reference_key,
    build_source_key,
    download_source_file,
)

# ----------------------------------------
# 1. Accept command-line parameters
# ----------------------------------------

def parse_arguments():

    parser = argparse.ArgumentParser(
        description="Transfer S3 files to Databricks."
    )

    parser.add_argument(
        "--dataset",
        required=True,
        choices=[*SUPPORTED_DATASETS, "taxi_zones"]
    )

    parser.add_argument(
        "--year",
        type=int
    )

    parser.add_argument(
        "--month",
        type=int,
        choices=range(1, 13)
    )

    args = parser.parse_args()

    # Monthly datasets require year and month
    if args.dataset != "taxi_zones":

        if args.year is None or args.month is None:
            parser.error(
                "Year and month are required "
                "for monthly taxi datasets."
            )

    # Reference data does not require a period
    else:

        if args.year is not None or args.month is not None:
            parser.error(
                "Taxi zone reference data does not "
                "require year or month."
            )

    return args


# ----------------------------------------
# 2. Calculate destination checksum
# ----------------------------------------

def calculate_destination_checksum(
    client,
    destination_path
):

    sha256 = hashlib.sha256()

    # Download destination file as a stream
    response = client.files.download(
        destination_path
    )

    stream = response.contents

    try:

        while True:

            chunk = stream.read(CHUNK_SIZE)

            if not chunk:
                break

            sha256.update(chunk)

    finally:

        stream.close()

    return sha256.hexdigest()


# ----------------------------------------
# 3. Verify destination file integrity
# ----------------------------------------

def verify_destination(
    client,
    destination_path,
    source_metadata
):

    metadata = get_file_metadata(
        client,
        destination_path
    )

    if metadata is None:
        raise FileNotFoundError(
            "Destination file was not found."
        )

    # Compare file sizes
    if (
        metadata.content_length
        != source_metadata["file_size_bytes"]
    ):
        raise ValueError(
            "Destination file size mismatch."
        )

    # Calculate checksum from destination bytes
    destination_checksum = (
        calculate_destination_checksum(
            client,
            destination_path
        )
    )

    # Compare source and destination checksums
    if (
        destination_checksum
        != source_metadata["checksum_sha256"]
    ):
        raise ValueError(
            "Destination SHA-256 mismatch."
        )

    print("Destination size verification: PASSED")
    print("Destination SHA-256 verification: PASSED")

    return destination_checksum


# ----------------------------------------
# 4. Main transfer orchestration
# ----------------------------------------

def main():

    args = parse_arguments()

    local_path = None

    stage = "INITIALIZATION"

    try:

        print("\nStarting S3-to-Databricks transfer")
        print("Dataset:", args.dataset)

        # Generate the source object key
        stage = "SOURCE_KEY_GENERATION"

        if args.dataset == "taxi_zones":

            object_key = build_reference_key()

        else:

            object_key = build_source_key(
                args.dataset,
                args.year,
                args.month
            )

        print("Source object:", object_key)

        # Initialize Databricks connection
        stage = "DATABRICKS_CONNECTION"

        client = create_databricks_client()

        user = client.current_user.me()

        print("Authenticated user:", user.user_name)

        # Generate the destination path
        destination_path = build_volume_path(
            object_key
        )

        print("Destination:", destination_path)

        # Download and verify the S3 source
        stage = "S3_DOWNLOAD"

        source_metadata = download_source_file(
            object_key
        )

        local_path = Path(
            source_metadata["local_path"]
        )

        # Check whether destination already exists
        stage = "DUPLICATE_CHECK"

        existing_file = get_file_metadata(
            client,
            destination_path
        )

        if existing_file is not None:

            print("\nDestination already exists.")

            # Never overwrite an existing file.
            # Verify whether it is identical instead.

            stage = "EXISTING_FILE_VERIFICATION"

            verify_destination(
                client,
                destination_path,
                source_metadata
            )

            status = "SKIPPED"

            print("Identical file already exists.")
            print("Duplicate transfer prevented.")

        else:

            # Upload the verified local source file
            stage = "DATABRICKS_UPLOAD"

            upload_file(
                client,
                local_path,
                object_key
            )

            # Independently verify uploaded contents
            stage = "DESTINATION_VERIFICATION"

            verify_destination(
                client,
                destination_path,
                source_metadata
            )

            status = "SUCCESS"

        # Print transfer results
        stage = "COMPLETED"

        print("\nTRANSFER SUMMARY")
        print("------------------------------")
        print("Dataset:", args.dataset)
        print("Source bucket:", source_metadata["bucket"])
        print("Source key:", object_key)
        print("Source version:", source_metadata["version_id"])
        print("Destination:", destination_path)
        print("File size:", source_metadata["file_size_bytes"])
        print("SHA-256:", source_metadata["checksum_sha256"])
        print("Status:", status)
        print("------------------------------")

        return 0

    # Catch unexpected failures at the application boundary.
    # Report the failed stage and return a nonzero exit code.
    except Exception as error:  # noqa: BLE001

        print("\nTRANSFER FAILED")
        print("Failed stage:", stage)
        print("Error type:", type(error).__name__)

        return 1

    finally:

        # Remove the temporary local transfer copy.
        # The original S3 object remains untouched.

        if local_path is not None:

            try:

                local_path.unlink(missing_ok=True)

                print("Temporary local file removed.")

            except OSError as error:

                print(
                    "WARNING: Temporary file cleanup failed:",
                    type(error).__name__
                )


# ----------------------------------------
# 5. Application entry point
# ----------------------------------------

if __name__ == "__main__":

    sys.exit(main())