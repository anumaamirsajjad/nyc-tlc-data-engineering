import hashlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from transfer.main import main


# Transfer orchestration: Proves the transfer runs in the correct order (download, verify, upload).
# Idempotency: Proves identical files are not uploaded again.
# Data integrity: Proves checksum and size mismatches are detected.
# Failure handling: Proves failed operations return exit code 1.
# Dependency protection: Proves a failed S3 download prevents the upload from happening.
# Resource cleanup: Proves temporary files are removed after the run.
class TestTransfer(unittest.TestCase):

    # ----------------------------------------
    # Prepare reusable test data
    # ----------------------------------------

    def setUp(self):

        # Create temporary local storage
        self.temp_dir = TemporaryDirectory()

        self.local_path = (
            Path(self.temp_dir.name) / "sample.parquet"
        )

        # Simulated file contents
        self.file_content = b"sample taxi data"

        self.local_path.write_bytes(
            self.file_content
        )

        # Calculate the expected checksum
        self.checksum = hashlib.sha256(
            self.file_content
        ).hexdigest()

        # Simulated S3 object metadata
        self.source_metadata = {
            "bucket": "test-bucket",
            "object_key": (
                "raw/yellow/year=2025/month=01/"
                "yellow_tripdata_2025-01.parquet"
            ),
            "version_id": "test-version",
            "file_size_bytes": len(self.file_content),
            "checksum_sha256": self.checksum,
            "local_path": str(self.local_path),
            "download_status": "SUCCESS"
        }

        # Simulated Databricks file metadata
        self.destination_metadata = SimpleNamespace(
            content_length=len(self.file_content)
        )

        # Mock Databricks SDK client
        self.client = MagicMock()

        self.client.current_user.me.return_value = (
            SimpleNamespace(
                user_name="test@example.com"
            )
        )

        # Simulated destination download
        self.client.files.download.side_effect = (
            lambda path: SimpleNamespace(
                contents=io.BytesIO(self.file_content)
            )
        )

        # Simulated command-line arguments
        self.arguments = [
            "main.py",
            "--dataset", "yellow",
            "--year", "2025",
            "--month", "1"
        ]

        # Mock external service operations
        self.start_patch(
            "transfer.main.create_databricks_client",
            return_value=self.client
        )
#temporarily replaces our actual S3 download function with a simulated function.
        self.mock_download = self.start_patch(
            "transfer.main.download_source_file",
            return_value=self.source_metadata
        )

        self.mock_metadata = self.start_patch(
            "transfer.main.get_file_metadata"
        )

        self.mock_upload = self.start_patch(
            "transfer.main.upload_file"
        )

        self.start_patch(
            "sys.argv",
            self.arguments
        )

        # Suppress application output during tests
        self.start_patch("builtins.print")


    # ----------------------------------------
    # Helper for starting and cleaning mocks
    # ----------------------------------------

    def start_patch(self, *args, **kwargs):

        patcher = patch(*args, **kwargs)

        mocked_object = patcher.start()

        self.addCleanup(patcher.stop)

        return mocked_object


    def tearDown(self):

        self.temp_dir.cleanup()


    # ----------------------------------------
    # Test 1: New file transfer
    # ----------------------------------------

    def test_successful_transfer(self):

        # First check: destination does not exist
        # Second check: uploaded file exists
        self.mock_metadata.side_effect = [
            None,
            self.destination_metadata
        ]

        result = main()

        self.assertEqual(result, 0)

        self.mock_upload.assert_called_once()

        self.assertFalse(
            self.local_path.exists()
        )


    # ----------------------------------------
    # Test 2: Identical duplicate
    # ----------------------------------------

    def test_duplicate_transfer_skipped(self):

        self.mock_metadata.return_value = (
            self.destination_metadata
        )

        result = main()

        self.assertEqual(result, 0)

        # No duplicate upload should occur
        self.mock_upload.assert_not_called()

        self.assertFalse(
            self.local_path.exists()
        )


    # ----------------------------------------
    # Test 3: Existing file checksum mismatch
    # ----------------------------------------

    def test_checksum_mismatch(self):

        self.mock_metadata.return_value = (
            self.destination_metadata
        )

        # Different contents with the same size
        corrupted_content = (
            b"x" * len(self.file_content)
        )

        self.client.files.download.side_effect = (
            lambda path: SimpleNamespace(
                contents=io.BytesIO(corrupted_content)
            )
        )

        result = main()

        self.assertEqual(result, 1)

        # Existing file must not be overwritten
        self.mock_upload.assert_not_called()


    # ----------------------------------------
    # Test 4: Destination size mismatch
    # ----------------------------------------

    def test_file_size_mismatch(self):

        self.mock_metadata.return_value = (
            SimpleNamespace(content_length=999)
        )

        result = main()

        self.assertEqual(result, 1)

        self.mock_upload.assert_not_called()


    # ----------------------------------------
    # Test 5: S3 download failure
    # ----------------------------------------

    def test_s3_download_failure(self):

        self.mock_download.side_effect = (
            ConnectionError("Simulated S3 failure")
        )

        result = main()

        self.assertEqual(result, 1)

        # Never upload when source download fails
        self.mock_upload.assert_not_called()


    # ----------------------------------------
    # Test 6: Databricks upload failure
    # ----------------------------------------

    def test_databricks_upload_failure(self):

        self.mock_metadata.return_value = None

        self.mock_upload.side_effect = (
            PermissionError(
                "Simulated Databricks permission failure"
            )
        )

        result = main()

        self.assertEqual(result, 1)

        self.mock_upload.assert_called_once()

        # Temporary file should still be removed
        self.assertFalse(
            self.local_path.exists()
        )


    # ----------------------------------------
    # Test 7: Verification failure after upload
    # ----------------------------------------

    def test_post_upload_verification_failure(self):

        self.mock_metadata.side_effect = [
            None,
            self.destination_metadata
        ]

        corrupted_content = (
            b"x" * len(self.file_content)
        )

        self.client.files.download.side_effect = (
            lambda path: SimpleNamespace(
                contents=io.BytesIO(corrupted_content)
            )
        )

        result = main()

        # Upload occurred but verification failed
        self.mock_upload.assert_called_once()

        self.assertEqual(result, 1)

        self.assertFalse(
            self.local_path.exists()
        )


if __name__ == "__main__":

    unittest.main()