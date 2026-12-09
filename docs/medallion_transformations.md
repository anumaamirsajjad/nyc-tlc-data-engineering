# Phase 6 — Medallion Architecture: Silver and Gold Transformations

## 1. Objective

Transform raw NYC TLC Yellow Taxi trip records into standardized, validated, deduplicated and analytics-ready Delta tables using Databricks, PySpark, Spark SQL and Unity Catalog.

The implementation supports:

- Data cleaning and standardization.
- Record-level validation.
- Quarantine management.
- Deterministic deduplication.
- Geographical enrichment.
- Dimensional modeling.
- Incremental monthly processing.
- Delta MERGE operations.
- Transformation auditing.
- Record and financial reconciliation.

## 2. Technology Stack

| Technology | Purpose |
|---|---|
| Databricks | Data processing platform |
| PySpark | Distributed data transformations |
| Spark SQL | Table operations and reconciliation |
| Delta Lake | Transactional storage |
| Unity Catalog | Data governance |
| Databricks Widgets | Parameterized monthly processing |

## 3. Transformation Architecture

Bronze Delta Table → Standardization → Data Validation → Quarantine Separation → Deduplication → Taxi Zone Enrichment → Silver Delta Table → Dimensional Modeling → Gold Delta Tables → Business Intelligence

Invalid records are redirected to the quarantine table. Transformation counts and execution statuses are recorded in the operational audit table.

## 4. Databricks Table Structure

| Table | Purpose |
|---|---|
| nyc_tlc.bronze.yellow_trips | Raw trip records |
| nyc_tlc.silver.yellow_trips | Cleaned and enriched trip records |
| nyc_tlc.silver.taxi_zones | Standardized geographical reference data |
| nyc_tlc.ops.yellow_trips_quarantine | Rejected records and rejection reasons |
| nyc_tlc.ops.transformation_audit | Transformation execution history |
| nyc_tlc.gold.fact_trips | Central trip fact table |
| nyc_tlc.gold.dim_date | Calendar dimension |
| nyc_tlc.gold.dim_taxi_zone | Geographical dimension |
| nyc_tlc.gold.dim_payment_type | Payment method dimension |

Quarantine is stored in the ops schema as an operational data-quality table.

## 5. Transformation Notebooks

### 05_silver_yellow_transformation

Responsible for:

- Reading Bronze records.
- Standardizing column names and data types.
- Applying data-quality rules.
- Separating rejected records.
- Removing exact duplicates.
- Enriching geographical information.
- Persisting Silver and quarantine tables.
- Recording transformation audit information.

### 06_gold_yellow_transformation

Responsible for:

- Reading validated Silver records.
- Creating dimensions.
- Creating the trips fact DataFrame.
- Validating primary and foreign keys.
- Persisting Gold tables using Delta MERGE.
- Reconciling record counts and financial totals.

## 6. Silver Data Standardization

Source column names were converted into consistent snake_case naming conventions.

| Source column | Standardized column |
|---|---|
| VendorID | vendor_id |
| tpep_pickup_datetime | pickup_datetime |
| tpep_dropoff_datetime | dropoff_datetime |
| RatecodeID | rate_code_id |
| PULocationID | pickup_location_id |
| DOLocationID | dropoff_location_id |
| Airport_fee | airport_fee |
| year | source_year |
| month | source_month |

Data types were standardized as follows:

| Attribute | Data type |
|---|---|
| Identifiers | Integer |
| Passenger count | Integer |
| Trip distance | Double |
| Financial amounts | Decimal(18,2) |
| Pickup and drop-off times | Timestamp |
| Trip date | Date |
| Quality indicators | String, Boolean or Array |

Decimal data types were selected for financial measurements to reduce floating-point precision problems.

Existing typed timestamps were retained. Store-and-forward flags were normalized using trimming and uppercase conversion.

## 7. Derived Attributes

The Silver transformation generates additional attributes for analytical processing.

