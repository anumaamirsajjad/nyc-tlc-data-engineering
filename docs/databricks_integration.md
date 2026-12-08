# Phase 4 — Databricks and Unity Catalog Integration

## 1. Objective

Establish secure and governed access to NYC TLC source data stored in Amazon S3 and prepare the Databricks environment for incremental ingestion using Auto Loader.

## 2. Technology Stack

| Technology | Purpose |
|---|---|
| Amazon S3 | Persistent raw data storage |
| AWS IAM | Access control |
| AWS STS | Temporary AWS role credentials |
| Python | Source file transfer orchestration |
| Boto3 | AWS S3 communication |
| Databricks SDK | Databricks API communication |
| Databricks PAT | Local application authentication |
| Unity Catalog | Data governance and authorization |
| Managed Volume | Governed source file storage |
| PySpark | Source data readability and reconciliation |

## 3. Original Proposed Architecture

The original architecture required Databricks to access Amazon S3 directly through a Unity Catalog external location.

The intended flow was:

Amazon S3 → IAM Role → Unity Catalog Storage Credential → External Location → Auto Loader → Bronze Delta Tables

This architecture avoids intermediate file transfers and allows Databricks to directly discover new source files in S3.

## 4. Direct Integration Attempt

The following resources were configured:

| Resource | Name |
|---|---|
| S3 bucket | nyc-tlc-data-dev-4827 |
| AWS region | ap-southeast-2 |
| Databricks IAM role | nyc-tlc-databricks-role |
| IAM policy | nyc-tlc-databricks-policy |
| Storage credential | nyc_tlc_s3_credential |

The IAM role was configured with restricted S3 read permissions, Databricks trust configuration, an external ID and self-assumption permissions.

However, storage credential validation failed during the AWS STS role-assumption operation.

Additional troubleshooting included:

- Reviewing IAM policies and trust relationships.
- Verifying the external ID.
- Testing automated external location configuration.
- Investigating AWS account permission restrictions.
- Testing outbound connectivity from Databricks to the regional S3 endpoint.
- Testing S3 connectivity using Boto3 inside Databricks.

The AWS account also returned an explicit Service Control Policy denial for an unrelated IAM login-profile operation.

Databricks-to-S3 connectivity tests returned connection errors.

These observations prevented successful direct integration. They do not conclusively establish a single root cause for the STS failure.

## 5. Alternative Architecture

To continue the project without upgrading the AWS or Databricks accounts, a local Python transfer application was developed.

The implemented alternative architecture is:

NYC TLC Source → Python Ingestion → Amazon S3 → Local Python Transfer Application → Unity Catalog Managed Volume → Auto Loader → Bronze Delta Tables

Auto Loader and subsequent Delta transformations will be implemented in later phases.

Amazon S3 remains the persistent raw data landing zone.

The managed volume contains verified copies of the original source files for processing inside Databricks.

This architecture is a workaround and requires supervisor approval because it does not satisfy the original direct S3 external-location requirement.

## 6. Authentication and Authorization

### 6.1 AWS Authentication

The local Python application uses the configured AWS CLI profile:

nyc-tlc-ingestion

The profile assumes the following IAM role:

nyc-tlc-ingestion-role

AWS STS provides temporary role credentials.

Boto3 uses these credentials to access approved S3 prefixes.

The existing IAM policy was updated to include s3:GetObjectVersion because the transfer application retrieves specific S3 object versions.

No AWS credentials are embedded in Python source code or Databricks notebooks.

### 6.2 Databricks Authentication

The local Python application authenticates using a Databricks Personal Access Token.

The following environment variables are configured locally:

- DATABRICKS_HOST
- DATABRICKS_TOKEN

The python-dotenv library loads these variables from the local .env file.

The Databricks WorkspaceClient uses them to authenticate API requests.

The .env file is excluded from Git and must be protected against unauthorized access.

### 6.3 Unity Catalog Authorization

Unity Catalog governs access to catalogs, schemas, tables and volumes.

The relevant privileges include:

- USE CATALOG
- USE SCHEMA
- READ VOLUME
- WRITE VOLUME

Authentication establishes the identity of the requesting user.

Authorization determines which operations that identity is permitted to perform.

The application uses the authenticated user's existing authorized access rather than granting unnecessary permissions.

## 7. Unity Catalog Structure

Catalog: nyc_tlc

| Schema | Purpose |
|---|---|
| bronze | Raw source-aligned Delta tables |
| silver | Cleaned and enriched data |
| gold | Business metrics and reporting tables |
| ops | Audit logs and data quality results |
| staging | Source file staging |

Managed volume:

nyc_tlc.staging.source_files

Volume base path:

/Volumes/nyc_tlc/staging/source_files/

The staging schema was added to separate physical source files from analytical tables.

## 8. Transfer Application Structure

| Module | Responsibility |
|---|---|
| transfer/config.py | Shared configuration and storage paths |
| transfer/databricks_client.py | Authentication, destination metadata and file uploads |
| transfer/s3_reader.py | S3 object retrieval and source integrity verification |
| transfer/main.py | Transfer orchestration, duplicate prevention and error handling |
| tests/test_transfer.py | Mock-based application tests |

