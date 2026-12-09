# Corrected Source File and Historical Backfill Strategy

## Objective

Handle historical backfills and corrected NYC TLC source files without introducing duplicate records, losing historical data or disrupting the existing Auto Loader pipeline.

## Normal Incremental Ingestion

New monthly files are validated by the Python ingestion application, uploaded to Amazon S3, transferred to the Unity Catalog managed volume and processed by Auto Loader using persistent checkpoints.

## Historical Backfill

Previously unavailable historical files are ingested using their original source year and month. Files with new source paths can be discovered by the existing Auto Loader pipeline.

## Correction Detection

The Python ingestion application calculates the SHA-256 checksum of each downloaded file and compares it against the existing S3 object metadata.

A checksum mismatch for an existing source period results in a CORRECTION_REQUIRED status. Normal ingestion stops until the correction is reviewed.

## Controlled Correction Procedure

1. Confirm that the source provider has published a legitimate correction.
2. Approve the correction and suspend conflicting pipeline executions.
3. Preserve the original S3 object version and ingestion manifest.
4. Upload the corrected source through an authorized correction process.
5. Record the new checksum, object version, source period and correction reason.
6. Transfer the corrected file to an isolated Unity Catalog staging path outside the normal Auto Loader source directory.
7. Validate the corrected dataset's schema, metadata, record count and source period.
8. Atomically replace the affected Bronze source-period records using Delta Lake replaceWhere.
9. Reprocess affected Silver records and quarantine results.
10. Recalculate affected Gold metrics.
11. Reconcile record counts and business metrics before refreshing Power BI.

## Checkpoint Management

The existing Auto Loader checkpoint must not be deleted or reset during a normal source correction.

Corrected files must not be appended to the normal Bronze pipeline without a corresponding replacement strategy.

## Recovery and Audit

S3 versioning preserves historical source versions. Delta transaction history supports auditing and recovery subject to configured retention policies.

Correction operations must record the source period, original and replacement checksums, object versions, record counts, execution timestamp and final status.

## Implementation Status

Correction detection is implemented in the Python ingestion application. S3 versioning is enabled, and Bronze records contain source file paths and ingestion timestamps.

The controlled correction execution process is a documented design and has not yet been implemented or tested against an actual corrected TLC file.

Direct S3 external-location connectivity remains blocked. The current implementation uses a local Python transfer application and a Unity Catalog managed volume as an alternative landing mechanism.