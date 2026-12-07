# Phase 2 — AWS Infrastructure and S3 Data Lake

## 1. Project Overview

**Project:** NYC TLC End-to-End Data Engineering Platform

**Environment:** Development

**Cloud provider:** Amazon Web Services (AWS)

**AWS account plan:** Free account plan

**Databricks environment:** Free Edition

### Objective

Establish a secure, scalable and organized cloud storage infrastructure for ingesting NYC Taxi and Limousine Commission (TLC) source data.

Amazon S3 serves as the permanent raw data landing zone, while AWS IAM provides controlled access to the storage infrastructure.

The infrastructure is designed to support incremental ingestion, data traceability, failure recovery and downstream data processing.

## 2. AWS Services Used

| Service | Purpose |
|---|---|
| Amazon S3 | Store raw datasets, reference files, manifests and quarantined files |
| AWS IAM | Manage identities, roles and least-privilege permissions |
| AWS STS | Generate temporary credentials through role assumption |
| AWS CLI | Test authentication and S3 permissions |
| Boto3 | Enable programmatic interaction with AWS |
| AWS CloudTrail | Investigate AWS API activity and authentication issues |

Additional infrastructure such as EC2, load balancers, NAT gateways and managed Airflow was not deployed because it was unnecessary for the current development architecture.

## 3. S3 Bucket Configuration

| Configuration | Selected value |
|---|---|
| Bucket name | nyc-tlc-data-dev-4827 |
| AWS region | Asia Pacific (Sydney) |
| Region code | ap-southeast-2 |
| Bucket type | General purpose |
| Object ownership | Bucket owner enforced |
| ACLs | Disabled |
| Block Public Access | Enabled |
| Default encryption | SSE-S3 |
| Bucket versioning | Enabled |
| Object Lock | Disabled |
| Environment | Development |

### 3.1 Region Selection

The S3 bucket was created in the Asia Pacific (Sydney) region.

Region selection affects network latency, data transfer costs, service availability and data residency.

For future production deployments, the storage and processing regions should be aligned where possible.

### 3.2 Bucket Naming Convention

The bucket follows the naming convention:

`<project>-<purpose>-<environment>-<unique-id>`

The selected name is:

`nyc-tlc-data-dev-4827`

The unique identifier helps satisfy the global uniqueness requirement for general-purpose S3 bucket names.

## 4. S3 Data Lake Structure

```text
nyc-tlc-data-dev-4827/
│
├── raw/
│   ├── yellow/
│   ├── green/
│   ├── fhv/
│   └── fhvhv/
│
├── reference/
│   └── taxi_zones/
│
├── manifests/
├── quarantine/
└── archive/
```

### 4.1 Raw Data

The raw prefix stores original NYC TLC source files without applying business transformations.

Separate prefixes are maintained for different taxi datasets because their source schemas may differ.

Yellow Taxi is the initial implementation scope. Other datasets will be integrated after the first complete pipeline is validated.

### 4.2 Reference Data

The reference prefix stores supporting datasets, including the Taxi Zone lookup file.

This dataset will be used to translate pickup and drop-off location identifiers into meaningful borough and zone names.

### 4.3 Manifests

The manifests prefix will store ingestion metadata, including:

- Dataset name
- Source period
- Source URL
- S3 object key
- File size
- Checksum or relevant object identifier
- Ingestion timestamp
- Ingestion status

Manifests support auditing, traceability, idempotency and failure recovery.

The manifest-generation logic will be implemented in Phase 3.

### 4.4 Quarantine

The quarantine prefix is reserved for source files that fail ingestion-level validation and need investigation.

Record-level data-quality quarantine will be implemented separately during downstream processing.

### 4.5 Archive

The archive prefix is reserved for historical or superseded files that may require separate retention or recovery handling.

No automatic archival process has been implemented at this stage.

## 5. Partitioning Strategy

Source files will be organized using dataset type, source year and source month.

Planned object key:

```text
raw/yellow/year=2025/month=01/yellow_tripdata_2025-01.parquet
```

This follows a Hive-style partition naming convention.

### Benefits

- Easier discovery of monthly source files.
- Efficient historical backfills.
- Simplified dataset organization.
- Improved operational traceability.
- Potential partition pruning when supported by downstream readers.

The partition values represent the published source file period, not necessarily the actual trip date of every record.

This distinction is important because source profiling identified records with pickup timestamps outside the expected source month.

Partition directories will be generated programmatically during Phase 3.

## 6. S3 Security Configuration

### 6.1 Block Public Access

All four S3 Block Public Access settings were configured to prevent unintended public access.

Although the original NYC TLC dataset is publicly available, the project bucket is treated as private infrastructure.

Public access is unnecessary because authorized applications access the bucket through IAM permissions.

### 6.2 Object Ownership

