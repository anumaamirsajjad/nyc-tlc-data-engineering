# NYC TLC Data Engineering — Deployment Guide

## 1. Prerequisites

- Python 3.12
- Git
- AWS CLI
- AWS account with authorized IAM access
- Databricks workspace with Unity Catalog
- Power BI Desktop
- Slack workspace
- GitHub account

## 2. Local Environment Setup

Clone the repository:

```cmd
git clone https://github.com/anumaamirsajjad/nyc-tlc-data-engineering.git
cd nyc-tlc-data-engineering
```

Create and activate a virtual environment:

```cmd
python -m venv .venv
.venv\Scripts\activate
```

Install dependencies:

```cmd
python -m pip install -r requirements.txt
python -m pip install pytest ruff
```

Validate the environment:

```cmd
python -m pip check
python -m ruff check ingestion transfer tests
python -m pytest tests/ -v
```

## 3. AWS Infrastructure Configuration

Create an S3 bucket in the selected AWS region.

The project uses:

- Region: ap-southeast-2
- Bucket: nyc-tlc-data-dev-4827

For a new deployment, use a globally unique bucket name and update the application configuration.

Enable:

- Block all public access.
- Bucket owner enforced object ownership.
- SSE-S3 encryption.
- Object versioning.
- Lifecycle rule to abort incomplete multipart uploads after seven days.

Maintain the following logical prefixes:

```text
raw/yellow/
raw/green/
raw/fhv/
raw/fhvhv/
reference/taxi_zones/
manifests/
quarantine/
archive/
```

The implemented processing pipeline supports Yellow Taxi records.

## 4. IAM Configuration

Configure an authorized AWS identity and an ingestion role.

Project IAM configuration:

- Ingestion role: nyc-tlc-ingestion-role
- Base profile: nyc-tlc-base
- Role-based profile: nyc-tlc-ingestion

Grant only the required bucket-level and object-level permissions for ingestion, validation and transfer, including access to object versions.

Configure the AWS CLI profiles and role trust relationship.

Validate authentication:

```cmd
aws sts get-caller-identity --profile nyc-tlc-ingestion
```

Do not store AWS credentials in source code.

## 5. Databricks Authentication

Create a local `.env` file using `.env.example` as a template.

```text
DATABRICKS_HOST=https://your-workspace.cloud.databricks.com
DATABRICKS_TOKEN=your_token_here
```

Use an authorized authentication token with the permissions required for file transfer.

Never commit the `.env` file.

## 6. Unity Catalog Setup

Execute the `01_unity_catalog_setup` notebook.

Create the following catalog and schemas:

```text
nyc_tlc
├── staging
├── bronze
├── silver
├── gold
└── ops
```

Create the managed source volume:

```text
nyc_tlc.staging.source_files
```

Source storage path:

```text
/Volumes/nyc_tlc/staging/source_files/
```

### External Location Configuration

For direct S3 integration, an authorized environment requires:

- An appropriate AWS IAM role.
- A Unity Catalog storage credential.
- A validated IAM trust relationship.
- A Unity Catalog external location pointing to the S3 source path.
- Appropriate external-location permissions.

Direct external-location integration was blocked in the project environment. The implemented deployment therefore uses the Python transfer application and managed volumes.

## 7. Source Data Ingestion

The official source is:

https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page

Run the ingestion application for the required source period:

```cmd
python -m ingestion.main --dataset yellow --year 2025 --month 1
```

The application downloads, validates and uploads the monthly file to S3 and records an ingestion manifest.

Ingest the taxi zone reference CSV using the reference ingestion component.

Verify that the required monthly Parquet file and reference CSV exist in S3 before proceeding.

## 8. Transfer Data to Databricks

Execute:

```cmd
python -m transfer.main --dataset yellow --year 2025 --month 1
```

The transfer application retrieves the S3 object, validates its integrity and uploads it to the managed volume.

Ensure the taxi zone reference CSV is also staged at:

```text
/Volumes/nyc_tlc/staging/source_files/reference/taxi_zones/taxi_zone_lookup.csv
```

Execute `02_source_data_verification` to validate the staged files.

## 9. Auto Loader Configuration