The transfer application is separate from the original ingestion application to maintain separation of responsibilities.

## 9. Transfer Execution Flow

1. Accept and validate command-line parameters.
2. Generate the appropriate S3 object key.
3. Authenticate with Databricks.
4. Retrieve source object metadata from S3.
5. Download the specified S3 object version.
6. Verify downloaded file size.
7. Independently calculate and verify SHA-256.
8. Check whether the Databricks destination already exists.
9. Upload the file if the destination does not exist.
10. Independently verify destination size and checksum.
11. Return the appropriate execution status.
12. Remove the temporary local transfer copy.

The original S3 source object remains unchanged.

## 10. Data Integrity

The application uses SHA-256 checksums to verify that source file contents remain unchanged throughout the transfer.

The checksum calculated during Phase 3 ingestion is stored in S3 object metadata.

The transfer application compares this checksum against:

- The downloaded local file.
- The destination file retrieved from Databricks.

File size is also verified.

Matching checksums provide strong evidence that the transferred bytes match the original source file.

S3 Version IDs are used to retrieve the exact object version inspected during metadata retrieval.

## 11. Idempotency

The application prevents duplicate uploads using deterministic destination paths and checksum comparisons.

| Condition | Decision |
|---|---|
| Destination does not exist | Upload and verify |
| Destination exists with matching size and checksum | Skip |
| Destination exists with different contents | Fail and require review |
| Source download fails | Stop transfer |
| Destination verification fails | Return failure |

Existing destination files are not automatically overwritten.

The current implementation assumes sequential execution.

## 12. Error Handling

The transfer application identifies the processing stage at which a failure occurs.

Processing stages include:

- SOURCE_KEY_GENERATION
- DATABRICKS_CONNECTION
- S3_DOWNLOAD
- DUPLICATE_CHECK
- EXISTING_FILE_VERIFICATION
- DATABRICKS_UPLOAD
- DESTINATION_VERIFICATION
- COMPLETED

Execution exit codes:

| Exit code | Meaning |
|---|---|
| 0 | Successful transfer or verified duplicate |
| 1 | Transfer or verification failure |
| 2 | Invalid command-line arguments |

The temporary local file is removed after processing.

If verification fails after an upload, the destination file may remain present. It must be reviewed before downstream ingestion is permitted.

## 13. Execution Commands

Transfer January 2025:

`python -m transfer.main --dataset yellow --year 2025 --month 1`

Transfer Taxi Zone reference data:

`python -m transfer.main --dataset taxi_zones`

Execute transfer unit tests:

`python -m unittest tests.test_transfer -v`

## 14. Source File Reconciliation

| Dataset | Expected records | Columns | File size in bytes |
|---|---:|---:|---:|
| January 2025 Yellow Taxi | 3,475,226 | 20 | 59,158,238 |
| Taxi Zone reference | 265 | 4 | 12,331 |
| February 2025 Yellow Taxi | 3,577,543 | 20 | 60,343,086 |

January file presence and file size have been confirmed inside the Databricks managed volume.

Taxi Zone transfer, checksum verification, duplicate-transfer results and Spark record counts must be supported by retained execution evidence.

February data is intentionally retained in S3 until the initial January Bronze ingestion is completed.

This allows incremental ingestion to be demonstrated during Phase 5.

## 15. Testing Strategy

The transfer application includes seven mock-based unit tests covering:

- Successful file transfer.
- Duplicate prevention.
- Checksum mismatch.
- File size mismatch.
- S3 download failure.
- Databricks upload failure.
- Post-upload verification failure.

Integration verification includes:

- AWS role authentication.
- Version-specific S3 access.
- Databricks authentication.
- Unity Catalog volume accessibility.
- Actual file transfer.
- Destination checksum comparison.
- Duplicate transfer prevention.
- PySpark source readability.
- Source record count reconciliation.

Actual test outputs should be retained as execution evidence.

## 16. Architecture Limitations

The current implementation has the following limitations:

1. Direct Unity Catalog access to S3 remains unresolved.
2. The local machine must be available to execute the transfer application.
3. Source files are stored in both S3 and the Databricks managed volume.
4. Destination checksum verification introduces additional network traffic.
5. Duplicate checks currently require downloading the S3 source file.
6. Concurrent transfer execution is not supported by the current design.
7. Failed destination verification requires controlled manual review.
8. Future workflow orchestration must account for the local transfer dependency.
9. The workaround requires approval as a deviation from the original assignment.

## 17. Phase 4 Status

The Unity Catalog catalog, schemas and managed source volume have been configured.

The local Python transfer application has been implemented, and January file presence and size have been verified.

Final acceptance of the workaround requires successful transfer tests, source reconciliation evidence and supervisor approval.

The original direct S3 external-location requirement remains incomplete.

## 18. Next Phase

Phase 5 will implement Databricks Auto Loader using:

- cloudFiles.
- Incremental file discovery.
- Persistent schema locations.
- Persistent checkpoints.
- Bronze Delta tables.
- Source file metadata.
- Ingestion timestamps.
- Schema evolution.
- Restart and recovery testing.

Auto Loader will initially process January data from the managed volume. February data will subsequently be transferred to demonstrate incremental file discovery.