Bucket owner enforced object ownership was selected.

Access Control Lists are disabled, and access is managed through IAM and applicable bucket policies.

This simplifies permission management and reduces the risk of conflicting access-control mechanisms.

### 6.3 Default Encryption

Server-Side Encryption with Amazon S3 managed keys (SSE-S3) was selected.

S3 automatically encrypts objects at rest.

SSE-S3 was selected instead of customer-managed AWS KMS keys because the current project does not require custom encryption-key administration.

HTTPS is used for data transfers to protect data in transit.

### 6.4 Versioning

S3 bucket versioning was enabled to support recovery from accidental overwrites and deletions.

When an object is replaced, S3 can retain the previous version.

Versioning supports recovery when NYC TLC publishes corrected monthly files.

However, versioning increases storage consumption because multiple object versions may be retained.

Versioning does not replace ingestion-level idempotency or downstream reprocessing logic.

### 6.5 Object Lock

Object Lock was not enabled because the project does not currently require immutable regulatory retention or write-once-read-many storage.

## 7. IAM Architecture

The project follows the principle of least privilege.

Separate identities and roles were created for ingestion and downstream Databricks access.

| IAM resource | Purpose |
|---|---|
| nyc-tlc-ingestion-user | Base programmatic identity for local Python |
| nyc-tlc-ingestion-role | Temporary authorized access to approved S3 prefixes |
| nyc-tlc-ingestion-policy | Defines ingestion-related S3 permissions |
| nyc-tlc-databricks-role | Intended read-only access for Databricks |
| nyc-tlc-databricks-policy | Defines approved Databricks S3 permissions |

### 7.1 Ingestion Authentication Flow

```text
Local Python Application
          |
          v
AWS IAM Ingestion User
          |
          v
AWS STS AssumeRole
          |
          v
Temporary Role Credentials
          |
          v
Amazon S3
```

The IAM ingestion user provides the initial authentication mechanism.

The user assumes the ingestion role through AWS STS.

AWS STS returns temporary credentials containing:

- Access key ID
- Secret access key
- Session token
- Expiration timestamp

The application uses these temporary credentials to perform authorized S3 operations.

The base IAM access key is stored in the local AWS credentials configuration and is not embedded in application code.

### 7.2 Why Role-Based Authentication?

Role-based authentication provides:

- Temporary operational credentials.
- Separation between identity and permissions.
- Centralized permission management.
- Reduced exposure of direct S3 permissions.
- Easier permission auditing.

The base IAM user's long-lived credentials must still be protected because they can be used to assume the authorized role.

### 7.3 Ingestion Role Trust Policy

The ingestion role trusts the following IAM identity:

`arn:aws:iam::181261139265:user/nyc-tlc-ingestion-user`

The permitted trust action is:

`sts:AssumeRole`

The trust policy defines who can assume the role.

The permissions policy defines what the role can do after successful assumption.

### 7.4 Ingestion Permissions

The ingestion role has access to the following approved prefixes:

```text
raw/yellow/
reference/taxi_zones/
manifests/
quarantine/
```

| Permission | Purpose |
|---|---|
| s3:GetBucketLocation | Retrieve bucket region information |
| s3:ListBucket | List objects under approved prefixes |
| s3:GetObject | Read approved objects for validation and duplicate checks |
| s3:PutObject | Upload validated source files and metadata |
| s3:AbortMultipartUpload | Abort incomplete multipart uploads |

The role is not authorized to delete source objects or write to unrelated prefixes.

Permissions for Green Taxi, FHV and FHVHV datasets will be added when those datasets enter the implementation scope.

### 7.5 Databricks IAM Role

A separate role named `nyc-tlc-databricks-role` was created for intended Databricks access.

The role is designed to provide read-only access to:

```text
raw/yellow/
reference/taxi_zones/
```

The policy includes:

- s3:GetBucketLocation
- s3:ListBucket
- s3:GetObject
- sts:AssumeRole for the required self-assumption configuration

The role does not grant S3 object upload or deletion permissions.

The trust relationship was configured using the Unity Catalog IAM principal and the external ID generated by Databricks.

However, successful Databricks role assumption has not been established.

## 8. Local AWS Credential Configuration

AWS CLI named profiles were configured for local development.

| Profile | Purpose |
|---|---|
| nyc-tlc-base | Base IAM user authentication |
| nyc-tlc-ingestion | Role-based ingestion access |

The ingestion profile references the base profile and assumes the ingestion role.

AWS credentials are stored outside the Git repository in the local AWS configuration directory.

On Windows:

```text
%USERPROFILE%\.aws\credentials
%USERPROFILE%\.aws\config
```

Actual access keys, secret access keys and session tokens must never be included in project documentation or source control.

## 9. Lifecycle Management

