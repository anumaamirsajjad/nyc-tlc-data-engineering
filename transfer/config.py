# Stores transfer-specific configuration.
from pathlib import Path

# Reuse existing AWS configuration from Phase 3.
# This avoids maintaining duplicate AWS settings.
# Reuse shared configuration from the ingestion application.
from ingestion.config import (
    AWS_PROFILE,
    AWS_REGION,
    RAW_PREFIX,
    REFERENCE_PREFIX,
    S3_BUCKET,
    SUPPORTED_DATASETS,
)

# Explicitly declare the shared configuration exports.
__all__ = [
    "AWS_PROFILE",
    "AWS_REGION",
    "RAW_PREFIX",
    "REFERENCE_PREFIX",
    "S3_BUCKET",
    "SUPPORTED_DATASETS",
]

# ----------------------------------------
# 1. Project paths
# ----------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

ENV_FILE = BASE_DIR / ".env"

TRANSFER_DIR = BASE_DIR / "data" / "transfer"
#This is where we will temporarily download files from S3 before uploading them to Databricks.

# ----------------------------------------
# 2. Databricks Unity Catalog configuration
# ----------------------------------------

DATABRICKS_CATALOG = "nyc_tlc"

DATABRICKS_SCHEMA = "staging"

DATABRICKS_VOLUME = "source_files"


# ----------------------------------------
# 3. Fully qualified volume name
# ----------------------------------------

VOLUME_NAME = (
    f"{DATABRICKS_CATALOG}."
    f"{DATABRICKS_SCHEMA}."
    f"{DATABRICKS_VOLUME}"
)


# ----------------------------------------
# 4. Managed volume base path
# ----------------------------------------

VOLUME_BASE_PATH = (
    f"/Volumes/{DATABRICKS_CATALOG}/"
    f"{DATABRICKS_SCHEMA}/"
    f"{DATABRICKS_VOLUME}"
)


# ----------------------------------------
# 5. Transfer configuration
# ----------------------------------------

CHUNK_SIZE = 1024 * 1024

OVERWRITE_EXISTING_FILES = False