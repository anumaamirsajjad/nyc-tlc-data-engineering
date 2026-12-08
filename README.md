
# NYC TLC Data Engineering Platform

## 1. Project Overview

This project implements an end-to-end data engineering platform using NYC Taxi and Limousine Commission (TLC) trip records.

The Python ingestion application downloads monthly source files, validates their structure and integrity, uploads them to Amazon S3 and maintains ingestion manifests for auditing and duplicate prevention.

## 2. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Ingestion application |
| Requests | HTTP source extraction |
| PyArrow | Parquet validation |
| Pandas | Reference CSV validation |
| Boto3 | AWS S3 integration |
| AWS IAM | Authentication and authorization |
| Amazon S3 | Raw data storage |
| Unittest | Automated testing |
| Databricks | Planned data processing and orchestration |
| Delta Lake | Planned Medallion Architecture |
| Slack | Planned pipeline notifications |
| Power BI | Planned business reporting |

## 3. Current Architecture

Official NYC TLC Source → Python Extraction → File Validation → Idempotency Check → Amazon S3 → Ingestion Manifest

The ingestion application preserves original source files without applying business transformations.

## 4. Source Data

Source: https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page

Current dataset: Yellow Taxi trip records.

| Source | Format | Records | Size |
|---|---|---:|---:|
| January 2025 | Parquet | 3,475,226 | 59,158,238 bytes |
| February 2025 | Parquet | 3,577,543 | 60,343,086 bytes |
| Taxi Zone lookup | CSV | 265 in initial profiling | 12,331 bytes |

Total transactional source records: 7,052,769.

Monthly files are identified dynamically using the dataset, year and month supplied through command-line arguments.

## 5. Ingestion Modules

| Module | Responsibility |
|---|---|
| config.py | Centralized configuration |
| source.py | Source discovery and downloading |
| validator.py | File, schema and checksum validation |
| retry.py | Transient failure recovery |
| s3_client.py | Authenticated S3 operations and multipart uploads |
| idempotency.py | Duplicate detection and reconciliation |
| manifest.py | Ingestion audit records |
| logger.py | Structured JSON logging |
| main.py | Monthly ingestion execution |
| reference.py | Taxi Zone reference ingestion |

## 6. Environment Setup

Prerequisites:

- Python
- AWS CLI
- Authorized AWS account and S3 bucket
- Configured AWS IAM role and CLI profiles

Create a virtual environment:

    python -m venv .venv

Activate the environment on Windows PowerShell:

    .\.venv\Scripts\Activate.ps1

Install dependencies:

    python -m pip install -r requirements.txt

Verify AWS authentication:

    aws sts get-caller-identity --profile nyc-tlc-ingestion

AWS credentials must remain outside the source code and Git repository.

## 7. Execute Monthly Ingestion

January 2025:

    python -m ingestion.main --dataset yellow --year 2025 --month 1

February 2025:

    python -m ingestion.main --dataset yellow --year 2025 --month 2

Taxi Zone reference ingestion:

    python -m ingestion.reference

Check the application exit code in PowerShell:

    $LASTEXITCODE

## 8. Amazon S3 Configuration

- Bucket: nyc-tlc-data-dev-4827
- Region: ap-southeast-2
- Encryption: SSE-S3
- Public access: Blocked
- Versioning: Enabled
- Authentication: IAM role assumption through AWS STS

Storage structure:

    raw/yellow/year=2025/month=01/
    raw/yellow/year=2025/month=02/
    reference/taxi_zones/
    manifests/yellow/
    manifests/taxi_zones/
    quarantine/
    archive/

## 9. File Validation

The application validates:

- File existence and non-zero size.
- Parquet format and readability.
- Required columns and compatible data types.
- Non-zero record count.
- Full batch readability and row count consistency.
- SHA-256 checksum.

Additional source columns are permitted.

Business-level cleaning and record quarantine will be implemented in the Silver layer.

## 10. Idempotency Strategy

The application uses deterministic S3 object keys, file sizes, SHA-256 checksum metadata, object versions and successful ingestion manifests to identify previously processed files.

| Decision | Behavior |
|---|---|
| UPLOAD | Upload a new validated file |
| SKIP | Prevent duplicate upload |
| RECONCILE | Record an existing verified object with a missing successful manifest |
| CORRECTION_REQUIRED | Stop and request controlled source correction |
| REVIEW_REQUIRED | Stop when existing metadata is inconsistent or insufficient |

Each execution produces a separate audit manifest.

## 11. Retry and Failure Handling

HTTP operations support three retries after the initial attempt, with exponential backoff delays of two, four and eight seconds.

The application respects Retry-After headers when provided.

Permanent HTTP errors are not retried.

AWS operations use Boto3 standard retry configuration.

Exit codes:

- 0: Successful ingestion or duplicate skip.
- 1: Processing or manifest persistence failure.
- 2: Invalid monthly ingestion arguments.

The monthly ingestion application maintains a local fallback manifest when S3 manifest persistence fails.

## 12. Logging and Monitoring

Structured JSON logs are stored in:

    logs/ingestion.jsonl

Logs contain timestamps, severity levels, run identifiers, source periods, processing events and execution details.

Rotating log files prevent uncontrolled local log growth.

## 13. Automated Testing

Run the four unit-testing modules:

    python -m unittest tests.test_main tests.test_retry tests.test_validator tests.test_idempotency -v

Recorded test results:

| Component | Passed |
|---|---:|
| Main application | 6 |
| Retry mechanism | 5 |
| File validation | 9 |
| Idempotency | 7 |
| Total | 27 |

External service failures are simulated using mocks. File validation tests use actual temporary Parquet files.

## 14. Integration Test Results

February 2025 ingestion:

| Attribute | Initial run | Duplicate run |
|---|---|---|
| Status | SUCCESS | SKIPPED |
| Processing duration | 53.360 seconds | 14.275 seconds |
| Records validated | 3,577,543 | 3,577,543 |
| S3 upload | Performed | Prevented |
| Object version | Original | Unchanged |
| Manifest | Saved | Saved |

The duplicate execution reduced recorded processing duration by approximately 73.25%.

Both executions produced separate audit manifests without replacing the existing raw S3 object.

## 15. Known Limitations

- Only Yellow Taxi monthly data is currently supported.
- Duplicate executions still download and validate source files.
- Idempotency assumes sequential execution for the same source period.
- S3 verification compares object size and stored checksum metadata rather than independently recalculating the remote file checksum.
- Corrected source files require controlled review and reprocessing.
- Reference ingestion does not currently provide local manifest fallback.
- Direct Databricks-to-S3 connectivity has not been established in the current free-account environment.
- A local Python transfer into a Unity Catalog managed volume is the proposed workaround. This differs from the original direct S3 integration requirement and requires assignment approval.

## 16. Project Status

- Phase 1: Source exploration and requirements completed.
- Phase 2: AWS ingestion infrastructure configured; security evidence collection remains pending.
- Phase 3: Python ingestion application implemented and tested.
- Phase 4: Databricks and Unity Catalog integration pending completion.
- Phases 5–11: Pending implementation.