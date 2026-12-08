import unittest
import requests

from unittest.mock import Mock, patch

from ingestion.retry import execute_with_retry


class TestRetry(unittest.TestCase):

    # ======================================
    # TEST 1: SUCCESS WITHOUT RETRIES
    # ======================================

    @patch("ingestion.retry.time.sleep")
    def test_success_without_retry(self, mock_sleep):

        # Simulate an operation that succeeds immediately.
        operation = Mock(return_value="SUCCESS")

        result = execute_with_retry(operation)

        # Verify the returned result.
        self.assertEqual(result, "SUCCESS")

        # Operation should execute only once.
        operation.assert_called_once()

        # No waiting should occur.
        mock_sleep.assert_not_called()


    # ======================================
    # TEST 2: TRANSIENT CONNECTION FAILURE
    # ======================================

    @patch("ingestion.retry.time.sleep")
    def test_transient_failure_recovery(self, mock_sleep):

        # First two attempts fail.
        # Third attempt succeeds.

        operation = Mock(
            side_effect=[
                requests.exceptions.ConnectionError(
                    "Temporary connection failure"
                ),
                requests.exceptions.ConnectionError(
                    "Temporary connection failure"
                ),
                "SUCCESS"
            ]
        )

        result = execute_with_retry(operation)

        self.assertEqual(result, "SUCCESS")

        # Verify three total attempts.
        self.assertEqual(operation.call_count, 3)

        # Extract the actual backoff delays.
        delays = [
            call.args[0]
            for call in mock_sleep.call_args_list
        ]

        # Verify exponential backoff.
        self.assertEqual(delays, [2, 4])


    # ======================================
    # TEST 3: MAXIMUM RETRIES EXHAUSTED
    # ======================================

    @patch("ingestion.retry.time.sleep")
    def test_maximum_retries(self, mock_sleep):

        # Simulate a persistent timeout.
        operation = Mock(
            side_effect=requests.exceptions.Timeout(
                "Source unavailable"
            )
        )

        # The original exception must eventually
        # propagate to the calling application.
        with self.assertRaises(
            requests.exceptions.Timeout
        ):

            execute_with_retry(operation)

        # One initial attempt plus three retries.
        self.assertEqual(operation.call_count, 4)

        delays = [
            call.args[0]
            for call in mock_sleep.call_args_list
        ]

        self.assertEqual(delays, [2, 4, 8])


    # ======================================
    # TEST 4: PERMANENT HTTP FAILURE
    # ======================================

    @patch("ingestion.retry.time.sleep")
    def test_permanent_http_error(self, mock_sleep):

        # Create a simulated HTTP 404 response.
        response = requests.Response()

        response.status_code = 404

        error = requests.exceptions.HTTPError(
            "File not found",
            response=response
        )

        operation = Mock(side_effect=error)

        with self.assertRaises(
            requests.exceptions.HTTPError
        ):

            execute_with_retry(operation)

        # A permanent error must not be retried.
        operation.assert_called_once()

        mock_sleep.assert_not_called()


    # ======================================
    # TEST 5: HTTP RATE LIMIT HANDLING
    # ======================================

    @patch("ingestion.retry.time.sleep")
    def test_rate_limit_retry_after(self, mock_sleep):

        # Create a simulated HTTP 429 response.
        response = requests.Response()

        response.status_code = 429

        # Source requests a 30-second waiting period.
        response.headers["Retry-After"] = "30"

        error = requests.exceptions.HTTPError(
            "Too many requests",
            response=response
        )

        # First attempt is rate-limited.
        # Second attempt succeeds.
        operation = Mock(
            side_effect=[
                error,
                "SUCCESS"
            ]
        )

        result = execute_with_retry(operation)

        self.assertEqual(result, "SUCCESS")

        self.assertEqual(operation.call_count, 2)

        # The source-requested delay must be respected.
        mock_sleep.assert_called_once_with(30)


if __name__ == "__main__":

    unittest.main(verbosity=2)