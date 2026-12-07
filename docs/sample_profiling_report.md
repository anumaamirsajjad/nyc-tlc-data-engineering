# NYC TLC Data Engineering Project
## Phase 1 — Sample Data Profiling Report

### 1. Profiling Objective

Understand the structure, completeness, temporal coverage and potential data-quality issues of the selected NYC TLC source datasets before developing the ingestion and transformation pipelines.

### 2. Tools Used

- Python
- Pandas
- PyArrow
- VS Code

Profiling script: `source_exploration.py`

### 3. Dataset Overview

| Metric | Result |
|---|---:|
| Source file | yellow_tripdata_2025-01.parquet |
| Total source records | 3,475,226 |
| Total columns | 20 |
| Parquet row groups | 4 |
| Sample records | 10,000 |
| Sample columns | 20 |
| Percentage sampled | 0.288% |
| Total sampled data values | 200,000 |

### 4. Sampling Method

The first 10,000 records were extracted using PyArrow's `iter_batches()` method and converted into a Pandas DataFrame.

This approach allowed initial profiling without loading the entire source dataset into memory.

The sample is sequential rather than random and is not representative of the entire month.

### 5. Schema Inspection

The source dataset contains:

- 3 int32 columns
- 3 int64 columns
- 11 double columns
- 2 timestamp columns
- 1 large_string column

All 20 source columns were present in the extracted sample.

### 6. Null Value Profiling

| Column | Null Count | Null Percentage |
|---|---:|---:|
| VendorID | 0 | 0% |
| tpep_pickup_datetime | 0 | 0% |
| tpep_dropoff_datetime | 0 | 0% |
| passenger_count | 0 | 0% |
| trip_distance | 0 | 0% |
| RatecodeID | 0 | 0% |
| store_and_fwd_flag | 0 | 0% |
| PULocationID | 0 | 0% |
| DOLocationID | 0 | 0% |
| payment_type | 0 | 0% |
| fare_amount | 0 | 0% |
| extra | 0 | 0% |
| mta_tax | 0 | 0% |
| tip_amount | 0 | 0% |
| tolls_amount | 0 | 0% |
| improvement_surcharge | 0 | 0% |
| total_amount | 0 | 0% |
| congestion_surcharge | 0 | 0% |
| Airport_fee | 0 | 0% |
| cbd_congestion_fee | 0 | 0% |

**Finding:** No missing values were detected across the 10,000 sampled trip records.

This establishes sample completeness but does not establish the accuracy or completeness of the entire source dataset.

### 7. Date Range Profiling

| Metric | Result |
|---|---|
| Earliest pickup | 2024-12-31 20:47:55 |
| Latest pickup | 2025-01-01 01:59:59 |
| Earliest drop-off | 2024-12-31 20:54:00 |
| Latest drop-off | 2025-01-02 01:41:57 |
| Pickup records outside January | 18 |
| Outside-month percentage | 0.18% |
| Drop-off before pickup | 0 |

**Finding:** The January source file contains sampled records with December pickup timestamps.

Possible explanations include overnight trips, delayed submissions or upstream reporting inconsistencies. The actual cause has not been confirmed.

### 8. Numerical Data Profiling

| Statistic | Passenger Count | Total Amount ($) |
|---|---:|---:|
| Count | 10,000 | 10,000 |
| Mean | 1.53 | 25.61 |
| Standard deviation | 0.90 | 20.34 |
| Minimum | 0 | -123.44 |
| 25th percentile | 1 | 15.70 |
| Median | 1 | 21.36 |
| 75th percentile | 2 | 31.10 |
| Maximum | 9 | 451.00 |

Descriptive statistics were also generated for trip distance, fare amount and tip amount. Their complete numerical summaries were not captured in the shared console output.

### 9. Unusual Value Profiling

| Quality Check | Record Count | Percentage |
|---|---:|---:|
| Negative trip distance | 0 | 0% |
| Zero trip distance | 133 | 1.33% |
| Negative fare amount | 230 | 2.30% |
| Negative total amount | 236 | 2.36% |
| Zero passenger count | 79 | 0.79% |
| Negative passenger count | 0 | 0% |
| Zero-duration trips | 1 | 0.01% |
| Trips longer than 24 hours | 0 | 0% |

These categories may overlap. Their counts must not be added together to calculate a unique invalid-record count.

### 10. Trip Duration Profiling

Duration was calculated by subtracting the pickup timestamp from the drop-off timestamp and converting the result into minutes.

| Statistic | Duration (Minutes) |
|---|---:|
| Count | 10,000 |
| Mean | 15.63 |
| Standard deviation | 30.14 |
| Minimum | 0 |
| 25th percentile | 7.33 |
| Median | 12.33 |
| 75th percentile | 20.40 |
| Maximum | 1437.05 |

The maximum recorded duration is approximately 23 hours and 57 minutes.

Although no trip exceeded the exploratory 24-hour threshold, the maximum duration is highly unusual compared with the median.

### 11. Taxi Zone Reference Profiling

| Metric | Result |
|---|---:|
| Total records | 265 |
| Total columns | 4 |
| Duplicate LocationIDs | 0 |
| Missing LocationIDs | 0 |

#### Reference Null Profiling

| Column | Null Count | Null Percentage |
|---|---:|---:|
| LocationID | 0 | 0% |
| Borough | 1 | 0.38% |
| Zone | 1 | 0.38% |
| service_zone | 2 | 0.75% |

#### Reference Records with Missing Values

| LocationID | Borough | Zone | service_zone |
|---|---|---|---|
| 264 | Unknown | NaN | NaN |
| 265 | NaN | Outside of NYC | NaN |

These records appear to represent special geographical categories and should not be automatically discarded.

### 12. Location ID Relationship Profiling

| Check | Result |
|---|---:|
| Sampled pickup records | 10,000 |
| Sampled drop-off records | 10,000 |
| Unmapped pickup records | 0 |
| Unmapped drop-off records | 0 |
| Pickup ID matching rate | 100% |
| Drop-off ID matching rate | 100% |

All sampled pickup and drop-off IDs exist in the reference dataset. Matching an identifier does not guarantee that all associated descriptive attributes are populated.

### 13. Identified Data Quality Concerns

| Concern | Potential Business Impact |
|---|---|
| Negative fare amounts | Incorrect financial reporting if adjustments are misinterpreted |
| Negative total amounts | Inaccurate net charge calculations |
| Zero trip distances | Distorted distance and efficiency metrics |
| Zero passenger counts | Inaccurate passenger utilization metrics |
| Extremely long durations | Distorted average trip duration |
| Out-of-period pickups | Incorrect monthly reporting |
| Missing reference attributes | Incomplete geographical reporting |
| Passenger count reaching nine | Potentially unusual passenger utilization |

### 14. Profiling Limitations

- Only the first 10,000 of 3,475,226 trip records were examined.
- Sample pickups are concentrated around New Year's Eve and the beginning of January 1.
- Sample findings cannot be generalized to the entire monthly dataset.
- The complete descriptive statistics for three numerical fields were not retained in the shared output.
- Potential explanations for unusual values have not been confirmed.
- The 24-hour duration threshold is exploratory, not an official TLC validation rule.

### 15. Conclusion

The initial source profiling has been completed successfully.

The sampled trip data contains no detected null values or unmatched location IDs. However, unusual financial values, zero-distance trips, zero-passenger records, extreme durations and out-of-period timestamps were identified.

No source records were cleaned, removed or modified during this phase. Transformation and data-quality enforcement will be addressed in the relevant later phases.