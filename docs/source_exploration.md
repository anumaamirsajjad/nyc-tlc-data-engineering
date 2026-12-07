# NYC TLC Data Engineering Project
## Phase 1 — Source Exploration and Specification

### 1. Project Objective

Build an end-to-end data engineering platform using NYC Taxi and Limousine Commission (TLC) trip records to support transportation demand analysis, financial reporting and operational analytics.

### 2. Source System

- **Source provider:** NYC Taxi and Limousine Commission (TLC)
- **Accessibility:** Public
- **Official source:** https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page
- **Available datasets:** Yellow Taxi, Green Taxi, FHV and HVFHV
- **Selected dataset:** Yellow Taxi Trip Records
- **Reference dataset:** Taxi Zone Lookup
- **Publication frequency:** Monthly trip files, subject to publication delays

### 3. Selected Extraction Method

Python-based HTTP file downloads.

The official monthly Parquet files have been selected instead of a REST API because they provide structured historical trip records suitable for monthly batch ingestion.

Advantages:
- No API authentication required for the selected public files.
- No API pagination required.
- Columnar file format suitable for analytical processing.
- Source schema available through Parquet metadata.
- Efficient storage through compression.

### 4. Source File Specification

| Attribute | Value |
|---|---|
| Initial source period | January 2025 |
| Second test period | February 2025 |
| Trip file format | Parquet |
| Reference file format | CSV |
| January source row count | 3,475,226 |
| Trip dataset columns | 20 |
| Parquet row groups | 4 |
| Reference dataset rows | 265 |
| Reference dataset columns | 4 |

### 5. Source URLs

January 2025 Yellow Taxi records:

https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2025-01.parquet

Taxi Zone Lookup:

https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv

### 6. Monthly File Identification

Expected filename pattern:

`yellow_tripdata_YYYY-MM.parquet`

Expected URL pattern:

`https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_YYYY-MM.parquet`

Each monthly source file will be identified using its dataset type, source year and source month.

File availability must be verified before extraction. A generated URL does not guarantee that the source file has been published.

### 7. Yellow Taxi Data Dictionary

The following schema was observed in the January 2025 Parquet file.

| Column | Source Data Type | Description |
|---|---|---|
| VendorID | int32 | Trip record provider identifier |
| tpep_pickup_datetime | timestamp[us] | Trip start timestamp |
| tpep_dropoff_datetime | timestamp[us] | Trip end timestamp |
| passenger_count | int64 | Recorded passenger count |
| trip_distance | double | Recorded trip distance in miles |
| RatecodeID | int64 | Rate code applied to the trip |
| store_and_fwd_flag | large_string | Store-and-forward transmission indicator |
| PULocationID | int32 | Pickup taxi zone identifier |
| DOLocationID | int32 | Drop-off taxi zone identifier |
| payment_type | int64 | Payment method code |
| fare_amount | double | Meter-calculated fare |
| extra | double | Miscellaneous extras and surcharges |
| mta_tax | double | Applicable MTA tax |
| tip_amount | double | Recorded tip amount, excluding unrecorded cash tips |
| tolls_amount | double | Total toll charges |
| improvement_surcharge | double | Applicable improvement surcharge |
| total_amount | double | Total recorded passenger charge |
| congestion_surcharge | double | Applicable congestion surcharge |
| Airport_fee | double | Applicable airport fee |
| cbd_congestion_fee | double | Central Business District congestion pricing charge |

The official TLC data dictionary is retained separately as the authoritative reference for field definitions and categorical codes.

### 8. Taxi Zone Data Dictionary

| Column | Observed Pandas Type | Description |
|---|---|---|
| LocationID | int64 | Unique geographical identifier |
| Borough | str | Borough or geographical category |
| Zone | str | Taxi zone name |
| service_zone | str | Taxi service area classification |

### 9. Source Dataset Relationships

- PULocationID references LocationID in the Taxi Zone dataset.
- DOLocationID references LocationID in the Taxi Zone dataset.
- LocationID is unique and non-null in the inspected reference dataset.
- No explicit unique trip identifier was observed in the Yellow Taxi schema.

### 10. Source Risks and Limitations

- Delayed monthly file publication.
- Changes to source URLs or naming conventions.
- Schema evolution and data type changes.
- Corrected or replaced historical source files.
- Missing or unusual source values.
- Records outside the expected source month.
- Missing geographical descriptions for special location categories.
- Different schemas across taxi dataset types.

These risks will be addressed during the relevant implementation phases.

### 11. Conclusion

The Yellow Taxi monthly Parquet files and Taxi Zone reference CSV have been selected as the initial data sources. Their structures, extraction method, expected schema and monthly identification strategy have been documented.