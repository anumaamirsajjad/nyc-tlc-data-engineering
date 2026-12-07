# NYC TLC Data Engineering Project
## Phase 1 — Business Requirements and Dataset Scope

### 1. Business Objective

Develop a reliable data engineering platform that enables stakeholders to analyze NYC taxi demand, recorded financial charges, geographical trends, payment behavior and transportation efficiency.

### 2. Intended Stakeholders

- Transportation operations teams
- Business analysts
- Financial analysts
- Transportation planning teams
- Data engineering teams

### 3. Selected Dataset Scope

#### Included in the Initial Implementation

- Yellow Taxi Trip Records
- Taxi Zone Lookup reference data
- January 2025 as the initial source period
- February 2025 as the second incremental processing test period

#### Deferred Until the Initial Pipeline Works

- Green Taxi data
- FHV data
- HVFHV data
- Additional historical periods

The initial implementation focuses on Yellow Taxi data to establish a working end-to-end pipeline before introducing additional source schemas.

### 4. Business Questions

#### BQ01 — Trip Volume

**Question:** How many taxi trips occur daily and monthly?

Required fields:
- tpep_pickup_datetime

Business benefit: Understand transportation demand and changes in trip volume over time.

#### BQ02 — Peak Demand Hours

**Question:** Which hours experience the highest taxi demand?

Required fields:
- tpep_pickup_datetime

Business benefit: Support vehicle availability and operational planning during peak hours.

#### BQ03 — Pickup Demand

**Question:** Which boroughs and taxi zones generate the most pickups?

Required fields:
- PULocationID
- LocationID
- Borough
- Zone

Business benefit: Identify high-demand pickup areas and support resource allocation.

#### BQ04 — Popular Destinations

**Question:** Which taxi zones receive the highest number of drop-offs?

Required fields:
- DOLocationID
- LocationID
- Borough
- Zone

Business benefit: Understand common travel destinations and transportation movement patterns.

#### BQ05 — Financial Performance

**Question:** What are the total meter fares and recorded passenger charges?

Required fields:
- fare_amount
- total_amount
- tpep_pickup_datetime

Business benefit: Understand financial trends while distinguishing meter fares from total recorded charges.

#### BQ06 — Average Fare

**Question:** What is the average fare per valid trip?

Required fields:
- fare_amount

Business benefit: Understand typical trip pricing and changes in recorded fares.

#### BQ07 — Transportation Efficiency

**Question:** What are the average trip distance and duration?

Required fields:
- trip_distance
- tpep_pickup_datetime
- tpep_dropoff_datetime

Business benefit: Understand travel patterns and operational efficiency.

#### BQ08 — Payment Behavior

**Question:** Which payment methods are most frequently used?

Required fields:
- payment_type

Business benefit: Understand customer payment preferences.

#### BQ09 — Tipping Behavior

**Question:** What are the recorded tipping patterns for card payments?

Required fields:
- tip_amount
- fare_amount
- payment_type

Business benefit: Understand recorded tipping behavior without treating unrecorded cash tips as observed values.

#### BQ10 — Weekday and Weekend Demand

**Question:** How does taxi demand differ between weekdays and weekends?

Required fields:
- tpep_pickup_datetime

Business benefit: Support transportation planning across different days of the week.

### 5. Required Analytical Fields

| Analytical Category | Required Fields |
|---|---|
| Time-based analysis | tpep_pickup_datetime, tpep_dropoff_datetime |
| Geographical analysis | PULocationID, DOLocationID, LocationID, Borough, Zone |
| Financial analysis | fare_amount, total_amount, tip_amount, applicable fare components |
| Distance analysis | trip_distance |
| Passenger analysis | passenger_count |
| Payment analysis | payment_type |
| Operational analysis | VendorID, RatecodeID, store_and_fwd_flag, service_zone |

All original source fields will be retained during raw ingestion. Analytical field selection does not imply deletion of other source columns.

### 6. Expected Business Outputs

- Daily and monthly trip trends
- Hourly transportation demand
- Pickup and drop-off zone rankings
- Borough-level demand analysis
- Total and average fare metrics
- Recorded passenger charge analysis
- Average trip distance and duration
- Payment method distribution
- Recorded tipping analysis
- Weekday and weekend demand comparison

### 7. Business and Data Considerations

- Fare amount and total recorded passenger charges must be treated as distinct metrics.
- Negative financial values require investigation before exclusion.
- Cash tips are not fully represented in the source data.
- Source file month and actual trip date may differ.
- Unknown and outside-NYC location categories must be considered in geographical reporting.
- No explicit unique trip identifier exists in the observed source schema.
- Valid trip definitions and KPI calculation rules must be documented during the appropriate implementation phases.

### 8. Conclusion

The initial dataset scope and ten business questions have been defined.

These requirements will guide the ingestion pipeline, future data transformations, business metric calculations and final Power BI dashboard.