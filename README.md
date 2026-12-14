# NYC TLC End-to-End Data Engineering Pipeline

## Project Overview

An end-to-end batch data engineering pipeline for processing New York City Taxi and Limousine Commission (NYC TLC) trip records using Python, AWS, Databricks, Delta Lake and Power BI.

The project demonstrates secure data ingestion, incremental processing, Medallion Architecture, dimensional modeling, data quality management, workflow orchestration, operational monitoring and automated testing.

## Architecture

![System Architecture](docs/NYC_TLC_Architecture.png)

## Technology Stack

- Python 3.12
- Amazon S3
- AWS IAM
- Boto3
- Databricks
- Apache Spark and PySpark
- Unity Catalog
- Delta Lake
- Auto Loader
- Databricks Workflows
- Databricks SQL Warehouse
- Slack
- Power BI
- GitHub Actions
- Pytest and Ruff

## Project Results

| Metric | Result |
|---|---:|
| Processed source periods | January and February 2025 |
| January Bronze records | 3,475,226 |
| February Bronze records | 3,577,543 |
| Total Bronze records | 7,052,769 |
| Total Silver records | 7,052,150 |
| Total Gold records | 7,052,150 |
| Quarantined records | 619 |
| Local automated unit tests | 34 passed |
| Python linting | Passed |
| GitHub Actions CI | Passed |

## Key Features

- Automated source extraction and validation.
- Secure S3 storage with encryption and versioning.
- Role-based AWS authentication.
- SHA-256 checksum verification.
- Idempotent ingestion and file transfer.
- Incremental Auto Loader ingestion.
- Schema evolution and rescued data handling.
- Bronze, Silver and Gold Delta tables.
- Record deduplication and quarantine.
- Dimensional data modeling.
- Business KPI calculations.
- Data quality checks and configurable thresholds.
- Workflow orchestration and audit logging.
- Slack success, failure and data quality notifications.
- Power BI analytical dashboards.
- Automated Python linting and unit testing.

## Repository Organization

| Directory | Purpose |
|---|---|
| ingestion/ | Source extraction, validation and S3 ingestion |
| transfer/ | S3-to-Databricks file transfer |
| notebooks/ | Databricks processing notebooks or exported source files |
| tests/ | Automated Python unit tests |
| sql/ | SQL queries and analytical scripts |
| config/ | Configuration examples |
| docs/ | Architecture and technical documentation |
| powerbi/ | Local Power BI report artifacts |
| .github/workflows/ | Continuous integration configuration |

Generated files, credentials, local environments and large binary artifacts are excluded from Git tracking. Some directories require separate artifact submission if their contents are not tracked.

## Getting Started

Clone the repository:

```cmd
git clone https://github.com/anumaamirsajjad/nyc-tlc-data-engineering.git
cd nyc-tlc-data-engineering
```

Create and activate the Python environment:

```cmd
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

Configure AWS authentication and Databricks credentials according to the deployment guide.

Execute source ingestion:

```cmd
python -m ingestion.main --dataset yellow --year 2025 --month 1
```

Transfer source data to Databricks:

```cmd
python -m transfer.main --dataset yellow --year 2025 --month 1
```

Execute the Databricks workflow using the corresponding source-period parameters.

## Data Model

The Gold layer implements a dimensional model containing:

- fact_trips
- dim_date
- dim_taxi_zone
- dim_payment_type

The model supports trip volume, fare analysis, geographic demand, payment distribution, trip duration, trip distance and tipping analysis.

## Power BI Dashboard

The analytical report contains four pages:

1. Executive Overview
2. Trip Trends
3. Geographic Analysis
4. Fare and Payment Analysis

Power BI uses Import mode and consumes Gold-layer tables through the Databricks SQL Warehouse.

## Testing and Continuous Integration

Install development dependencies:

```cmd
python -m pip install pytest ruff
```

Execute linting:

```cmd
python -m ruff check ingestion transfer tests
```

Execute unit tests:

```cmd
python -m pytest tests/ -v
```

GitHub Actions automatically performs linting and unit testing on configured push and pull request events.

## Documentation

- [System Architecture](docs/architecture.md)
- [Deployment Guide](docs/deployment_guide.md)
- [Troubleshooting Guide](docs/troubleshooting_guide.md)
- [Historical Backfill Strategy](docs/historical_backfill_strategy.md)
- [Corrected File Reprocessing](docs/corrected_file_backfill_strategy.md)
- [Cost Estimation](docs/cost_estimation.md)

## Security

AWS credentials, Databricks authentication tokens and Slack webhook URLs must never be committed to the repository.

The project uses IAM roles, environment variables, Unity Catalog permissions, secured notification destinations and Git exclusions to protect sensitive information.

## Implementation Limitations

- Direct S3 external-location integration was blocked by environment access limitations. A managed-volume transfer workaround was implemented.
- Source extraction and transfer remain separate from Databricks workflow orchestration.
- Workflow timeout configuration was deferred.
- Power BI Service publication and scheduled refresh were not completed.
- Custom Slack summaries are generated internally but are not directly delivered to Slack.
- Historical backfill and corrected-file recovery procedures are documented but have not been tested end to end.
- CI validates Python code but does not deploy or execute the complete cloud pipeline.
- Cost estimates are illustrative and not verified billing records.

## Data Source

NYC Taxi and Limousine Commission:

https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page