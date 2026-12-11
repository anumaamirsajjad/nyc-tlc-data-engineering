import io
import json
import unittest
from unittest.mock import Mock, patch

from botocore.exceptions import ClientError

from ingestion.idempotency import check_idempotency
from ingestion.s3_client import build_s3_key


class TestIdempotency(unittest.TestCase):

    # ======================================
    # COMMON TEST CONFIGURATION
    # ======================================

    def setUp(self):

        self.dataset = "yellow"
        self.year = 2025
        self.month = 1

        self.checksum = "a" * 64

        self.object_key = build_s3_key(
            self.dataset,
            self.year,
            self.month
        )

        # Simulate metadata returned by validator.py.
        self.validation_metadata = {
            "validation_status": "SUCCESS",
            "checksum_sha256": self.checksum,
            "file_size_bytes": 1000
        }

        # Simulate metadata of an existing S3 object.
        self.existing_object = {
            "ContentLength": 1000,
            "Metadata": {
                "checksum-sha256": self.checksum
            },
            "ETag": '"test-etag"',
            "VersionId": "test-version"
        }

        # Simulate an existing successful manifest.
        self.successful_manifest = {
            "run_id": "previous-run",
            "dataset": "yellow",
            "source_period": "2025-01",
            "status": "SUCCESS",
            "checksum_sha256": self.checksum,
            "s3_object_key": self.object_key,
            "version_id": "test-version"
        }

        # Create a simulated S3 client.
        self.s3 = Mock()

        self.s3.head_object.return_value = (
            self.existing_object
        )

        # Replace the real S3 client factory.
        patcher = patch(
            "ingestion.idempotency.create_s3_client",
            return_value=self.s3
        )

        patcher.start()

        self.addCleanup(patcher.stop)

        # Simulate S3 manifest listing.
        self.paginator = Mock()

        self.s3.get_paginator.return_value = (
            self.paginator
        )

        self.paginator.paginate.return_value = [
            {
                "Contents": [
                    {
                        "Key": (
                            "manifests/yellow/"
                            "year=2025/month=01/"
                            "run_previous.json"
                        )
                    }
                ]
            }
        ]

        # Simulate reading the manifest from S3.
        self.s3.get_object.return_value = {
            "Body": io.BytesIO(
                json.dumps(
                    self.successful_manifest
                ).encode("utf-8")
            )
        }


    # ======================================
    # HELPER: EXECUTE IDEMPOTENCY CHECK
    # ======================================

    def run_check(self):

        return check_idempotency(
            self.dataset,
            self.year,
            self.month,
            self.validation_metadata
        )


    # ======================================
    # TEST 1: NEW SOURCE FILE
    # ======================================

    def test_new_file(self):

        # Simulate an object that does not exist.
        self.s3.head_object.side_effect = ClientError(
            {
                "Error": {
                    "Code": "404",
                    "Message": "Not Found"
                }
            },
            "HeadObject"
        )

        result = self.run_check()

        self.assertEqual(
            result["action"],
            "UPLOAD"
        )

        self.assertEqual(
            result["object_key"],
            self.object_key
        )

        # No manifest search is necessary.
        self.s3.get_paginator.assert_not_called()


    # ======================================
    # TEST 2: IDENTICAL SOURCE FILE
    # ======================================

    def test_duplicate_file(self):

        result = self.run_check()

        self.assertEqual(
            result["action"],
            "SKIP"
        )

        self.assertEqual(
            result["existing_run_id"],
            "previous-run"
        )

        self.assertEqual(
            result["upload_metadata"]["upload_status"],
            "EXISTING_VERIFIED"
        )


    # ======================================
    # TEST 3: MISSING SUCCESSFUL MANIFEST
    # ======================================

    def test_missing_manifest(self):

        # Existing object is valid, but no manifest
        # exists for the corresponding source period.
        self.paginator.paginate.return_value = [
            {"Contents": []}
        ]

        result = self.run_check()

        self.assertEqual(
            result["action"],
            "RECONCILE"
        )

        self.assertEqual(
            result["upload_metadata"]["upload_status"],
            "EXISTING_VERIFIED"
        )


    # ======================================
    # TEST 4: CORRECTED SOURCE FILE
    # ======================================

    def test_changed_checksum(self):

        # Simulate different source contents.
        self.validation_metadata["checksum_sha256"] = (
            "b" * 64
        )

        result = self.run_check()

        self.assertEqual(
            result["action"],
            "CORRECTION_REQUIRED"
        )

        self.assertEqual(
            result["local_checksum"],
            "b" * 64
        )

        self.assertEqual(
            result["remote_checksum"],
            self.checksum
        )


    # ======================================
    # TEST 5: MISSING REMOTE CHECKSUM
    # ======================================

    def test_missing_checksum(self):

        # Remove checksum metadata from S3 object.
        self.existing_object["Metadata"] = {}

        result = self.run_check()

        self.assertEqual(
            result["action"],
            "REVIEW_REQUIRED"
        )


    # ======================================
    # TEST 6: FILE SIZE MISMATCH
    # ======================================

    def test_file_size_mismatch(self):

        # Same checksum metadata but different size.
        self.existing_object["ContentLength"] = 2000

        result = self.run_check()

        self.assertEqual(
            result["action"],
            "REVIEW_REQUIRED"
        )


    # ======================================
    # TEST 7: S3 PERMISSION FAILURE
    # ======================================

    def test_permission_denied(self):

        self.s3.head_object.side_effect = ClientError(
            {
                "Error": {
                    "Code": "AccessDenied",
                    "Message": "Permission denied"
                }
            },
            "HeadObject"
        )

        # Permission failure must not be treated
        # as a missing object.
        with self.assertRaises(ClientError) as error:

            self.run_check()

        self.assertEqual(
            error.exception.response["Error"]["Code"],
            "AccessDenied"
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)