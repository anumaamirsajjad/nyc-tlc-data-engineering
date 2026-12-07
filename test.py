import os
from dotenv import load_dotenv
from databricks.sdk import WorkspaceClient

load_dotenv()

host = os.getenv("DATABRICKS_HOST")
token = os.getenv("DATABRICKS_TOKEN")

if not host or not token:
    raise ValueError("Databricks credentials are missing.")

w = WorkspaceClient(
    host=host,
    token=token
)

user = w.current_user.me()

print("Databricks connection successful!")
print("Authenticated user:", user.user_name)

print("\nAvailable catalogs:")

for catalog in w.catalogs.list():
    print(catalog.name)