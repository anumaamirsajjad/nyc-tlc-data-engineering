import unittest

from pathlib import Path
from unittest.mock import patch

import requests

from botocore.exceptions import ClientError

from ingestion.main import main
from ingestion.validator import FileValidationError


class TestIngestionApplication(unittest.TestCase):

    # ======================================
    # COMMON TEST CONFIGURATION
    # ======================================

    def setUp(self):

        # Simulate valid command-line arguments.
        self.arguments = [
            "ingestion.main",
            "--dataset", "yellow",
            "--year", "2025",
            "--month", "1"
        ]

        # Simulated downloaded file path.
        self.file_path = Path(
            "data/downloads/yellow_tripdata_2025-01.parquet"
        )

        # Simulated successful validation metadata.
        self.validation_metadata = {
            "filename": self.file_path.name,
            "file_size_bytes": 59158238,
            "row_count": 3475226,
            "column_count": 20,
            "checksum_sha256": "a" * 64,
            "validation_status": "SUCCESS"
        }

        # Simulated existing S3 object metadata.
        self.upload_metadata = {
            "object_key": (
                "raw/yellow/year=2025/month=01/"
                "yellow_tripdata_2025-01.parquet"
            ),
            "s3_uri": (
                "s3://test-bucket/raw/yellow/"
                "year=2025/month=01/"
                "yellow_tripdata_2025-01.parquet"
            ),
            "file_size_bytes": 59158238,
            "checksum_sha256": "a" * 64,
            "etag": "test-etag",
            "version_id": "test-version",
            "upload_status": "EXISTING_VERIFIED"
        }

        # Mock external operations so tests do not
        # make actual HTTP or AWS requests.

        dependencies = {
            "download_file": self.file_path,
            "validate_file": self.validation_metadata,
            "check_idempotency": {
                "action": "SKIP",
                "reason": "Identical file already ingested.",
                "object_key": self.upload_metadata[
                    "object_key"
                ],
                "existing_run_id": "previous-run",
                "upload_metadata": self.upload_metadata
            },
            "upload_file": None,
            "save_manifest": "s3://test-bucket/manifest.json",
            "save_manifest_locally": Path(
                "data/failed_manifests/test.json"
            )
        }

        self.mocks = {}

        for function_name, return_value in dependencies.items():

            patcher = patch(
                f"ingestion.main.{function_name}",
                return_value=return_value
            )

            self.mocks[function_name] = patcher.start()

            # Automatically restore the real function
            # after each test finishes.
            self.addCleanup(patcher.stop)


    # ======================================
    # HELPER: EXECUTE MAIN APPLICATION
    # ======================================

    def run_application(self):

        with patch("sys.argv", self.arguments):

            return main()


    # ======================================
    # TEST 1: INVALID PARAMETERS
    # ======================================

    def test_invalid_parameters(self):

        # Month 13 is invalid.
        self.arguments[-1] = "13"

        with self.assertRaises(SystemExit) as error:

            self.run_application()

        self.assertEqual(
            error.exception.code,
            2
        )

        # No download or upload should occur.
        self.mocks["download_file"].assert_not_called()

        self.mocks["upload_file"].assert_not_called()


    # ======================================
    # TEST 2: SOURCE UNAVAILABLE
    # ======================================

    def test_source_unavailable(self):

        # Simulate a download failure after the
        # source module has exhausted its retries.

        self.mocks["download_file"].side_effect = (
            requests.exceptions.ConnectionError(
                "Simulated source unavailable"
            )
        )

        exit_code = self.run_application()

        self.assertEqual(exit_code, 1)

        # Validation and upload must not execute.
        self.mocks["validate_file"].assert_not_called()

        self.mocks["upload_file"].assert_not_called()

        # Retrieve the generated manifest.
        manifest = self.mocks[
            "save_manifest"
        ].call_args.args[0]

        self.assertEqual(
            manifest["status"],
            "FAILED"
        )

        self.assertEqual(
            manifest["last_processing_stage"],
            "DOWNLOAD"
        )


    # ======================================
    # TEST 3: CORRUPTED SOURCE FILE
    # ======================================

    def test_corrupted_file(self):

        # Simulate a Parquet validation failure.
        self.mocks["validate_file"].side_effect = (
            FileValidationError(
                "Simulated corrupted Parquet file"
            )
        )

        exit_code = self.run_application()

        self.assertEqual(exit_code, 1)

        # Invalid files must not reach idempotency
        # checking or raw S3 upload.

        self.mocks[
            "check_idempotency"
        ].assert_not_called()

        self.mocks["upload_file"].assert_not_called()

        manifest = self.mocks[
            "save_manifest"
        ].call_args.args[0]

        self.assertEqual(
            manifest["status"],
            "FAILED"
        )

        self.assertEqual(
            manifest["run_type"],
            "VALIDATION_FAILURE"
        )


    # ======================================
    # TEST 4: S3 PERMISSION FAILURE
    # ======================================

    def test_s3_permission_failure(self):

        # Simulate a new file requiring upload.
        self.mocks["check_idempotency"].return_value = {
            "action": "UPLOAD",
            "reason": "Object does not exist in S3.",
            "object_key": self.upload_metadata[
                "object_key"
            ]
        }

        # Simulate an AWS AccessDenied response.
        self.mocks["upload_file"].side_effect = (
            ClientError(
                {
                    "Error": {
                        "Code": "AccessDenied",
                        "Message": "Simulated permission failure"
                    }
                },
                "PutObject"
            )
        )

        exit_code = self.run_application()

        self.assertEqual(exit_code, 1)

        manifest = self.mocks[
            "save_manifest"
        ].call_args.args[0]

        self.assertEqual(
            manifest["status"],
            "FAILED"
        )

        self.assertEqual(
            manifest["last_processing_stage"],
            "S3_UPLOAD"
        )

        self.assertIn(
            "AccessDenied",
            manifest["error_message"]
        )


    # ======================================
    # TEST 5: MANIFEST PERSISTENCE FAILURE
    # ======================================

    def test_manifest_persistence_failure(self):

        # Simulate S3 manifest persistence failure.
        self.mocks["save_manifest"].side_effect = (
            ConnectionError(
                "Simulated S3 connection failure"
            )
        )

        exit_code = self.run_application()

        # The overall application must fail.
        self.assertEqual(exit_code, 1)

        # Local fallback must execute exactly once.
        self.mocks[
            "save_manifest_locally"
        ].assert_called_once()

        fallback_manifest = self.mocks[
            "save_manifest_locally"
        ].call_args.args[0]

        # Preserve the original ingestion outcome.
        self.assertEqual(
            fallback_manifest["status"],
            "SKIPPED"
        )

        self.assertEqual(
            fallback_manifest["manifest_persistence"],
            "S3_UNCONFIRMED"
        )


    # ======================================
    # TEST 6: DUPLICATE FILE
    # ======================================

    def test_duplicate_file(self):

        exit_code = self.run_application()

        self.assertEqual(exit_code, 0)

        # Duplicate files must not be uploaded again.
        self.mocks["upload_file"].assert_not_called()

        manifest = self.mocks[
            "save_manifest"
        ].call_args.args[0]

        self.assertEqual(
            manifest["status"],
            "SKIPPED"
        )

        self.assertEqual(
            manifest["idempotency_action"],
            "SKIP"
        )


# ==========================================
# EXECUTE UNIT TESTS
# ==========================================

if __name__ == "__main__":

    unittest.main(verbosity=2)