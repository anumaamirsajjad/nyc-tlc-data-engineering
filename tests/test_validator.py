import unittest
import tempfile
import hashlib

from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from ingestion.validator import (
    validate_file,
    FileValidationError
)


class TestValidator(unittest.TestCase):

    # ======================================
    # COMMON TEST ENVIRONMENT
    # ======================================

    def setUp(self):

        # Create a temporary directory for test files.
        self.temp_directory = tempfile.TemporaryDirectory()

        self.test_dir = Path(
            self.temp_directory.name
        )

        # Automatically delete temporary files
        # after each test.
        self.addCleanup(
            self.temp_directory.cleanup
        )

        self.file_path = (
            self.test_dir / "test.parquet"
        )

        # Create a small dataset containing all
        # required Yellow Taxi columns.
        self.valid_table = pa.table({

            "VendorID": pa.array(
                [1, 2], type=pa.int32()
            ),

            "tpep_pickup_datetime": pa.array(
                [1735689600000000, 1735693200000000],
                type=pa.timestamp("us")
            ),

            "tpep_dropoff_datetime": pa.array(
                [1735690200000000, 1735693800000000],
                type=pa.timestamp("us")
            ),

            "passenger_count": pa.array(
                [1, 2], type=pa.int64()
            ),

            "trip_distance": [2.5, 4.2],

            "PULocationID": pa.array(
                [100, 101], type=pa.int32()
            ),

            "DOLocationID": pa.array(
                [102, 103], type=pa.int32()
            ),

            "payment_type": pa.array(
                [1, 2], type=pa.int64()
            ),

            "fare_amount": [12.0, 18.0],

            "tip_amount": [2.0, 0.0],

            "total_amount": [16.0, 21.0]
        })


    # ======================================
    # TEST 1: VALID PARQUET FILE
    # ======================================

    def test_valid_file(self):

        # Write a genuine Parquet file.
        pq.write_table(
            self.valid_table,
            self.file_path
        )

        # Execute the actual validation function.
        result = validate_file(
            self.file_path,
            "yellow"
        )

        self.assertEqual(
            result["validation_status"],
            "SUCCESS"
        )

        self.assertEqual(result["row_count"], 2)

        self.assertEqual(result["column_count"], 11)

        self.assertEqual(
            result["file_size_bytes"],
            self.file_path.stat().st_size
        )

        # Independently calculate the checksum.
        expected_checksum = hashlib.sha256(
            self.file_path.read_bytes()
        ).hexdigest()

        self.assertEqual(
            result["checksum_sha256"],
            expected_checksum
        )


    # ======================================
    # TEST 2: MISSING FILE
    # ======================================

    def test_missing_file(self):

        # No file is created.
        with self.assertRaises(FileValidationError):

            validate_file(
                self.file_path,
                "yellow"
            )


    # ======================================
    # TEST 3: EMPTY FILE
    # ======================================

    def test_empty_file(self):

        # Create a file containing zero bytes.
        self.file_path.touch()

        with self.assertRaises(FileValidationError):

            validate_file(
                self.file_path,
                "yellow"
            )


    # ======================================
    # TEST 4: INCORRECT FILE FORMAT
    # ======================================

    def test_invalid_format(self):

        csv_path = self.test_dir / "test.csv"

        csv_path.write_text(
            "VendorID,trip_distance\n1,2.5",
            encoding="utf-8"
        )

        with self.assertRaises(FileValidationError):

            validate_file(
                csv_path,
                "yellow"
            )


    # ======================================
    # TEST 5: CORRUPTED PARQUET FILE
    # ======================================

    def test_corrupted_file(self):

        # The extension is Parquet, but the
        # actual contents are invalid.
        self.file_path.write_bytes(
            b"This is not valid Parquet data"
        )

        with self.assertRaises(FileValidationError):

            validate_file(
                self.file_path,
                "yellow"
            )


    # ======================================
    # TEST 6: MISSING REQUIRED COLUMN
    # ======================================

    def test_missing_required_column(self):

        # Remove a mandatory business column.
        invalid_table = self.valid_table.drop(
            ["fare_amount"]
        )

        pq.write_table(
            invalid_table,
            self.file_path
        )

        with self.assertRaisesRegex(
            FileValidationError,
            "Missing required columns"
        ):

            validate_file(
                self.file_path,
                "yellow"
            )


    # ======================================
    # TEST 7: INCOMPATIBLE DATA TYPE
    # ======================================

    def test_incompatible_column_type(self):

        # Find the trip_distance column position.
        column_index = (
            self.valid_table.schema.get_field_index(
                "trip_distance"
            )
        )

        # Replace numeric distances with strings.
        invalid_table = self.valid_table.set_column(
            column_index,
            "trip_distance",
            pa.array(["unknown", "invalid"])
        )

        pq.write_table(
            invalid_table,
            self.file_path
        )

        with self.assertRaisesRegex(
            FileValidationError,
            "Incompatible data type"
        ):

            validate_file(
                self.file_path,
                "yellow"
            )


    # ======================================
    # TEST 8: ZERO RECORDS
    # ======================================

    def test_zero_records(self):

        # Preserve the schema but remove all rows.
        empty_table = self.valid_table.slice(0, 0)

        pq.write_table(
            empty_table,
            self.file_path
        )

        with self.assertRaisesRegex(
            FileValidationError,
            "contains no records"
        ):

            validate_file(
                self.file_path,
                "yellow"
            )


    # ======================================
    # TEST 9: ADDITIONAL COLUMN
    # ======================================

    def test_additional_column(self):

        # Simulate the source introducing a new column.
        extended_table = (
            self.valid_table.append_column(
                "new_source_column",
                pa.array([10.0, 20.0])
            )
        )

        pq.write_table(
            extended_table,
            self.file_path
        )

        result = validate_file(
            self.file_path,
            "yellow"
        )

        # Additional columns should not cause failure.
        self.assertEqual(
            result["validation_status"],
            "SUCCESS"
        )

        self.assertEqual(
            result["column_count"],
            12
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)