Execute `03_bronze_yellow_ingestion`.

Configure the following paths:

| Configuration | Path |
|---|---|
| Source | /Volumes/nyc_tlc/staging/source_files/raw/yellow/ |
| Schema | /Volumes/nyc_tlc/ops/autoloader_state/schemas/yellow/ |
| Checkpoint | /Volumes/nyc_tlc/ops/autoloader_state/checkpoints/yellow/ |
| Target table | nyc_tlc.bronze.yellow_trips |

Auto Loader uses Parquet input, schema evolution, rescued data handling and an AvailableNow trigger.

Preserve checkpoint and schema directories between normal executions.

## 10. Databricks Transformation Setup

Import the project notebooks into the Databricks workspace.

Ensure the pipeline audit notebook is available in the same notebook directory as the workflow tasks.

Configure the workflow tasks in the following order:

| Order | Notebook |
|---|---|
| 1 | 09_source_readiness |
| 2 | 03_bronze_yellow_ingestion |
| 3 | 05_silver_yellow_transformation |
| 4 | 06_gold_yellow_transformation |
| 5 | 07_business_metrics |
| 6 | 08_data_quality_checks |
| 7 | 10_final_notification |

Shared audit notebook:

```text
11_pipeline_audit
```

Monitoring notebook:

```text
12_pipeline_monitoring
```

## 11. Databricks Workflows Configuration

Create the workflow:

```text
nyc_tlc_monthly_pipeline
```

Use serverless compute where supported.

Configure job parameters:

```text
dataset = yellow
source_year = 2025
source_month = 1
```

Configure dynamic task parameters:

```text
workflow_id = {{job.id}}
job_run_id = {{job.run_id}}
task_run_id = {{task.run_id}}
attempt_number = {{task.execution_count}}
```

Configure sequential task dependencies.

The final notification task must depend on all preceding processing tasks and use the All done execution condition.

Configure Bronze ingestion with two retries and a 120-second retry interval.

Keep the monthly schedule paused until source staging and execution readiness are confirmed.

Workflow timeout configuration remains deferred.

## 12. Slack Configuration

Create a dedicated Slack channel:

```text
#nyc-tlc-pipeline-alerts
```

Create and authorize a Slack application with an incoming webhook.

Configure the Databricks secret scope and key:

```text
Scope: nyc_tlc_secrets
Key: slack_webhook_url
```

Create a Databricks Slack notification destination:

```text
nyc-tlc-slack-alerts
```

Configure workflow success and failure notifications using this destination.

Configure the data quality SQL alert to identify warning and failed checks and deliver notifications to Slack.

Never expose the webhook URL in code, logs or documentation.

## 13. Power BI Configuration

Open Power BI Desktop.

Connect using the Databricks connector with the authorized SQL Warehouse hostname and HTTP path.

Select Import mode.

Import the following Gold tables:

- fact_trips
- dim_date
- dim_taxi_zone
- dim_payment_type

Create the required fact-to-dimension relationships and a separate role-playing drop-off zone dimension.

Configure the report pages:

- Executive Overview
- Trip Trends
- Geographic Analysis
- Fare and Payment Analysis

Validate dashboard measures against Gold-layer SQL queries.

Refresh the imported data manually when new data is processed.

Power BI Service publication and scheduled refresh remain deferred.

## 14. Continuous Integration

The GitHub Actions workflow is located at:

```text
.github/workflows/ci.yml
```

It performs:

- Python environment setup.
- Dependency installation.
- Ruff linting.
- Pytest unit testing.

The workflow runs on configured push and pull request events.

A successful CI run confirms Python code quality and unit test execution, not successful deployment of cloud infrastructure.

## 15. Deployment Acceptance Criteria

Before declaring a deployment operational, verify:

- AWS authentication succeeds.
- Source files and manifests exist in S3.
- Databricks source files are staged correctly.
- Bronze, Silver and Gold tables are populated.
- Workflow execution succeeds.
- Pipeline audit records are generated.
- Data quality results are available.
- Slack notifications are received.
- Power BI values reconcile with Gold data.
- GitHub Actions passes.

