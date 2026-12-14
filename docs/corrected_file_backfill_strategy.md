# NYC TLC — Corrected Source File Reprocessing Strategy

## 1. Objective

Safely reprocess corrected monthly source files while preserving historical versions, preventing duplicate records and protecting unaffected source periods.

## 2. Correction Detection

The Python ingestion application calculates a SHA-256 checksum for each downloaded source file.

The checksum is compared against the existing S3 object metadata.

| Condition | Action |
|---|---|
| Source file does not exist in S3 | UPLOAD |
| Existing checksum matches | SKIP |
| Existing checksum differs | CORRECTION_REQUIRED |
| Object and manifest metadata are inconsistent | REVIEW_REQUIRED |

A corrected source file must not automatically overwrite previously accepted data.

## 3. Correction Approval

Before reprocessing:

- Verify that the corrected file originates from the official NYC TLC source.
- Validate its schema, checksum and record count.
- Identify the affected source period.
- Record the previous and corrected file versions.
- Obtain approval for replacement.

## 4. Preserve Previous Data

Amazon S3 object versioning preserves previous source object versions.

Record the following information:

- Previous S3 version ID.
- Previous SHA-256 checksum.
- Corrected SHA-256 checksum.
- Corrected S3 version ID.
- Affected dataset, year and month.
- Correction reason and approval details.

Record the current Delta table versions before modifying Bronze, Silver or Gold data.

## 5. Controlled Reprocessing Procedure

### Step 1: Pause Pipeline Execution

Pause scheduled workflows and ensure no active processing runs are modifying the affected tables.

### Step 2: Upload the Approved Corrected File

Upload the approved corrected file to the corresponding S3 source key through a controlled replacement operation.

Preserve the previous S3 object version and create an updated ingestion manifest.

### Step 3: Stage the Corrected File

Transfer the approved S3 object version into an isolated Databricks staging location.

Do not overwrite the existing Auto Loader source file through the normal transfer application.

### Step 4: Replace the Affected Bronze Source Period

Read the corrected file into a DataFrame.

Apply the required Bronze metadata and schema.

Validate the complete corrected monthly dataset before writing.

Use a controlled Delta replacement operation with a source-period predicate to replace only the affected month.

Preserve the existing Auto Loader checkpoint.

Do not introduce the isolated correction file into the normal Auto Loader source directory, as this may cause duplicate ingestion.

### Step 5: Reprocess Silver

Execute the Silver transformation notebook using the affected source year and month.

The transformation performs:

- Data type standardization.
- Fingerprint generation.
- Duplicate detection.
- Business rule validation.
- Taxi zone enrichment.
- Source-period replacement.

Replace the affected quarantine records as part of the correction procedure.

### Step 6: Reprocess Gold

Execute the Gold transformation notebook using the same source-period parameters.

The source-period-scoped Delta MERGE operation:

- Updates matching records.
- Inserts new records.
- Removes obsolete records belonging to the corrected source period.

The complete corrected monthly dataset must be supplied to the MERGE operation.

### Step 7: Recalculate Business Metrics

Execute the business metrics and data quality notebooks.

Recalculate analytical metrics and validate the corrected data.

### Step 8: Validate and Resume

Confirm that:

- Corrected Bronze counts match the approved source file.
- Accepted, rejected and duplicate records reconcile.
- Silver and Gold counts reconcile.
- Financial totals reconcile.
- No duplicate Gold fingerprints exist.
- Unaffected source periods remain unchanged.
- Data quality checks satisfy acceptance criteria.

Refresh Power BI and resume normal pipeline operations only after successful validation.

## 6. Rollback Strategy

If corrected-file processing fails:

- Keep scheduled processing paused.
- Identify which tables were successfully modified.
- Retrieve the previous approved S3 object version.
- Restore or reprocess the affected source period using the previous approved dataset.
- Reconcile Bronze, Silver, Gold and quarantine records.
- Recalculate business metrics.
- Resume operations after validation.

Delta table history may support recovery, subject to retention settings and available historical files.

Avoid restoring an entire table when unrelated source periods have been modified.

## 7. Implementation Limitations

Correction detection is implemented in the Python ingestion application.

Silver source-period replacement and Gold source-period-scoped MERGE operations are implemented.

However, the complete corrected-file approval, isolated Bronze replacement and rollback procedure has not been automated or tested end to end.

This document defines the controlled operational strategy rather than claiming a fully automated correction pipeline.

Delta transactions provide table-level atomicity, not a single transaction spanning all Medallion layers.