An S3 lifecycle rule was configured with the following settings:

| Configuration | Value |
|---|---|
| Rule name | nyc-tlc-abort-incomplete-uploads |
| Scope | Entire bucket |
| Action | Abort incomplete multipart uploads |
| Duration | 7 days |

### 9.1 Purpose

Large Parquet files may be uploaded using multipart uploads.

If an upload is interrupted, incomplete uploaded parts can remain in S3 and consume storage.

The lifecycle rule automatically removes incomplete multipart uploads after seven days.

This reduces unnecessary storage consumption without deleting successfully uploaded objects.

### 9.2 Retention Strategy

No automatic expiration of completed raw files, manifests or previous object versions has been configured.

Source data will be retained during the project development period.

A formal production retention policy should be defined before introducing automatic object expiration or archival transitions.

## 10. Infrastructure Testing

### 10.1 AWS Identity Verification

The following command was used to verify role-based authentication:

```powershell
aws sts get-caller-identity --profile nyc-tlc-ingestion
```

The expected identity is an assumed-role session associated with `nyc-tlc-ingestion-role`.

### 10.2 Approved Prefix Testing

```powershell
aws s3 ls s3://nyc-tlc-data-dev-4827/raw/yellow/ --profile nyc-tlc-ingestion
```

```powershell
aws s3 ls s3://nyc-tlc-data-dev-4827/manifests/ --profile nyc-tlc-ingestion
```

These tests verified access to approved storage locations.

### 10.3 Unauthorized Prefix Testing

```powershell
aws s3 ls s3://nyc-tlc-data-dev-4827/raw/green/ --profile nyc-tlc-ingestion
```

The expected result is AccessDenied because Green Taxi is outside the current ingestion permission scope.

Negative permission tests were performed during setup. Final command outputs should be captured as configuration evidence.

### 10.4 Upload Testing

A small test file was uploaded to:

```text
manifests/_access_test/iam_test.txt
```

This test was performed to validate object upload permissions.

The access-test directory is not part of the production ingestion manifest structure and must be excluded from future manifest processing.

### 10.5 Boto3 Connectivity Testing

A local Python script was created:

`aws_connection_test.py`

The script used Boto3 to:

- Initialize an AWS session using the ingestion profile.
- Retrieve the authenticated AWS identity.
- List objects under the approved manifest prefix.

Local AWS connectivity was successfully established.

Final screenshots and command outputs remain to be collected.

## 11. Connectivity Issues and Troubleshooting

### 11.1 Databricks Unity Catalog Role Assumption

A Unity Catalog storage credential was created:

`nyc_tlc_s3_credential`

The storage credential referenced the dedicated Databricks IAM role.

The IAM trust relationship was configured with the Databricks Unity Catalog principal and generated external ID.

However, storage credential validation failed during the initial STS AssumeRole check.

Subsequent self-assumption and external-ID validation checks were skipped.

Successful direct S3 access through Unity Catalog was not established.

### 11.2 Automated External Location Setup

The automated Databricks S3 external location setup was attempted.

The AWS temporary delegation approval workflow redirected to the IAM Roles page without displaying the required approval interface.

The external location remained pending.

### 11.3 AWS Service Control Policy Restriction

During troubleshooting, an IAM login-profile diagnostic returned an explicit denial enforced by an AWS Organizations Service Control Policy.

Error category:

```text
AccessDenied
Explicit deny in a service control policy
```

Denied operation:

```text
iam:GetLoginProfile
```

This confirmed that the current AWS account has organization-level restrictions affecting certain IAM operations.

Attaching additional ordinary IAM permissions cannot override an explicit SCP denial.

This restriction is consistent with limitations encountered during account administration.

However, it does not independently establish the exact cause of the Databricks STS AssumeRole failure.

### 11.4 Direct Network Connectivity

Direct HTTP connectivity from Databricks to the regional S3 endpoint was tested.

The request failed with:

```text
ConnectionResetError(104)
```

An unsigned Boto3 request was also tested from Databricks.

The request failed with:

```text
ConnectionClosedError
```

The connection closed before a valid S3 response was received.

This indicates a network connectivity problem on the tested path.

Long-lived AWS credentials would not resolve this network failure.

### 11.5 Troubleshooting Conclusion

Local Python-to-S3 communication works.

Direct Databricks-to-S3 communication remains unresolved.

No account upgrade was performed, and no additional long-lived AWS credentials were generated for Databricks.

## 12. Proposed Alternative Integration

To continue development within the existing free account environments, a local Python transfer mechanism has been proposed.

```text
NYC TLC Source
       |
       v
Python Ingestion Application
       |
       v
Amazon S3
       |
       v
Local Python Transfer Application
(Boto3 + Databricks SDK)
       |
       v
Unity Catalog Managed Volume
       |
       v
Databricks Auto Loader
       |
       v
Bronze → Silver → Gold
```

