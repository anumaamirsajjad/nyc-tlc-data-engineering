# NYC TLC Data Engineering — System Architecture

## 1. Architecture Overview

The NYC TLC Data Engineering project implements an end-to-end batch data pipeline that extracts, validates, stores, transforms and analyzes New York City taxi trip records.

The solution uses AWS, Python, Databricks, Delta Lake, Unity Catalog, Slack, GitHub Actions and Power BI.

The architecture follows the Medallion Architecture pattern, separating data into Bronze, Silver and Gold layers.

## 2. Architecture Diagram

![NYC TLC Architecture](NYC_TLC_Architecture.png)

## 3. System Components

| Component | Purpose |
|---|---|
| NYC TLC | Official source of monthly trip records and taxi zone reference data. |
| Python | Source extraction, validation, ingestion and file transfer. |
| Amazon S3 | Persistent storage for raw files, reference data and ingestion manifests. |
| AWS IAM | Role-based authentication and least-privilege access control. |
| Boto3 | Programmatic interaction with AWS services. |
| Databricks SDK | Programmatic file transfer into Databricks managed storage. |
| Unity Catalog | Centralized data governance and access management. |
| Managed Volumes | Storage for staged source files and Auto Loader state. |
| Auto Loader | Incremental ingestion and schema evolution. |
| Apache Spark | Distributed data processing and transformation. |
| Delta Lake | Transactional table storage and reliable data updates. |
| Databricks Workflows | Task orchestration, dependencies, retries and execution monitoring. |
| Databricks SQL Warehouse | SQL query execution and Power BI connectivity. |
| Slack | Operational success, failure and data quality notifications. |
| Power BI | Business intelligence and analytical reporting. |
| GitHub | Source code version control. |
| GitHub Actions | Automated Python linting and unit testing. |

## 4. End-to-End Data Flow

1. Monthly Parquet files are downloaded from the official NYC TLC website.
2. Python validates file integrity, metadata and checksums.
3. Validated files are uploaded to Amazon S3.
4. Ingestion manifests record processing outcomes.
5. The Python transfer application transfers files from S3 to a Unity Catalog managed volume.
6. Auto Loader incrementally processes staged files into Bronze Delta tables.
7. Silver transformations clean, standardize, deduplicate and validate trip records.
8. Rejected records are stored in quarantine tables.
9. Gold transformations produce fact and dimension tables.
10. Business metrics and data quality checks evaluate processed data.
11. Databricks Workflows orchestrates the Databricks processing tasks.
12. Slack receives workflow and SQL alert notifications.
13. Power BI consumes Gold-layer data through the Databricks SQL Warehouse.

## 5. Medallion Architecture

### Bronze Layer

Preserves source records with minimal transformation and additional ingestion metadata.

Responsibilities:

- Incremental ingestion.
- Source traceability.
- Schema evolution.
- Checkpoint-based processing.
- Raw Delta table persistence.

### Silver Layer

Produces cleaned, standardized and validated records.

Responsibilities:

- Data type standardization.
- Duplicate detection.
- Business rule validation.
- Taxi zone enrichment.
- Invalid record quarantine.
- Source-period reprocessing.

### Gold Layer

Provides business-ready dimensional models for analytical consumption.

Main tables:

- nyc_tlc.gold.fact_trips
- nyc_tlc.gold.dim_date
- nyc_tlc.gold.dim_taxi_zone
- nyc_tlc.gold.dim_payment_type

The Gold layer supports trip volume, geographic demand, fare analysis, payment distribution and tipping metrics.

## 6. Security Architecture

The solution incorporates the following security controls:

- IAM roles and least-privilege policies.
- S3 public access blocking.
- S3 server-side encryption.
- S3 object versioning.
- Unity Catalog access management.
- Environment variables for local authentication.
- Databricks secret management and secured notification destinations.
- Git exclusions for credentials and sensitive configuration files.

Credentials and authentication tokens must not be committed to the repository.

## 7. Reliability and Monitoring

Reliability mechanisms include:

- Retry handling for transient ingestion failures.
- SHA-256 file integrity verification.
- Idempotent ingestion and transfer.
- Auto Loader checkpoints.
- Delta Lake transactional writes.
- Record deduplication.
- Quarantine tables.
- Pipeline audit tables.
- Data quality thresholds.
- Workflow execution monitoring.
- Slack notifications.
- Automated Python unit tests and linting.

## 8. Architectural Decisions and Limitations

### Managed Volume Integration

Direct S3 integration through Unity Catalog external locations could not be completed because of environment access limitations.

The implemented alternative uses a local Python application to transfer S3 objects into a Unity Catalog managed volume.

This introduces an additional transfer step and is not equivalent to direct external-location integration.

### Workflow Automation

Databricks Workflows orchestrates processing after source files have been staged. Local extraction and transfer remain separate operations.

Workflow timeout configuration was deferred because of permission limitations.

### Power BI Connection

Power BI uses Import mode to consume Gold-layer data through the Databricks SQL Warehouse.

Power BI Service publication and scheduled refresh configuration were not completed.

### Continuous Integration

GitHub Actions successfully executes Python linting and unit tests. Automated Databricks deployment and end-to-end integration testing are outside the implemented CI workflow.

### Notification Limitations

Native Databricks Slack notifications and scheduled SQL alerts are used. Custom notification summaries are generated within Databricks but are not directly delivered to Slack.

## 9. Future Production Improvements

- Enable direct S3 integration through Unity Catalog external locations.
- Automate source extraction and transfer.
- Configure workflow timeouts.
- Implement automated deployment and integration testing.
- Publish Power BI reports and configure scheduled refresh.
- Enable event-driven data quality notifications.