Any deferred functionality must be documented separately and must not be represented as successfully deployed.# NYC TLC Data Engineering — Deployment Guide

## 1. Prerequisites

- Python 3.12
- Git
- AWS CLI
- AWS account with authorized IAM access
- Databricks workspace with Unity Catalog
- Power BI Desktop
- Slack workspace
- GitHub account

## 2. Local Environment Setup

Clone the repository:

```cmd
git clone https://github.com/anumaamirsajjad/nyc-tlc-data-engineering.git
cd nyc-tlc-data-engineering
```

Create and activate a virtual environment:

```cmd
python -m venv .venv
.venv\Scripts\activate
```

Install dependencies:

```cmd
python -m pip install -r requirements.txt
python -m pip install pytest ruff
```

Validate the environment:

```cmd
python -m pip check
python -m ruff check ingestion transfer tests
python -m pytest tests/ -v
```

## 3. AWS Infrastructure Configuration

Create an S3 bucket in the selected AWS region.

The project uses:

- Region: ap-southeast-2
- Bucket: nyc-tlc-data-dev-4827

For a new deployment, use a globally unique bucket name and update the application configuration.

Enable:

- Block all public access.
- Bucket owner enforced object ownership.
- SSE-S3 encryption.
- Object versioning.
- Lifecycle rule to abort incomplete multipart uploads after seven days.

Maintain the following logical prefixes:

```text
raw/yellow/
raw/green/
raw/fhv/
raw/fhvhv/
reference/taxi_zones/
manifests/
quarantine/
archive/
```

The implemented processing pipeline supports Yellow Taxi records.

## 4. IAM Configuration

Configure an authorized AWS identity and an ingestion role.

Project IAM configuration:

- Ingestion role: nyc-tlc-ingestion-role
- Base profile: nyc-tlc-base
- Role-based profile: nyc-tlc-ingestion

Grant only the required bucket-level and object-level permissions for ingestion, validation and transfer, including access to object versions.

Configure the AWS CLI profiles and role trust relationship.

Validate authentication:

```cmd
aws sts get-caller-identity --profile nyc-tlc-ingestion
```

Do not store AWS credentials in source code.

## 5. Databricks Authentication

Create a local `.env` file using `.env.example` as a template.

```text
DATABRICKS_HOST=https://your-workspace.cloud.databricks.com
DATABRICKS_TOKEN=your_token_here
```

Use an authorized authentication token with the permissions required for file transfer.

Never commit the `.env` file.

## 6. Unity Catalog Setup

Execute the `01_unity_catalog_setup` notebook.

Create the following catalog and schemas:

```text
nyc_tlc
├── staging
├── bronze
├── silver
├── gold
└── ops
```

Create the managed source volume:

```text
nyc_tlc.staging.source_files
```

Source storage path:

```text
/Volumes/nyc_tlc/staging/source_files/
```

### External Location Configuration

For direct S3 integration, an authorized environment requires:

- An appropriate AWS IAM role.
- A Unity Catalog storage credential.
- A validated IAM trust relationship.
- A Unity Catalog external location pointing to the S3 source path.
- Appropriate external-location permissions.

Direct external-location integration was blocked in the project environment. The implemented deployment therefore uses the Python transfer application and managed volumes.

## 7. Source Data Ingestion

The official source is:

https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page

Run the ingestion application for the required source period:

```cmd
python -m ingestion.main --dataset yellow --year 2025 --month 1
```

The application downloads, validates and uploads the monthly file to S3 and records an ingestion manifest.

Ingest the taxi zone reference CSV using the reference ingestion component.

Verify that the required monthly Parquet file and reference CSV exist in S3 before proceeding.

## 8. Transfer Data to Databricks

Execute:

```cmd
python -m transfer.main --dataset yellow --year 2025 --month 1
```

The transfer application retrieves the S3 object, validates its integrity and uploads it to the managed volume.

Ensure the taxi zone reference CSV is also staged at:

```text
/Volumes/nyc_tlc/staging/source_files/reference/taxi_zones/taxi_zone_lookup.csv
```

Execute `02_source_data_verification` to validate the staged files.

## 9. Auto Loader Configuration

