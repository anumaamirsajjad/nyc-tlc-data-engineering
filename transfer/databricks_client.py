# Establishes Databricks connectivity and handles file uploads.
import os
from pathlib import Path, PurePosixPath

from dotenv import load_dotenv
from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound

from transfer.config import (
    ENV_FILE,
    VOLUME_BASE_PATH,
    OVERWRITE_EXISTING_FILES,
)


# ----------------------------------------
# 1. Establish Databricks connection
# ----------------------------------------

def create_databricks_client():
    """Create an authenticated Databricks SDK client."""

    load_dotenv(ENV_FILE)

    host = os.getenv("DATABRICKS_HOST")
    token = os.getenv("DATABRICKS_TOKEN")

    if not host or not token:
        raise ValueError(
            "Databricks credentials are missing."
        )

    return WorkspaceClient(
        host=host,
        token=token
    )


# ----------------------------------------
# 2. Construct destination file path
# ----------------------------------------

def build_volume_path(object_key):
    """Map an S3 object key to a volume path."""

    relative_path = PurePosixPath(object_key)

    if (
        not object_key
        or relative_path.is_absolute()
        or ".." in relative_path.parts
        or "\\" in object_key
        or not relative_path.name
    ):
        raise ValueError("Invalid S3 object key.")

    return f"{VOLUME_BASE_PATH}/{relative_path}"


# ----------------------------------------
# 3. Retrieve existing file metadata
# ----------------------------------------

def get_file_metadata(client, destination_path):
    """Return metadata if a destination file exists."""

    try:
        return client.files.get_metadata(
            destination_path
        )

    except NotFound:
        return None


# ----------------------------------------
# 4. Create destination directories
# ----------------------------------------

def create_destination_directory(
    client,
    destination_path
):
    """Create the parent directory for a file."""

    parent_directory = str(
        PurePosixPath(destination_path).parent
    )

    client.files.create_directory(
        parent_directory
    )

    return parent_directory


# ----------------------------------------
# 5. Upload a local file to Databricks
# ----------------------------------------

def upload_file(client, local_file, object_key):
    """Upload an existing local file to the volume."""

    local_file = Path(local_file)

    if not local_file.is_file():
        raise FileNotFoundError(
            f"Local file not found: {local_file}"
        )

    if local_file.stat().st_size == 0:
        raise ValueError("Cannot upload an empty file.")

    destination_path = build_volume_path(
        object_key
    )

    # Prevent accidental replacement
    existing_file = get_file_metadata(
        client,
        destination_path
    )

    if existing_file is not None:
        raise FileExistsError(
            f"Destination already exists: "
            f"{destination_path}"
        )

    # Create the required directory structure
    create_destination_directory(
        client,
        destination_path
    )

    # Upload the file as a binary stream
    with local_file.open("rb") as file:

        client.files.upload(
            destination_path,
            file,
            overwrite=OVERWRITE_EXISTING_FILES
        )

    # Retrieve uploaded file metadata
    metadata = client.files.get_metadata(
        destination_path
    )

    local_size = local_file.stat().st_size
    remote_size = metadata.content_length

    # Verify that the uploaded file size matches
    if local_size != remote_size:
        raise ValueError(
            "Uploaded file size does not match "
            "the original file size."
        )

    return {
        "destination_path": destination_path,
        "file_size_bytes": remote_size,
        "upload_status": "SUCCESS"
    }