| Attribute | Purpose |
|---|---|
| trip_duration_minutes | Trip duration analysis |
| trip_date | Daily reporting |
| trip_year | Yearly reporting |
| trip_month | Monthly reporting |
| pickup_hour | Hourly demand analysis |
| day_of_week | Weekday analysis |
| is_weekend | Weekday versus weekend analysis |
| trip_fingerprint | Deterministic record identification |

Source year and source month identify the original monthly file. They are maintained separately from actual trip dates.

## 8. Data Quality Rules

Validation rules are classified into rejection rules and warning rules.

### 8.1 Rejection Rules

| Condition | Action |
|---|---|
| Missing pickup or drop-off timestamp | Reject |
| Drop-off before pickup | Reject |
| Duration greater than 1,440 minutes | Reject |
| Missing or NaN trip distance | Reject |
| Negative trip distance | Reject |
| Trip distance greater than 100 miles | Reject |
| Negative passenger count | Reject |
| Passenger count greater than 6 | Reject |
| Missing fare amount | Reject |
| Missing total amount | Reject |
| Data type conversion failure | Reject |
| Unexpected rescued data | Reject |

Rejected records are excluded from the accepted Silver dataset and written to quarantine.

### 8.2 Warning Rules

| Condition | Action |
|---|---|
| Zero trip distance | Retain with warning |
| Zero trip duration | Retain with warning |
| Zero passenger count | Retain with warning |
| Missing passenger count | Retain with warning |
| Negative fare amount | Retain with warning |
| Negative total amount | Retain with warning |
| Missing location ID | Retain with warning |
| Unmapped taxi zone | Retain with warning |
| Unrecognized payment code | Retain with warning |
| Unrecognized store-and-forward flag | Retain with warning |
| Trip date outside source period | Retain with warning |

Negative financial amounts may represent refunds, reversals or corrections. They are therefore not automatically discarded.

The distance, duration and passenger thresholds are project-specific validation decisions rather than universal TLC business rules. They should be reviewed with business stakeholders before production deployment.

## 9. Data Quality Classification

Each record is assigned one of three statuses:

| Status | Meaning |
|---|---|
| VALID | No rejection rules or warnings triggered |
| WARNING | Accepted record with quality concerns |
| REJECTED | Record failed mandatory validation |

Both VALID and WARNING records are eligible for Gold processing.

Consequently, accepted records should not be interpreted as entirely error-free records.

## 10. Quarantine Management

Rejected records are stored in:

nyc_tlc.ops.yellow_trips_quarantine

The quarantine dataset retains rejection reasons, source lineage, quality warnings and operational metadata, including:

- rejection_reasons
- quarantine_timestamp
- quarantine_status
- validation_rule_version
- source_file_path
- ingestion_timestamp
- trip_fingerprint

This enables investigation and controlled reprocessing without silently discarding invalid records.

Original source values remain available in Bronze when standardized values cannot be recovered directly from quarantine.

## 11. Deduplication Strategy

The source dataset does not provide a guaranteed unique trip identifier.

A SHA-256 fingerprint is therefore generated from the original source trip attributes and source period using a consistent serialization strategy.

Records sharing the same fingerprint are treated as exact source-record duplicates.

A ROW_NUMBER window function identifies the retained record using ingestion timestamp and source file path as ordering attributes.

The first record is retained. Additional matching records are excluded from Silver, and their count is recorded in the transformation audit table.

This strategy detects exact record duplication within a source period. It does not guarantee identification of the same real-world trip across different source periods or records with modified attributes.

If all ordering attributes are identical, the retained physical record may be arbitrary, although the fingerprinted source contents are equivalent.

## 12. Taxi Zone Enrichment

The Taxi Zone reference dataset is standardized and persisted as a Silver reference table.

Pickup and drop-off locations are enriched through left joins.

Broadcast joins are used because the Taxi Zone reference dataset is small compared with the trip dataset.

The enrichment provides:

- Pickup borough.
- Pickup zone name.
- Pickup service zone.
- Drop-off borough.
- Drop-off zone name.
- Drop-off service zone.
- Location mapping indicators.

Left joins preserve trip records even when geographical reference information is unavailable.