### 12.1 Authentication

The proposed transfer application will use:

- Existing AWS role-based authentication for S3 access.
- Databricks Personal Access Token for Databricks API authentication.
- Databricks SDK for programmatic file uploads.

### 12.2 Databricks API Verification

A Personal Access Token was generated for local development.

The token is stored in a local `.env` file excluded from Git.

A Python connection test successfully authenticated with Databricks and retrieved the following available catalogs:

- workspace
- system
- samples

This confirms successful API authentication and catalog metadata access.

File upload through the Databricks Files API has not yet been validated.

### 12.3 Architectural Limitations

The proposed alternative introduces:

- An additional file-transfer step.
- Duplicate storage between S3 and Databricks.
- Dependency on the local execution environment.
- Additional transfer validation and retry requirements.
- Potential data transfer costs.

The managed volume will act as the immediate source for Auto Loader.

This is a deviation from the original project requirement for direct S3 access through a Unity Catalog external location.

The alternative must be validated and documented during Phase 4. It should not be represented as successful native S3 integration.

## 13. Security Practices

The following security practices apply throughout the project:

- Keep the S3 bucket private.
- Apply least-privilege IAM permissions.
- Use temporary role credentials for S3 operations.
- Never hardcode AWS credentials in Python or Databricks notebooks.
- Exclude the `.env` file from Git.
- Protect and rotate Databricks Personal Access Tokens.
- Avoid unnecessary administrator identities.
- Review unused IAM resources after troubleshooting.
- Do not expose credentials in screenshots, logs or documentation.
- Retain raw source data for recovery and traceability.

## 14. Cost Management

The infrastructure is designed to minimize unnecessary cloud expenditure.

Cost-control decisions include:

- Using the AWS Free account plan.
- Using Databricks Free Edition.
- Avoiding always-on AWS compute infrastructure.
- Using SSE-S3 instead of unnecessary customer-managed KMS keys.
- Aborting incomplete multipart uploads.
- Restricting the initial dataset scope to Yellow Taxi.
- Monitoring storage consumption caused by S3 versioning.

Potential costs include S3 storage, API requests, retained object versions and data transfers.

Free account usage limits and available credits must be monitored.

## 15. Security and Configuration Evidence

The following evidence will be collected in the `docs/evidence/` directory.

| Evidence file | Description |
|---|---|
| 01_s3_bucket_structure.png | Bucket and prefix structure |
| 02_block_public_access.png | Public access protection |
| 03_object_ownership.png | Bucket owner enforced configuration |
| 04_default_encryption.png | SSE-S3 configuration |
| 05_bucket_versioning.png | Versioning configuration |
| 06_lifecycle_rule.png | Multipart upload cleanup rule |
| 07a_ingestion_role_permissions.png | Ingestion role permissions |
| 07b_ingestion_role_trust.png | Ingestion role trust relationship |
| 08_ingestion_policy.png | Ingestion policy configuration |
| 09a_databricks_role_permissions.png | Databricks role permissions |
| 09b_databricks_role_trust.png | Databricks role trust relationship |
| 10_databricks_policy.png | Databricks read-only policy |
| 11_aws_cli_validation.png | Authentication and permission testing |
| 12_boto3_validation.png | Local Python connectivity |
| 13_databricks_connection_error.png | Direct integration limitation |
| 14_databricks_api_validation.png | Successful alternative API authentication |

Evidence collection is currently pending.

## 16. Phase 2 Completion Status

| Deliverable | Status |
|---|---|
| S3 bucket creation | Completed |
| Data lake prefix structure | Completed |
| S3 security configuration | Configured; final evidence pending |
| IAM ingestion identity | Completed |
| IAM ingestion role and policy | Completed |
| Databricks IAM role and policy | Created |
| Local AWS authentication | Successful |
| S3 permission testing | Performed; final evidence pending |
| Lifecycle management | Completed |
| Direct Databricks S3 integration | Unresolved; Phase 4 requirement |
| Alternative Databricks API authentication | Successful |
| Infrastructure documentation | Prepared |
| Security screenshots | Pending |

## 17. Conclusion

A secure AWS S3 landing zone has been established for the NYC TLC Data Engineering Platform.

The infrastructure provides organized storage, encryption, versioning, lifecycle management and role-based access for local Python ingestion.

The ingestion identity can communicate with S3 through the configured AWS role.

Direct Databricks-to-S3 integration remains unresolved. An alternative Python-based transfer mechanism has been identified, and Databricks API authentication has been successfully verified.

Final security evidence must still be collected.

The next implementation phase is the development of the reusable Python ingestion application, including source discovery, file validation, S3 uploads, retries, manifests, logging and idempotency.