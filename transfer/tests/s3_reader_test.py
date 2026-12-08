from transfer.s3_reader import (
    build_source_key,
    download_source_file,
)

# Select January 2025
dataset = "yellow"
year = 2025
month = 1

# Generate source object key
object_key = build_source_key(
    dataset,
    year,
    month
)

print("Source object key:")
print(object_key)

# Download and verify the source file
result = download_source_file(object_key)

print("\nDOWNLOAD RESULTS")

for key, value in result.items():
    print(f"{key}: {value}")

print("\nS3 READER TEST PASSED!")