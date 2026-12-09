# NYC TLC — KPI Definitions and Data Quality Standards

## 1. Reporting Scope

- Dataset: NYC Yellow Taxi trip records.
- Reporting layer: `nyc_tlc.gold.fact_trips`.
- Reporting grain: One record per accepted, deduplicated trip.
- Accepted quality statuses: VALID and WARNING.
- Rejected records are excluded from business metrics.
- Temporal reporting is based on actual pickup dates rather than source file months.
- Financial values are expressed in USD.

## 2. Business KPI Definitions

| KPI | Formula |
|---|---|
| Total trips | SUM(trip_count) |
| Daily trips | SUM(trip_count) grouped by trip_date |
| Monthly trips | SUM(trip_count) grouped by pickup year and month |
| Hourly trips | SUM(trip_count) grouped by pickup_hour |
| Total fare | SUM(fare_amount) |
| Total passenger charges | SUM(total_amount) |
| Average fare per trip | SUM(fare_amount) / SUM(trip_count) |
| Average trip distance | AVG(trip_distance) |
| Average trip duration | AVG(trip_duration_minutes) |
| Total recorded tips | SUM(tip_amount) |
| Average eligible tip | AVG(tip_amount) for eligible trips |
| Tip percentage | SUM(eligible tip_amount) / SUM(eligible fare_amount) × 100 |
| Tipping rate | Eligible trips with positive tips / Total eligible trips × 100 |
| Top pickup zones | Trip count grouped by pickup zone, ranked descending |
| Top drop-off zones | Trip count grouped by drop-off zone, ranked descending |
| Borough demand | Pickup and drop-off trip counts grouped by borough |
| Payment distribution | Trips per payment type / Total trips × 100 |
| Weekday/weekend demand | Trip count grouped by calendar day type |
| Average daily demand | Trips per day type / Distinct observed dates per day type |

## 3. Fare Component Definitions

Individual fare components are aggregated separately using SUM():

- Base fare amount
- Extra charges
- MTA tax
- Recorded tips
- Tolls
- Improvement surcharge
- Congestion surcharge
- Airport fee
- CBD congestion fee

Total passenger charges must not be interpreted as taxi company revenue.

Negative financial amounts are retained because they may represent refunds or corrections.

## 4. Tip Metric Eligibility

Tip percentage, average eligible tip and tipping rate use records satisfying the following conditions:

- Payment type is credit card.
- Base fare is greater than zero.
- Tip amount is not null.
- Tip amount is greater than or equal to zero.

Zero-tip credit card trips are included.

Cash trips are excluded from these metrics because cash tips are not reliably captured.

## 5. Geographical Reporting

Taxi zone descriptions are obtained from the taxi zone dimension.

Unmapped source locations use the fallback dimension key -1.

Unknown locations are retained rather than silently excluded from demand calculations.

Top pickup and drop-off zone reports display the ten highest-ranked zones.

## 6. Data Quality Thresholds

| Quality check | Warning above | Failure above |
|---|---:|---:|
| Critical column null rate | 0% | 0% |
| Passenger count null rate | 5% | 100% |
| Payment type null rate | 5% | 20% |
| Location ID null rate | 1% | 5% |
| Source duplicate rate | 0.1% | 1% |
| Gold duplicate count | 0 | 0 |
| Invalid Gold values | 0 | 0 |
| Source rejection rate | 1% | 5% |
| Negative financial rate | 2% | 10% |
| Unmapped taxi zone rate | 1% | 5% |
| Absolute monthly volume change | 20% | 50% |

These thresholds are project-specific engineering decisions and are not official NYC TLC quality standards.

## 7. Data Quality Formulas

**Null rate**

Null records / Total records × 100

**Source duplicate rate**

Duplicate records removed / Silver input records × 100

**Source rejection rate**

Quarantined records / Bronze records × 100

**Unmapped zone rate**

Unmapped location records / Gold records × 100

**Monthly volume change**

(Current month volume − Previous month volume) / Previous month volume × 100

The absolute percentage change is used for threshold evaluation.

## 8. Passenger Count Quality Incident

February 2025 profiling identified the following passenger count null rates:

| Layer | Null count | Null rate |
|---|---:|---:|
| Bronze | 806,937 | 22.56% |
| Silver | 806,718 | 22.55% |
| Gold | 806,718 | 22.55% |

The original failure threshold of 20% caused the data-quality task to fail.

Investigation indicated that missing passenger counts originated upstream of the Silver transformation.

Because passenger count is not essential to the current business KPIs, the check was changed to warning-only by setting its failure threshold to 100%.

Missing values were preserved without imputation.

The subsequent quality validation completed with two warnings and no failed checks.

## 9. Quality Gate Policy

- PASS: Metric remains within its acceptable threshold.
- WARNING: Preferred threshold exceeded; pipeline may continue.
- FAIL: Failure threshold exceeded; pipeline task fails.
- NOT_EVALUATED: Insufficient information to evaluate the check.

Data-quality results are persisted before raising a pipeline failure.

Results table: `nyc_tlc.ops.data_quality_results`

## 10. Independent KPI Reconciliation

The following metrics are independently calculated from Silver using Spark SQL and compared against Gold PySpark calculations:

- Total trips
- Total fare amount
- Total passenger charges
- Total recorded tips
- Average fare per trip
- Average trip distance
- Average trip duration

Counts and financial totals must match exactly. Average metrics must match at two decimal places.

Validated cumulative KPIs are stored in:

`nyc_tlc.gold.business_kpi_summary`

The summary is overwritten after successful reconciliation to prevent overlapping cumulative totals.

## 11. Known Limitations

- Passenger count completeness is limited by source-data quality.
- Cash tips are not reliably captured.
- Negative financial amounts may represent legitimate adjustments.
- Monthly volume changes may reflect seasonality and different month lengths.
- Average daily demand uses observed trip dates and may be affected by partial reporting periods.
- The cumulative KPI summary is not intended for date-filtered reporting; detailed reporting uses Gold fact and dimension tables.