Missing geographical descriptions are represented using Unknown values.

## 13. Silver Incremental Processing

Silver processing is parameterized using source_year and source_month.

The selected Bronze period is read from a consistent Delta snapshot.

Silver and quarantine outputs are persisted using a source-period-restricted replaceWhere operation when the target tables already exist.

This strategy:

- Replaces only the selected source period.
- Preserves unrelated months.
- Prevents uncontrolled duplicate accumulation.
- Supports controlled monthly reprocessing.

Initial table creation uses append mode for serverless compatibility.

Silver, quarantine and audit writes are separate Delta transactions. They are not a single atomic multi-table transaction.

## 14. Gold Dimensional Model

The Gold layer uses a star schema.

The fact table contains measurable trip events, while dimension tables provide descriptive business context.

### 14.1 Fact Table

Table: nyc_tlc.gold.fact_trips

Grain: One row per accepted, deduplicated source trip record.

Record identifier: trip_fingerprint

Foreign keys:

- date_key
- pickup_zone_key
- dropoff_zone_key
- payment_type_key

Measurements include trip count, passenger count, trip distance, trip duration, fare amount, tip amount, tolls, surcharges and total passenger charges.

Fare amount and total amount are maintained separately because they represent different financial measurements.

### 14.2 Date Dimension

Table: nyc_tlc.gold.dim_date

Primary key: date_key

The dimension contains a continuous calendar covering the observed Silver trip-date range.

Attributes include calendar date, year, quarter, month, month name, day of month, weekday and weekend indicator.

### 14.3 Taxi Zone Dimension

Table: nyc_tlc.gold.dim_taxi_zone

Primary key: location_id

The dimension contains borough, zone name and service zone information.

It is a role-playing dimension because the same table supports both pickup and drop-off analysis.

The key -1 represents an unmapped or missing location.

### 14.4 Payment Type Dimension

Table: nyc_tlc.gold.dim_payment_type

Primary key: payment_type_key

| Key | Description |
|---|---|
| -1 | Unknown or unmapped |
| 0 | Flex Fare |
| 1 | Credit card |
| 2 | Cash |
| 3 | No charge |
| 4 | Dispute |
| 5 | Unknown |
| 6 | Voided trip |

The payment mapping must be confirmed against the applicable official TLC data dictionary before final submission.

## 15. Gold Integrity Validation

Before persistence, the transformation validates:

- Non-null dimension primary keys.
- Unique dimension primary keys.
- Non-null trip fingerprints.
- Unique trip fingerprints.
- Matching Silver and Gold record counts.
- Valid fact-to-dimension relationships.

Left anti joins identify fact records without corresponding dimension records.

These are application-level integrity checks rather than database-enforced primary and foreign key constraints.

## 16. Gold Persistence Strategy

### 16.1 Dimension Persistence

Dimensions use Delta MERGE with Slowly Changing Dimension Type 1 behavior.

Matching dimension keys are updated, while new keys are inserted.

Historical versions of descriptive dimension attributes are not maintained as separate records.

### 16.2 Fact Persistence

The fact table uses Delta MERGE based on trip_fingerprint and the selected source period.

| MERGE condition | Operation |
|---|---|
| WHEN MATCHED | Update existing record |
| WHEN NOT MATCHED | Insert new record |
| WHEN NOT MATCHED BY SOURCE | Delete obsolete records within the selected period |

The deletion condition is restricted to the selected source year and month.

The incoming DataFrame must represent the complete accepted Silver dataset for that period. Using a partial monthly batch could incorrectly delete valid records.

This design supports incremental monthly processing and controlled replacement of corrected monthly datasets.

## 17. Transformation Auditing

Transformation execution information is stored in:

nyc_tlc.ops.transformation_audit

Audit information includes:

- Unique run ID.
- Dataset.
- Source year and month.
- Transformation stage.
- Input record count.
- Output record count.
- Rejected record count.
- Duplicate record count.
- Execution start and completion timestamps.
- Execution status.
- Error information.

Execution statuses include RUNNING, SUCCESS and FAILED.

