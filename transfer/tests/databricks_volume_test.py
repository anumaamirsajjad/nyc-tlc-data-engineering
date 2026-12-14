import os
import sys
from pathlib import Path

from databricks.sdk import WorkspaceClient
from dotenv import load_dotenv

# 1. Load Databricks credentials
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(env_path)

host = os.getenv("DATABRICKS_HOST")
token = os.getenv("DATABRICKS_TOKEN")

if not host or not token:
    raise ValueError("Databricks credentials are missing.")

# 2. Define the managed volume
VOLUME_NAME = "nyc_tlc.staging.source_files"

VOLUME_PATH = "/Volumes/nyc_tlc/staging/source_files/"

try:
    # 3. Initialize the Databricks SDK
    w = WorkspaceClient(host=host, token=token)

    # 4. Verify authentication
    user = w.current_user.me()

    print("Authenticated user:", user.user_name)

    # 5. Retrieve volume metadata
    volume = w.volumes.read(name=VOLUME_NAME)

    print("\nVolume found successfully!")
    print("Volume name:", volume.name)
    print("Volume type:", volume.volume_type)
    print("Volume owner:", volume.owner)

    # 6. Verify directory listing permissions
    print("\nFiles inside the volume:")

    entries = list(
        w.files.list_directory_contents(VOLUME_PATH)
    )

    if not entries:
        print("Volume is empty.")
    else:
        for entry in entries:
            print(entry.path)

    print("\nVOLUME ACCESS TEST PASSED!")

# 7. Handle unexpected connectivity and access failures.
# Broad exception handling is intentional at this diagnostic boundary.
except Exception as e:  # noqa: BLE001
    print("\nVolume access test failed.")
    print("Error type:", type(e).__name__)

    # Return a nonzero exit code to indicate failure.
    sys.exit(1)