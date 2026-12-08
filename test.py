import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from databricks.sdk import WorkspaceClient

# 1. Load credentials from the project's .env file
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(env_path)

# 2. Retrieve Databricks credentials
host = os.getenv("DATABRICKS_HOST")
token = os.getenv("DATABRICKS_TOKEN")

# 3. Validate that credentials are available
if not host or not token:
    print("ERROR: Databricks credentials are missing.")
    sys.exit(1)

print("Environment variables loaded successfully.")

try:
    # 4. Initialize the Databricks SDK client
    w = WorkspaceClient(
        host=host,
        token=token
    )

    print("Databricks SDK client initialized.")

    # 5. Verify authentication
    user = w.current_user.me()

    print("Databricks connection successful!")
    print("Authenticated user:", user.user_name)

    # 6. Verify Unity Catalog access
    print("\nAvailable catalogs:")

    for catalog in w.catalogs.list():
        print("-", catalog.name)

    print("\nALL CONNECTION TESTS PASSED!")

except Exception as e:
    print("\nDatabricks connection test failed.")
    print("Error type:", type(e).__name__)
    print("Error details:", str(e))
    sys.exit(1)