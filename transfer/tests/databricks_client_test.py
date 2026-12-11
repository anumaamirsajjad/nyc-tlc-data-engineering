from transfer.databricks_client import (
    build_volume_path,
    create_databricks_client,
    get_file_metadata,
)

# Establish authenticated connection
client = create_databricks_client()

user = client.current_user.me()

print("Authenticated user:", user.user_name)

# Use the existing January S3 object key
object_key = (
    "raw/yellow/year=2025/month=01/"
    "yellow_tripdata_2025-01.parquet"
)

# Test destination path generation
destination_path = build_volume_path(object_key)

print("\nGenerated destination path:")
print(destination_path)

# Test destination file existence
metadata = get_file_metadata(
    client,
    destination_path
)

if metadata is None:
    print("\nDestination file does not exist.")
else:
    print("\nDestination file already exists.")
    print("File size:", metadata.content_length)

print("\nDATABRICKS CLIENT TEST PASSED!")