Execute `03_bronze_yellow_ingestion`.

Configure the following paths:

| Configuration | Path |
|---|---|
| Source | /Volumes/nyc_tlc/staging/source_files/raw/yellow/ |
| Schema | /Volumes/nyc_tlc/ops/autoloader_state/schemas/yellow/ |
| Checkpoint | /Volumes/nyc_tlc/ops/autoloader_state/checkpoints/yellow/ |
| Target table | nyc_tlc.bronze.yellow_trips |

Auto Loader uses Parquet input, schema evolution, rescued data handling and an AvailableNow trigger.

Preserve checkpoint and schema directories between normal executions.

## 10. Databricks Transformation Setup

Import the project notebooks into the Databricks workspace.

Ensure the pipeline audit notebook is available in the same notebook directory as the workflow tasks.

Configure the workflow tasks in the following order:

| Order | Notebook |
|---|---|
| 1 | 09_source_readiness |
| 2 | 03_bronze_yellow_ingestion |
| 3 | 05_silver_yellow_transformation |
| 4 | 06_gold_yellow_transformation |
| 5 | 07_business_metrics |
| 6 | 08_data_quality_checks |
| 7 | 10_final_notification |

Shared audit notebook:

```text
11_pipeline_audit
```

Monitoring notebook:

```text
12_pipeline_monitoring
```

## 11. Databricks Workflows Configuration

Create the workflow:

```text
nyc_tlc_monthly_pipeline
```

Use serverless compute where supported.

Configure job parameters:

```text
dataset = yellow
source_year = 2025
source_month = 1
```

Configure dynamic task parameters:

```text
workflow_id = {{job.id}}
job_run_id = {{job.run_id}}
task_run_id = {{task.run_id}}
attempt_number = {{task.execution_count}}
```

Configure sequential task dependencies.

The final notification task must depend on all preceding processing tasks and use the All done execution condition.

Configure Bronze ingestion with two retries and a 120-second retry interval.

Keep the monthly schedule paused until source staging and execution readiness are confirmed.

Workflow timeout configuration remains deferred.

## 12. Slack Configuration

Create a dedicated Slack channel:

```text
#nyc-tlc-pipeline-alerts
```

Create and authorize a Slack application with an incoming webhook.

Configure the Databricks secret scope and key:

```text
Scope: nyc_tlc_secrets
Key: slack_webhook_url
```

Create a Databricks Slack notification destination:

```text
nyc-tlc-slack-alerts
```

Configure workflow success and failure notifications using this destination.

Configure the data quality SQL alert to identify warning and failed checks and deliver notifications to Slack.

Never expose the webhook URL in code, logs or documentation.

## 13. Power BI Configuration

Open Power BI Desktop.

Connect using the Databricks connector with the authorized SQL Warehouse hostname and HTTP path.

Select Import mode.

Import the following Gold tables:

- fact_trips
- dim_date
- dim_taxi_zone
- dim_payment_type

Create the required fact-to-dimension relationships and a separate role-playing drop-off zone dimension.

Configure the report pages:

- Executive Overview
- Trip Trends
- Geographic Analysis
- Fare and Payment Analysis

Validate dashboard measures against Gold-layer SQL queries.

Refresh the imported data manually when new data is processed.

Power BI Service publication and scheduled refresh remain deferred.

## 14. Continuous Integration

The GitHub Actions workflow is located at:

```text
.github/workflows/ci.yml
```

It performs:

- Python environment setup.
- Dependency installation.
- Ruff linting.
- Pytest unit testing.

The workflow runs on configured push and pull request events.

A successful CI run confirms Python code quality and unit test execution, not successful deployment of cloud infrastructure.

## 15. Deployment Acceptance Criteria

Before declaring a deployment operational, verify:

- AWS authentication succeeds.
- Source files and manifests exist in S3.
- Databricks source files are staged correctly.
- Bronze, Silver and Gold tables are populated.
- Workflow execution succeeds.
- Pipeline audit records are generated.
- Data quality results are available.
- Slack notifications are received.
- Power BI values reconcile with Gold data.
- GitHub Actions passes.

Any deferred functionality must be documented separately and must not be represented as successfully deployed.