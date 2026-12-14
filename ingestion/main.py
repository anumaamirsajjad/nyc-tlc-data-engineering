import argparse
import logging
import sys

from ingestion.config import SUPPORTED_DATASETS
from ingestion.idempotency import check_idempotency
from ingestion.logger import clear_run_context, configure_logging, set_run_context
from ingestion.manifest import (
    create_manifest,
    generate_run_id,
    get_utc_timestamp,
    save_manifest,
    save_manifest_locally,
)
from ingestion.s3_client import upload_file
from ingestion.source import download_file, validate_parameters
from ingestion.validator import FileValidationError, validate_file

logger = logging.getLogger("ingestion.main")


# ==========================================
# 1. COMMAND-LINE ARGUMENTS
# ==========================================

def parse_arguments():

    parser = argparse.ArgumentParser(
        description="NYC TLC monthly ingestion application"
    )

    parser.add_argument(
        "--dataset",
        choices=SUPPORTED_DATASETS,
        required=True
    )

    parser.add_argument(
        "--year",
        type=int,
        required=True
    )

    parser.add_argument(
        "--month",
        type=int,
        choices=range(1, 13),
        required=True
    )

    return parser.parse_args()


# ==========================================
# 2. MANIFEST PERSISTENCE
# ==========================================

def persist_manifest(manifest):

    # Attempt centralized persistence first.
    try:

        manifest_uri = save_manifest(manifest)

        return manifest_uri, True

    # Preserve the local fallback for any S3 persistence failure.
    except Exception as error:  # noqa: BLE001

        logger.error(
            "S3 manifest persistence could not be confirmed",
            extra={
                "event": "MANIFEST_FALLBACK_REQUIRED",
                "details": {
                    "error_type": type(error).__name__
                }
            }
        )

        # Preserve the original ingestion outcome.
        # Do not change SUCCESS into FAILED simply
        # because manifest persistence failed.
        fallback_manifest = dict(manifest)

        fallback_manifest["manifest_persistence"] = (
            "S3_UNCONFIRMED"
        )

        fallback_manifest["persistence_error_type"] = (
            type(error).__name__
        )

        # Attempt local persistence.
        try:

            local_path = save_manifest_locally(
                fallback_manifest
            )

            return str(local_path), False

        # Handle failure of the final persistence fallback.
        except Exception as local_error:  # noqa: BLE001

            logger.error(
                "Both manifest persistence methods failed",
                extra={
                    "event": "MANIFEST_PERSISTENCE_FAILED",
                    "details": {
                        "s3_error_type": type(error).__name__,
                        "local_error_type": type(
                            local_error
                        ).__name__
                    }
                }
            )

            return None, False


# ==========================================
# 3. MAIN APPLICATION
# ==========================================

