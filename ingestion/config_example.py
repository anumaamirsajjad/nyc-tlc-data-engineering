from pathlib import Path

# 1. Project directories
BASE_DIR = Path(__file__).resolve().parent.parent
DOWNLOAD_DIR = BASE_DIR / "data" / "downloads"
LOG_DIR = BASE_DIR / "logs"
LOCAL_MANIFEST_DIR = BASE_DIR / "data" / "failed_manifests"

# 2. AWS configuration (credentials are managed by AWS CLI)
AWS_REGION = "your-aws-region"
AWS_PROFILE = "your-aws-cli-profile"
S3_BUCKET = "your-s3-bucket-name"

# 3. Source configuration
BASE_URL = "https://d37ci6vzurychx.cloudfront.net/trip-data"
TAXI_ZONE_URL = (
    "https://d37ci6vzurychx.cloudfront.net/"
    "misc/taxi_zone_lookup.csv"
)
SUPPORTED_DATASETS = ["yellow"]
FILE_FORMAT = "parquet"

# 4. S3 prefixes
RAW_PREFIX = "raw"
REFERENCE_PREFIX = "reference/taxi_zones"
MANIFEST_PREFIX = "manifests"
QUARANTINE_PREFIX = "quarantine"
ARCHIVE_PREFIX = "archive"

# 5. Network and retry settings
CONNECT_TIMEOUT = 10
READ_TIMEOUT = 60
MAX_RETRIES = 3  # Three retries after the initial attempt.
BACKOFF_FACTOR = 2  # Delays: 2, 4, 8 seconds.
CHUNK_SIZE = 1024 * 1024  # 1 MiB

# 6. Required source columns
REQUIRED_COLUMNS = {
    "yellow": [
        "VendorID",
        "tpep_pickup_datetime",
        "tpep_dropoff_datetime",
        "passenger_count",
        "trip_distance",
        "PULocationID",
        "DOLocationID",
        "payment_type",
        "fare_amount",
        "tip_amount",
        "total_amount"
    ]
}

# 7. Expected column types
EXPECTED_COLUMN_TYPES = {
    "yellow": {
        "VendorID": "integer",
        "tpep_pickup_datetime": "timestamp",
        "tpep_dropoff_datetime": "timestamp",
        "passenger_count": "integer",
        "trip_distance": "numeric",
        "PULocationID": "integer",
        "DOLocationID": "integer",
        "payment_type": "integer",
        "fare_amount": "numeric",
        "tip_amount": "numeric",
        "total_amount": "numeric"
    }
}

# 8. Multipart upload settings
MULTIPART_THRESHOLD = 8 * 1024 * 1024  # 8 MiB
MULTIPART_CHUNK_SIZE = 8 * 1024 * 1024  # 8 MiB
MAX_CONCURRENCY = 4

# 9. Manifest settings
MANIFEST_FORMAT = "json"
INGESTION_STATUSES = ["SUCCESS", "FAILED", "SKIPPED", "QUARANTINED"]

# 10. Structured logging settings
LOG_LEVEL = "INFO"
LOG_FILENAME = "ingestion.jsonl"
LOG_MAX_BYTES = 5 * 1024 * 1024  # 5 MiB
LOG_BACKUP_COUNT = 3
