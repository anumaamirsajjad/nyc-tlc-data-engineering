# NYC TLC Data Engineering — Troubleshooting Guide

## 1. Purpose

This document describes common pipeline failures, their potential causes, diagnostic procedures and recommended recovery actions.

## 2. AWS Authentication and Storage

| Issue | Potential Cause | Resolution |
|---|---|---|
| AccessDenied | Missing IAM permissions | Review IAM policies, resource ARNs and role permissions. |
| Unable to locate credentials | AWS profile not configured | Configure the required AWS CLI profile. |
| AssumeRole failure | Incorrect trust relationship | Verify the role trust policy and sts:AssumeRole permission. |
| NoSuchBucket | Incorrect bucket name | Verify the bucket name in application configuration. |
| S3 upload failure | Network interruption or insufficient permissions | Review logs, connectivity and IAM permissions. |
| Checksum mismatch | Corrupted or incomplete file | Reject the file and repeat the download or transfer. |

Validate AWS authentication:

```cmd
aws sts get-caller-identity --profile nyc-tlc-ingestion
```

Verify available source files:

```cmd
aws s3 ls s3://nyc-tlc-data-dev-4827/raw/yellow/ --recursive --profile nyc-tlc-ingestion
```

## 3. Python Ingestion

| Issue | Potential Cause | Resolution |
|---|---|---|
| HTTP 404 | Monthly source file not published or incorrect URL | Verify source availability and requested period. |
| HTTP 429 | Source rate limiting | Allow retry handling and respect Retry-After headers. |
| HTTP 500–504 | Temporary server failure | Allow configured retries for retryable status codes. |
| Invalid Parquet file | Incomplete or corrupted download | Reject the file and download again. |
| Duplicate ingestion | Previously processed source file | Verify the checksum and ingestion manifest. |
| CORRECTION_REQUIRED | Existing source file has a different checksum | Follow the corrected-file reprocessing procedure. |
| REVIEW_REQUIRED | Inconsistent ingestion metadata | Investigate the existing object and manifests before proceeding. |

Review local ingestion logs:

```text
logs/ingestion.jsonl
```

Review failed manifests where available:

```text
data/failed_manifests/
```

Do not bypass validation or overwrite existing source objects without investigation.

## 4. Databricks Authentication and Transfer

| Issue | Potential Cause | Resolution |
|---|---|---|
| Authentication failure | Invalid or expired token | Verify authorized credentials in the local .env file. |
| PermissionDenied | Insufficient token scope or Unity Catalog privileges | Request the required permissions. |
| Volume not found | Incorrect catalog, schema or volume | Verify Unity Catalog configuration. |
| Transfer checksum mismatch | Incomplete or inconsistent transfer | Investigate the destination and repeat the transfer safely. |
| Destination already exists | Previously transferred file | Verify destination integrity before skipping or replacing it. |
| External location validation failure | IAM trust or environment access limitations | Review storage credential configuration and IAM trust policies. |

The implemented project uses managed-volume staging because direct S3 external-location integration could not be completed.

## 5. Auto Loader and Bronze Ingestion

| Issue | Potential Cause | Resolution |
|---|---|---|
| No new records ingested | No unprocessed files available | Verify source staging and checkpoint state. |
| UnknownFieldException | Newly discovered source columns | Review schema evolution and restart ingestion where appropriate. |
| Duplicate records | Checkpoint reset or inconsistent replay | Investigate checkpoint history and source processing state. |
| Schema mismatch | Incompatible source data types | Review source schema and rescued data. |
| Missing checkpoint | Deleted or incorrect checkpoint path | Investigate recovery options before restarting ingestion. |

Inspect Bronze table history:

```python
display(spark.sql("""
    DESCRIBE HISTORY nyc_tlc.bronze.yellow_trips
"""))
```

Never delete production checkpoints simply to resolve an ingestion failure. This may cause previously processed files to be ingested again.

## 6. Silver Transformation

| Issue | Potential Cause | Resolution |
|---|---|---|
| DELTA_FAILED_TO_MERGE_FIELDS | Incompatible source and target column types | Align incoming data types with the target table schema. |
| Unexpected null values | Missing source values or failed conversions | Inspect source records and casting errors. |
| Duplicate fingerprints | Repeated source records | Review fingerprint generation and deduplication logic. |
| High rejection rate | Invalid source records or incorrect validation rules | Inspect quarantine records and rejection reasons. |
| Unmapped taxi zones | Missing or invalid location identifiers | Verify the taxi zone reference data. |
| Missing source-period records | Incorrect widget parameters | Verify source year and month. |

Inspect rejected records:

```python
display(spark.sql("""
    SELECT *
    FROM nyc_tlc.ops.yellow_trips_quarantine
    LIMIT 20
"""))
```

## 7. Gold Transformation