def main():

    args = parse_arguments()

    dataset = args.dataset
    year = args.year
    month = args.month

    # Validate parameters before starting ingestion.
    try:

        validate_parameters(dataset, year, month)

    except ValueError as error:

        print(
            f"Invalid parameters: {error}",
            file=sys.stderr
        )

        return 2

    # Initialize structured logging.
    try:

        configure_logging()

    # Stop execution safely if logging initialization fails.
    except Exception as error:  # noqa: BLE001

        print(
            f"Logging initialization failed: "
            f"{type(error).__name__}",
            file=sys.stderr
        )

        return 1

    # Initialize execution identity.
    run_id = generate_run_id()

    started_at = get_utc_timestamp()

    context_token = set_run_context(
        run_id,
        dataset,
        year,
        month
    )

    # Initialize variables for failure handling.
    file_path = None
    validation_metadata = None
    upload_metadata = None
    decision = {}
    action = None
    reason = None
    status = "FAILED"
    run_type = "INGESTION_FAILURE"
    error_message = None

    # Track which operation is currently executing.
    stage = "INITIALIZATION"

    try:

        # ==================================
        # 4. EXECUTE INGESTION OPERATIONS
        # ==================================

        try:

            logger.info(
                "Ingestion application started",
                extra={
                    "event": "INGESTION_STARTED",
                    "details": {
                        "started_at": started_at
                    }
                }
            )

            logger.info(
                "Ingestion parameters validated",
                extra={
                    "event": "PARAMETERS_VALIDATED",
                    "details": {
                        "dataset": dataset,
                        "year": year,
                        "month": month
                    }
                }
            )

            # Download source file.
            stage = "DOWNLOAD"

            file_path = download_file(
                dataset,
                year,
                month
            )

            logger.info(
                "Source file available for validation",
                extra={
                    "event": "SOURCE_FILE_READY",
                    "details": {
                        "filename": file_path.name
                    }
                }
            )

            # Validate the downloaded file.
            stage = "VALIDATION"

            validation_metadata = validate_file(
                file_path,
                dataset
            )

            logger.info(
                "Source extraction and validation completed",
                extra={
                    "event": "SOURCE_PROCESSING_COMPLETED",
                    "details": validation_metadata
                }
            )

            # Determine whether upload is required.
            stage = "IDEMPOTENCY"

            decision = check_idempotency(
                dataset,
                year,
                month,
                validation_metadata
            )

            action = decision["action"]
            reason = decision["reason"]

            # ==============================
            # CASE 1: NEW SOURCE FILE
            # ==============================

            if action == "UPLOAD":

                stage = "S3_UPLOAD"

                logger.info(
                    "New source file requires upload",
                    extra={
                        "event": "UPLOAD_REQUIRED",
                        "details": {
                            "object_key": decision["object_key"]
                        }
                    }
                )

                upload_metadata = upload_file(
                    file_path,
                    dataset,
                    year,
                    month,
                    validation_metadata
                )

                status = "SUCCESS"
                run_type = "NEW_INGESTION"

            # ==============================
            # CASE 2: DUPLICATE FILE
            # ==============================

            elif action == "SKIP":

                upload_metadata = decision["upload_metadata"]

                status = "SKIPPED"
                run_type = "DUPLICATE_CHECK"

                logger.info(
                    "Duplicate upload prevented",
                    extra={
                        "event": "DUPLICATE_PREVENTED",
                        "details": {
                            "reason": reason,
                            "existing_run_id": decision.get(
                                "existing_run_id"
                            )
                        }
                    }
                )

            # ==============================
            # CASE 3: MISSING MANIFEST
            # ==============================

            elif action == "RECONCILE":

                upload_metadata = decision["upload_metadata"]

                status = "SUCCESS"
                run_type = "RECONCILIATION"

                logger.warning(
                    "Recovering missing ingestion manifest",
                    extra={
                        "event": "RECONCILIATION_REQUIRED",
                        "details": {
                            "reason": reason
                        }
                    }
                )

            # ==============================
            # CASE 4: SOURCE CORRECTION
            # ==============================

            elif action == "CORRECTION_REQUIRED":

                status = "FAILED"
                run_type = "CORRECTION_REVIEW"
                error_message = reason

                logger.warning(
                    "Source correction requires review",
                    extra={
                        "event": "SOURCE_CORRECTION_REQUIRED",
                        "details": {
                            "reason": reason
                        }
                    }
                )

            # ==============================
            # CASE 5: OBJECT REVIEW
            # ==============================

            elif action == "REVIEW_REQUIRED":

                status = "FAILED"
                run_type = "OBJECT_REVIEW"
                error_message = reason

                logger.error(
                    "Existing object requires manual review",
                    extra={
                        "event": "OBJECT_REVIEW_REQUIRED",
                        "details": {
                            "reason": reason
                        }
                    }
                )

            else:

                raise RuntimeError(
                    "Unexpected idempotency decision"
                )

        # ==================================
        # 5. HANDLE VALIDATION FAILURES
        # ==================================

        except FileValidationError as error:

            status = "FAILED"

            run_type = "VALIDATION_FAILURE"

            error_message = (
                "Source file failed validation. "
                "Raw upload prevented."
            )

            logger.error(
                error_message,
                extra={
                    "event": "INVALID_SOURCE_FILE",
                    "details": {
                        "stage": stage,
                        "error_type": type(error).__name__,
                        "filename": (
                            file_path.name
                            if file_path is not None
                            else None
                        )
                    }
                }
            )

        # ==================================
        # 6. HANDLE OTHER FAILURES
        # ==================================

        # Capture unexpected ingestion failures so that
        # failure manifests can still be generated.
        except Exception as error:  # noqa: BLE001

            status = "FAILED"

            run_type = "INGESTION_FAILURE"

            # Avoid recording unsanitized exception
            # messages that might contain secrets.
            error_message = (
                f"{stage} failed: "
                f"{type(error).__name__}"
            )

            error_details = {
                "stage": stage,
                "error_type": type(error).__name__
            }

            # Capture AWS error codes when available.
            response = getattr(error, "response", None)

            if isinstance(response, dict):

                aws_error_code = response.get(
                    "Error", {}
                ).get("Code")

                if aws_error_code:

                    error_details["aws_error_code"] = (
                        aws_error_code
                    )

                    error_message += f" ({aws_error_code})"

            logger.error(
                error_message,
                extra={
                    "event": "INGESTION_OPERATION_FAILED",
                    "details": error_details
                }
            )

        # ==================================
        # 7. CREATE FINAL MANIFEST
        # ==================================

        # Both successful and failed executions
        # reach this section.

        manifest = create_manifest(
            run_id=run_id,
            dataset=dataset,
            year=year,
            month=month,
            started_at=started_at,
            status=status,
            validation_metadata=validation_metadata,
            upload_metadata=upload_metadata,
            error_message=error_message
        )

        manifest["run_type"] = run_type

        manifest["idempotency_action"] = action

        manifest["idempotency_reason"] = reason

        manifest["existing_run_id"] = decision.get(
            "existing_run_id"
        )

        manifest["target_object_key"] = decision.get(
            "object_key"
        )

        manifest["last_processing_stage"] = stage

        # ==================================
        # 8. PERSIST MANIFEST
        # ==================================

        manifest_location, saved_to_s3 = persist_manifest(
            manifest
        )

        final_details = {
            "status": status,
            "run_type": run_type,
            "manifest_location": manifest_location,
            "manifest_saved_to_s3": saved_to_s3,
            "duration_seconds": manifest["duration_seconds"]
        }

        # A successful run requires both an
        # acceptable ingestion outcome and
        # confirmed centralized manifest persistence.

        if (
            status in ("SUCCESS", "SKIPPED")
            and saved_to_s3
        ):

            logger.info(
                "Ingestion application completed",
                extra={
                    "event": "INGESTION_COMPLETED",
                    "details": final_details
                }
            )

            return 0

        logger.error(
            "Ingestion execution unsuccessful",
            extra={
                "event": "INGESTION_FAILED",
                "details": final_details
            }
        )

        return 1

    # ======================================
    # 9. HANDLE FINALIZATION FAILURES
    # ======================================

    # Handle unexpected finalization failures and
    # return a nonzero application exit code.
    except Exception as error:  # noqa: BLE001

        logger.error(
            "Application finalization failed",
            extra={
                "event": "FINALIZATION_FAILED",
                "details": {
                    "error_type": type(error).__name__
                }
            }
        )

        return 1

    # ======================================
    # 10. CLEAR EXECUTION CONTEXT
    # ======================================

    finally:

        clear_run_context(context_token)


# ==========================================
# APPLICATION ENTRY POINT
# ==========================================

if __name__ == "__main__":

    sys.exit(main())