# Phase 9 — Slack Notifications and Monitoring

## 1. Objective

Implement pipeline monitoring and automated notifications for successful executions, failed executions and data-quality threshold breaches.

## 2. Slack Configuration

- Slack channel: `#nyc-tlc-pipeline-alerts`
- Slack application: NYC TLC Pipeline Monitor
- Integration method: Incoming Webhook
- Databricks notification destination: `nyc-tlc-slack-alerts`

## 3. Secret Management

The Slack webhook is stored securely using:

- Secret scope: `nyc_tlc_secrets`
- Secret key: `slack_webhook_url`

Webhook credentials must never be exposed in notebook outputs, source code or Git repositories.

## 4. Workflow Notifications

Workflow: `nyc_tlc_monthly_pipeline`

Native Databricks notifications are configured for successful and failed workflow executions.

The `final_notification` task uses the All Done dependency condition so that it can execute following upstream failures.

## 5. Pipeline Execution Summary

Notebook: `10_final_notification`

Audit source: `nyc_tlc.ops.pipeline_audit`

The notebook generates a summary containing:

- Dataset and source period
- Workflow run ID
- Recorded execution status and duration
- Successful, failed and unconfirmed tasks
- Silver and Gold output row counts
- Recorded failure details
- Workflow run URL

Window functions identify the latest recorded attempt of each task.

## 6. Data Quality Monitoring

Alert name: NYC TLC - Data Quality Alert

Source table: `nyc_tlc.ops.data_quality_results`

Trigger condition: `breached_checks > 0`

The alert identifies WARNING and FAIL results from the latest DQ execution within a 24-hour freshness window.

Proposed evaluation schedule: 20th of every month at 12:00 PM UTC.

## 7. Notification Testing

| Test | Expected outcome |
|---|---|
| February 2025 workflow execution | Success notification |
| Missing March 2025 source file | Failure notification |
| DQ threshold breach | Data-quality notification |

Retain actual workflow statuses and Slack screenshots as test evidence.

## 8. Troubleshooting

The SQL Alert initially encountered an INVALID_PARAMETER_VALUE error because the configured condition could not locate the expected result column.

The corrective action was to recreate the trigger condition using the query output column.

## 9. Implementation Limitations

Direct notebook-to-Slack webhook requests encountered network connectivity errors.

Native Databricks notification destinations were therefore used as an alternative delivery mechanism.

Detailed custom execution summaries are available in notebook outputs rather than directly inside Slack messages.

The SQL Alert uses time-based scheduling rather than an event-driven workflow dependency. Its freshness window may exclude delayed executions or manual backfills.

Audit records may be incomplete when tasks terminate before logging their final status. Databricks workflow run history remains the authoritative execution record.

The custom Slack message requirement is therefore partially implemented.

## 10. AWS Monitoring

CloudWatch monitoring was not implemented because the project does not deploy Lambda, ECS or EC2 pipeline execution components.

Databricks workflow monitoring, Delta audit tables and Slack notifications provide operational visibility.