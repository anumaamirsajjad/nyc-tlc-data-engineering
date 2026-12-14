# NYC TLC Data Engineering — Cost Estimation

## 1. Infrastructure Usage

The project processes January and February 2025 Yellow Taxi records.

| Metric | Value |
|---|---:|
| Raw trip records | 7,052,769 |
| Gold trip records | 7,052,150 |
| Quarantined records | 619 |
| Raw Parquet storage | Approximately 119.5 MB |
| Processing frequency | Monthly |
| AWS region | ap-southeast-2 |

## 2. Estimated Monthly Costs

The following estimates represent a small-scale development environment in USD.

| Service | Estimated Monthly Cost |
|---|---:|
| Amazon S3 storage | $0.004 |
| S3 API requests | $0.01–$0.05 |
| AWS IAM | $0 |
| AWS data transfer | $0–$0.02 |
| Databricks Free Edition | $0 |
| GitHub Actions within free allowance | $0 |
| Slack within free plan | $0 |
| Power BI Desktop | $0 |
| Local Python execution | $0 additional cloud cost |
| Estimated total | $0.014–$0.074 |

These are illustrative estimates, not actual billing records. Current regional pricing, request volumes, object versions, account allowances and data transfer usage may affect actual costs.

## 3. Amazon S3 Storage Calculation

Assumed storage price: $0.025 per GB per month.

Raw source storage: approximately 0.1195 GB.

Estimated monthly raw storage cost:

0.1195 × $0.025 = $0.00299

A rounded storage allowance of $0.004 is included for small reference files and manifests.

Additional object versions and historical datasets will increase storage consumption.

## 4. Databricks Compute

The project uses Databricks Free Edition and serverless compute.

No paid Databricks compute expenditure is assumed.

Free Edition is subject to usage quotas and platform restrictions.

In a paid production environment, compute costs would depend on:

- Databricks Unit consumption.
- Processing duration.
- Compute configuration.
- SQL Warehouse usage.
- Workflow execution frequency.
- Data volume.
- Applicable cloud infrastructure charges.

## 5. Cost Optimization Measures

| Optimization | Benefit |
|---|---|
| Parquet file format | Reduces storage and data transfer requirements. |
| Auto Loader incremental ingestion | Avoids unnecessary full-source reprocessing. |
| Checksum-based duplicate detection | Prevents redundant uploads. |
| Delta source-period replacement | Limits reprocessing to affected periods. |
| AvailableNow trigger | Processes available files without continuous streaming. |
| Serverless compute | Avoids maintaining dedicated always-on clusters. |
| Power BI Import mode | Reduces repeated Databricks queries during report interaction. |
| Monthly batch processing | Avoids unnecessary continuous execution. |
| Local Python ingestion | Avoids dedicated AWS compute infrastructure. |
| S3 multipart lifecycle rule | Removes abandoned multipart uploads. |

## 6. Unused Infrastructure

The project does not require dedicated instances or deployments of:

- Amazon EC2
- AWS Lambda
- Amazon ECS
- Amazon EMR
- Amazon Redshift
- AWS Glue
- AWS Step Functions

These services were not provisioned because they were unnecessary for the implemented architecture.

## 7. Resource Management

To minimize unnecessary expenditure:

- Stop active compute when it is no longer required, where applicable.
- Avoid continuously running SQL Warehouses.
- Keep unnecessary workflow schedules paused.
- Monitor AWS billing and storage consumption.
- Review retained S3 object versions.
- Avoid unnecessary historical data duplication.
- Execute historical backfills only when required.

## 8. Limitations

The estimated cost applies to the small-scale learning environment.

It does not represent a production-scale deployment or verified AWS billing statement.

Local electricity, internet connectivity, hardware and potential paid subscription costs are excluded.

Production deployment would require a separate cost assessment based on actual workload measurements and current service pricing.