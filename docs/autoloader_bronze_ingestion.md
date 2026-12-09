# Phase 5 — Databricks Auto Loader and Bronze Ingestion

## 1. Objective

Implement incremental file ingestion using Databricks Auto Loader and persist raw taxi trip records in a governed Bronze Delta table.

## 2. Architecture

NYC TLC Source → Python Ingestion Application → Amazon S3 → Python Transfer Application → Unity Catalog Managed Volume → Auto Loader → Bronze Delta Table

Direct S3 external-location connectivity remains blocked in the current environment. A local Python transfer application and Unity Catalog managed volume are used as an alternative landing mechanism. This is a deviation from the original assignment architecture and requires supervisor approval.

## 3. Databricks Components

| Component | Configuration |
|---|---|
| Catalog | nyc_tlc |
| Source schema | staging |
| Source volume | source_files |
| Operational schema | ops |
| State volume | autoloader_state |
| Destination schema | bronze |
| Destination table | yellow_trips |
| Ingestion notebook | 03_bronze_yellow_ingestion |
| Schema test notebook | 04_autoloader_schema_evolution_test |

## 4. Storage Paths

Source path:

`/Volumes/nyc_tlc/staging/source_files/raw/yellow/`

Schema location:

`/Volumes/nyc_tlc/ops/autoloader_state/schemas/yellow/`

Checkpoint location:

`/Volumes/nyc_tlc/ops/autoloader_state/checkpoints/yellow/`

Schema history and streaming checkpoints are stored separately in persistent, governed storage.

## 5. Auto Loader Configuration

| Configuration | Value |
|---|---|
| Source format | cloudFiles |
| File format | parquet |
| Include existing files | true |
| Schema evolution mode | addNewColumns |
| Partition columns | year, month |
| Rescued data column | _rescued_data |
| Destination format | delta |
| Output mode | append |
| Schema merging | true |
| Trigger | availableNow |

The availableNow trigger processes currently available files and terminates after completing ingestion, avoiding the need for continuously running compute.

## 6. Bronze Metadata

The Bronze table preserves source columns and includes:

- year: Source reporting year.
- month: Source reporting month.
- source_file_path: Original landing file path.
- ingestion_timestamp: Bronze ingestion timestamp.
- _rescued_data: Unexpected or incompatible source data.

## 7. Incremental Ingestion

Auto Loader discovers new files and maintains persistent file-processing state through its checkpoint.

Expected reconciliation:

| Execution | New records | Total records |
|---|---:|---:|
| Initial January ingestion | 3,475,226 | 3,475,226 |
| Restart without new files | 0 | 3,475,226 |
| February incremental ingestion | 3,577,543 | 7,052,769 |

The initial January ingestion was confirmed through Delta transaction history. Restart and February results must be verified against retained execution evidence.

## 8. Schema Evolution

The selected addNewColumns policy allows Auto Loader to detect and register new source columns.

When a new column is detected, the streaming query is expected to stop after updating its persisted schema. Restarting the reader loads the updated schema, and mergeSchema permits compatible changes to the destination Delta table.

Incompatible source data types can be captured in the rescued data column.

An isolated schema evolution test uses two synthetic Parquet batches. The second batch introduces a service_fee column. The expected final result contains four records, with NULL values for service_fee in the original records.

The test uses separate source paths, schema history, checkpoint and destination table to prevent contamination of actual taxi data.

## 9. Corrected Files and Backfill

Previously processed source files must not be overwritten or reprocessed without a controlled correction strategy.

The Python ingestion application detects changed checksums and flags corrections for review. S3 versioning preserves historical source versions.

Complete source-period corrections will use an approved, atomic Delta replacement procedure while preserving the original Auto Loader checkpoint.

Refer to corrected_file_backfill_strategy.md for the detailed design.

## 10. Error Handling

- Failed transfers must not trigger downstream ingestion.
- Schema evolution exceptions require an appropriate restart.
- Incompatible source data is retained through rescued data where supported.
- Checkpoints must not be deleted during normal operation.
- Corrected files require controlled review and reprocessing.

## 11. Implementation Limitations

The current implementation uses a managed-volume landing mechanism instead of direct S3 external-location access.

The transfer application currently runs locally. Automatic orchestration and workflow retries will be addressed in Phase 8.

The controlled correction process is documented but has not been executed against an actual corrected source file.

## 12. Validation Evidence

Retain evidence of the Bronze table, persistent schema history, checkpoint state, initial ingestion, duplicate prevention, incremental ingestion and schema evolution test.