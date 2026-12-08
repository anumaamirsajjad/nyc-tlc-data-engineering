
import boto3

# Create an AWS session using our role-based profile
session = boto3.Session(
    profile_name="nyc-tlc-ingestion",
    region_name="ap-southeast-2"
)

# Create an STS-security token service client for temp credentials
sts = session.client("sts")

# Verify the current AWS identity
identity = sts.get_caller_identity()

print("Authenticated identity:")
print(identity["Arn"])

# Create an S3 client
s3 = session.client("s3")

# List objects within the approved prefix
response = s3.list_objects_v2(
    Bucket="nyc-tlc-data-dev-4827",
    Prefix="manifests/_access_test/"
)

print("\nAvailable objects:")

for obj in response.get("Contents", []):
    print(obj["Key"])

print("\nAWS connection successful!")
