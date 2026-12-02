import io
import json
import os
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

import ai_review


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return self.payload


def http_error(status, retry_delay=None):
    body = b"service unavailable"
    if retry_delay is not None:
        body = json.dumps(
            {
                "error": {
                    "details": [
                        {
                            "@type": "type.googleapis.com/google.rpc.RetryInfo",
                            "retryDelay": retry_delay,
                        }
                    ]
                }
            }
        ).encode("utf-8")
    return urllib.error.HTTPError(
        "https://example.test/generateContent",
        status,
        "Unavailable",
        {},
        io.BytesIO(body),
    )


class GenerateReviewFallbackTests(unittest.TestCase):
    def setUp(self):
        self.diff_file = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False)
        self.diff_file.write("diff --git a/example b/example\n")
        self.diff_file.close()
        self.environment = patch.dict(
            os.environ,
            {
                "REVIEWER_API_KEY": "test-key",
                "REVIEWER_URL": "https://example.test/primary",
                "REVIEWER_FALLBACK_URL": "https://example.test/fallback",
                "PR_DIFF_FILE": self.diff_file.name,
            },
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.addCleanup(os.unlink, self.diff_file.name)

    def test_primary_success_does_not_call_fallback(self):
        response = FakeResponse(
            {"candidates": [{"content": {"parts": [{"text": "Primary review"}]}}]}
        )
        with patch.object(ai_review.urllib.request, "urlopen", return_value=response) as urlopen:
            with patch.object(ai_review.time, "sleep"):
                self.assertEqual(ai_review.generate_review(), "Primary review")

        self.assertEqual(urlopen.call_count, 1)
        self.assertEqual(urlopen.call_args.args[0].full_url, "https://example.test/primary")

    def test_falls_back_after_primary_503_retries_are_exhausted(self):
        response = FakeResponse(
            {"candidates": [{"content": {"parts": [{"text": "Fallback review"}]}}]}
        )
        errors = [http_error(503) for _ in range(ai_review.MAX_ATTEMPTS)]
        with patch.object(
            ai_review.urllib.request,
            "urlopen",
            side_effect=[*errors, response],
        ) as urlopen:
            with patch.object(ai_review.time, "sleep"):
                self.assertEqual(ai_review.generate_review(), "Fallback review")

        urls = [call.args[0].full_url for call in urlopen.call_args_list]
        self.assertEqual(
            urls,
            ["https://example.test/primary"] * ai_review.MAX_ATTEMPTS
            + ["https://example.test/fallback"],
        )

    def test_long_primary_quota_falls_back_and_short_fallback_quota_retries(self):
        response = FakeResponse(
            {"candidates": [{"content": {"parts": [{"text": "Fallback review"}]}}]}
        )
        with patch.object(
            ai_review.urllib.request,
            "urlopen",
            side_effect=[
                http_error(429, "69190s"),
                http_error(429, "27.875692053s"),
                response,
            ],
        ) as urlopen:
            with patch.object(ai_review.time, "sleep") as sleep:
                self.assertEqual(ai_review.generate_review(), "Fallback review")

        urls = [call.args[0].full_url for call in urlopen.call_args_list]
        self.assertEqual(
            urls,
            [
                "https://example.test/primary",
                "https://example.test/fallback",
                "https://example.test/fallback",
            ],
        )
        sleep.assert_called_once_with(27.875692053)

    def test_uses_default_fallback_url_when_no_override_is_set(self):
        response = FakeResponse(
            {"candidates": [{"content": {"parts": [{"text": "Fallback review"}]}}]}
        )
        errors = [http_error(503) for _ in range(ai_review.MAX_ATTEMPTS)]
        with patch.dict(os.environ, {"REVIEWER_FALLBACK_URL": ""}):
            with patch.object(
                ai_review.urllib.request,
                "urlopen",
                side_effect=[*errors, response],
            ) as urlopen:
                with patch.object(ai_review.time, "sleep"):
                    self.assertEqual(ai_review.generate_review(), "Fallback review")

        self.assertEqual(
            urlopen.call_args.args[0].full_url,
            ai_review.DEFAULT_REVIEWER_FALLBACK_URL,
        )

    def test_off_disables_the_default_fallback(self):
        errors = [http_error(503) for _ in range(ai_review.MAX_ATTEMPTS)]
        with patch.dict(os.environ, {"REVIEWER_FALLBACK_URL": "off"}):
            with patch.object(
                ai_review.urllib.request,
                "urlopen",
                side_effect=errors,
            ) as urlopen:
                with patch.object(ai_review.time, "sleep"):
                    with self.assertRaises(urllib.error.HTTPError):
                        ai_review.generate_review()

        self.assertEqual(urlopen.call_count, ai_review.MAX_ATTEMPTS)

    def test_does_not_fall_back_for_non_retryable_client_error(self):
        with patch.object(
            ai_review.urllib.request,
            "urlopen",
            side_effect=http_error(400),
        ) as urlopen:
            with self.assertRaises(urllib.error.HTTPError):
                ai_review.generate_review()

        self.assertEqual(urlopen.call_count, 1)

    def test_surfaces_fallback_failure_with_primary_status(self):
        errors = [http_error(503) for _ in range(ai_review.MAX_ATTEMPTS * 2)]
        with patch.object(ai_review.urllib.request, "urlopen", side_effect=errors):
            with patch.object(ai_review.time, "sleep"):
                with self.assertRaisesRegex(RuntimeError, "Primary.*HTTP 503"):
                    ai_review.generate_review()


if __name__ == "__main__":
    unittest.main()