| Issue | Potential Cause | Resolution |
|---|---|---|
| Missing monthly records | Incorrect source-period parameters | Verify Silver data and transformation parameters. |
| Duplicate fact records | Incorrect merge logic or duplicate source keys | Validate fingerprint uniqueness and merge conditions. |
| Missing dimension keys | Incomplete dimension mapping | Validate fact-to-dimension relationships. |
| KPI mismatch | Incorrect aggregation or incomplete transformation | Reconcile Silver and Gold records and financial totals. |

Inspect monthly Gold record counts:

```python
display(spark.sql("""
    SELECT
        source_year,
        source_month,
        SUM(trip_count) AS total_trips
    FROM nyc_tlc.gold.fact_trips
    GROUP BY source_year, source_month
    ORDER BY source_year, source_month
"""))
```

## 8. Data Quality Failures

Inspect recent data quality results:

```python
display(spark.sql("""
    SELECT *
    FROM nyc_tlc.ops.data_quality_results
    ORDER BY checked_at DESC
    LIMIT 50
"""))
```

Data quality statuses:

| Status | Meaning |
|---|---|
| PASS | Metric satisfies the configured threshold. |
| WARNING | Metric exceeds the warning threshold. |
| FAIL | Metric exceeds the failure threshold. |
| NOT_EVALUATED | Insufficient information to calculate the metric. |

Investigate failed checks before accepting the processed data for business reporting.

Do not modify thresholds solely to force successful execution.

The current data quality checks execute after Gold publication. A failed check does not automatically roll back previously committed Gold transactions.

## 9. Databricks Workflow Failures

| Issue | Potential Cause | Resolution |
|---|---|---|
| Source readiness failure | Monthly file not staged | Complete ingestion and transfer. |
| Upstream task failure | Failed dependency | Investigate the first failed task. |
| Repeated Bronze failure | Persistent ingestion or schema issue | Review task logs before attempting further retries. |
| Incorrect monthly processing | Incorrect job parameters | Verify dataset, source year and source month. |
| Missing audit records | Failure before audit logging | Review native workflow execution history. |

Inspect pipeline audit records:

```python
display(spark.sql("""
    SELECT *
    FROM nyc_tlc.ops.pipeline_audit
    ORDER BY started_at DESC
    LIMIT 50
"""))
```

Review Databricks Workflows run history before repairing or rerunning failed tasks.

Workflow timeout configuration remains deferred.

## 10. Slack Notification Failures

| Issue | Potential Cause | Resolution |
|---|---|---|
| Notification not received | Incorrect notification destination | Verify workflow notification settings. |
| Invalid webhook | Revoked or incorrect webhook | Securely replace the webhook. |
| Direct webhook request failure | Outbound network restrictions | Use the configured native Databricks notification destination. |
| SQL alert evaluation failure | Invalid query or alert condition | Verify the query output and selected condition column. |
| Missing data quality notification | Paused schedule or alert condition not triggered | Review alert evaluation history and scheduling. |

Never print or expose Slack webhook URLs.

The implemented scheduled SQL alert is not directly triggered by workflow completion.

## 11. Power BI Issues

| Issue | Potential Cause | Resolution |
|---|---|---|
| Connection failure | Incorrect hostname, HTTP path or authentication | Verify SQL Warehouse connection settings. |
| Outdated dashboard | Imported data not refreshed | Refresh the Power BI Desktop model. |
| Incorrect totals | Incorrect DAX measure or filter context | Compare dashboard values against Gold SQL results. |
| Filters not working | Incorrect table relationships or slicer interactions | Review the semantic model and visual interactions. |
| Incorrect geographic analysis | Pickup and drop-off relationships incorrectly configured | Verify role-playing taxi zone dimensions. |

Power BI Service publication and scheduled refresh are not configured in the implemented environment.

## 12. GitHub Actions Failures

| Issue | Potential Cause | Resolution |
|---|---|---|
| Ruff linting failure | Python code violates configured rules | Review and resolve reported linting errors. |
| ModuleNotFoundError | Missing dependency declaration | Update requirements.txt with the required dependency. |
| Pytest collection failure | Import or configuration error | Inspect the traceback and resolve the underlying issue. |
| Local tests pass but CI fails | Environment or dependency differences | Compare Python versions and installed dependencies. |

Execute local validation:

```cmd
python -m pip install -r requirements.txt
python -m pip check
python -m ruff check ingestion transfer tests
python -m pytest tests/ -v
```

The project resolved missing databricks-sdk and python-dotenv dependency declarations before achieving successful CI execution.

## 13. General Incident Recovery Procedure

1. Identify the failed pipeline stage.
2. Record the workflow run ID and affected source period.
3. Inspect application logs, workflow history and audit records.
4. Identify the root cause.
5. Correct the underlying issue.
6. Verify the current state of affected data.
7. Rerun or repair the appropriate processing stage.
8. Validate record counts, data quality and financial reconciliation.
9. Confirm monitoring and reporting results.
10. Document the incident and recovery actions.

Avoid destructive operations, uncontrolled retries, credential exposure and unnecessary full-pipeline reprocessing.