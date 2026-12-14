# NYC TLC — Historical Backfill Strategy

## 1. Objective

The historical backfill process enables the ingestion and transformation of previously unprocessed monthly taxi trip records without unnecessarily reprocessing existing data.

## 2. Backfill Scenarios

Historical backfill may be required when:

- Business users request additional historical data.
- A monthly ingestion was missed.
- A previously unavailable source file becomes available.
- Historical reporting requirements expand.

## 3. Backfill Execution Procedure

### Step 1: Identify the Source Period

Determine the dataset, year and month requiring backfill.

Example:

- Dataset: yellow
- Source year: 2024
- Source month: 12

Verify that the source file is available on the official NYC TLC website.

### Step 2: Ingest Historical Data into S3

Execute:

```cmd
python -m ingestion.main --dataset yellow --year 2024 --month 12
```

The ingestion application performs source extraction, file validation, checksum verification, duplicate detection and manifest generation.

### Step 3: Transfer Data to Databricks

Execute:

```cmd
python -m transfer.main --dataset yellow --year 2024 --month 12
```

The historical file is transferred into the appropriate source-period directory within the managed volume.

### Step 4: Execute Databricks Workflow

Open the `nyc_tlc_monthly_pipeline` workflow.

Select Run now with different parameters.

Configure:

```text
dataset = yellow
source_year = 2024
source_month = 12
```

The workflow executes source readiness, Bronze ingestion, Silver transformation, Gold transformation, business metrics, data quality checks and final notification.

### Step 5: Validate Backfill Results

Execute the following query in a Databricks Python notebook:

```python
# Verify historical record counts in the Gold layer.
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

Verify:

- Historical records exist in Bronze, Silver and Gold.
- Existing source periods remain unchanged.
- Rejected records are accounted for.
- Duplicate fingerprints are not introduced.
- Silver and Gold financial totals reconcile.
- Data quality checks are evaluated.
- Workflow execution and audit records are available.

### Step 6: Refresh Power BI

Manually refresh the imported Power BI semantic model to include the historical records.

## 4. Multiple-Month Backfill

For multiple historical months, process each month sequentially, preferably in chronological order.

Complete and validate one source period before processing the next.

Sequential execution reduces concurrent write conflicts and simplifies failure recovery.

## 5. Idempotency and Data Protection

The pipeline uses the following mechanisms to protect existing data:

- S3 checksum-based duplicate detection.
- Transfer destination integrity verification.
- Auto Loader checkpoint tracking.
- Silver fingerprint-based deduplication.
- Silver source-period replacement.
- Gold source-period-scoped Delta MERGE operations.

Existing Auto Loader checkpoints must be preserved.

Do not delete existing tables or reset checkpoints as part of a standard historical backfill.

Auto Loader can ingest all unprocessed files in its configured source directory, regardless of the selected workflow month. Avoid staging unrelated unprocessed files during a controlled backfill.

## 6. Failure Recovery

If a backfill fails:

1. Identify the failed task.
2. Review workflow history and audit records.
3. Correct the underlying issue.
4. Verify existing table state.
5. Repair or rerun the affected processing stages.
6. Reconcile the affected source period.

## 7. Implementation Limitations

Historical backfill is initiated manually using source-period parameters.

Source extraction and transfer are executed outside Databricks Workflows.

Automated date-range backfill orchestration is not implemented.

The December 2024 example represents a documented execution procedure, not a confirmed historical backfill execution.