Delta MERGE updates the audit record associated with the current run ID.

Gold fact persistence is audited directly. Dimension persistence and earlier transformation failures require additional workflow-level monitoring.

## 18. Record Reconciliation

The following reconciliation rules are applied:

Bronze count = Silver count + Rejected count + Duplicate count

Silver count = Gold count

### 18.1 January and February 2025 Results

| Metric | January | February | Total |
|---|---:|---:|---:|
| Bronze | 3,475,226 | 3,577,543 | 7,052,769 |
| Silver | 3,474,903 | 3,577,247 | 7,052,150 |
| Quarantine | 323 | 296 | 619 |
| Duplicates | 0 | 0 | 0 |
| Expected final Gold | 3,474,903 | 3,577,247 | 7,052,150 |

Accepted record rate: 99.9912%.

Rejected record rate: 0.0088%.

Duplicate record rate: 0%.

Bronze, Silver and quarantine counts were observed in the reconciliation output. Final Gold counts must be supported by the saved post-correction execution evidence.

## 19. Financial Reconciliation

Monthly financial totals are independently calculated from Silver and Gold.

The comparison includes:

- Fare amount.
- Extra charges.
- MTA tax.
- Tip amount.
- Tolls.
- Improvement surcharge.
- Congestion surcharge.
- Airport fee.
- CBD congestion fee.
- Total passenger charges.

Bidirectional exceptAll comparisons identify differences between aggregated Silver and Gold datasets.

The expected reconciliation difference is zero.

Actual financial totals and successful validation output must be retained as execution evidence.

## 20. Idempotency Testing

The Gold notebook is rerun using the same February 2025 parameters.

The validation checks that:

- January record counts remain unchanged.
- February record counts remain unchanged.
- No duplicate trip fingerprints are introduced.
- Silver and Gold financial totals remain consistent.

Expected total Gold records after rerun: 7,052,150.

The implemented checks validate count stability, uniqueness and aggregate financial consistency. They do not establish complete row-level equality.

## 21. Troubleshooting and Resolution

### Issue: February Gold records missing

During end-to-end reconciliation, February contained 3,577,247 accepted Silver records but zero Gold records.

The Bronze-to-Silver reconciliation was successful.

Root cause identified: The Gold notebook continued to use January as its selected source period.

Changing the widget's default value in the notebook code did not update the existing widget selection.

Resolution:

1. Select February using the source_month widget.
2. Rerun the parameter initialization cell.
3. Confirm that SOURCE_MONTH equals 2.
4. Execute the Gold transformation notebook.
5. Rerun end-to-end reconciliation.

This demonstrates the importance of validating runtime parameters before incremental processing.

## 22. Known Limitations

- Direct Unity Catalog access to S3 could not be established in the available environment. The project uses a local Python transfer application and a managed Unity Catalog Volume as an alternative staging mechanism.
- This staging workaround does not fully satisfy the original direct S3-to-Auto Loader connectivity requirement.
- Deduplication is based on exact source-record fingerprints rather than a guaranteed business trip identifier.
- Quality thresholds require business approval.
- Negative financial amounts and other warning records require appropriate KPI definitions.
- Multi-table writes are not atomic.
- Dimension history is not maintained through SCD Type 2.
- Controlled source correction has been designed but not tested end to end.
- Complete row-level idempotency and Silver rerun evidence require further verification.
- Final execution evidence must be retained before formal phase sign-off.

## 23. Phase 6 Deliverables

- Silver transformation notebook.
- Gold transformation notebook.
- Cleaned Silver Delta tables.
- Quarantine Delta table with rejection reasons.
- Gold fact and dimension tables.
- Transformation audit table.
- Record reconciliation queries.
- Financial reconciliation queries.
- Incremental processing and idempotency validation.
- Transformation architecture documentation.

## 24. Next Phase

Phase 7 — Business Metrics and Data Quality Checks.

The Gold layer will serve as the foundation for business KPIs, trip demand analysis, fare analysis, payment distribution, geographical reporting and operational data-quality monitoring.