from __future__ import annotations

import unittest
from unittest.mock import patch

from src.data.http import JsonHttpClient, SourceError


class FakeResponse:
    def __init__(self, body, headers=None):
        self.body = body
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        return self.body if size < 0 else self.body[:size]


class JsonHttpClientLimitTests(unittest.TestCase):
    @patch("src.data.http.urlopen")
    def test_valid_json_within_limit_is_decoded(self, open_url):
        open_url.return_value = FakeResponse(b'{"ok": true}', {"Content-Length": "12"})
        client = JsonHttpClient(retries=0, min_interval=0, max_response_bytes=32)
        self.assertEqual(client.get_json("https://data.example.test/feed"), {"ok": True})

    @patch("src.data.http.urlopen")
    def test_declared_oversized_response_is_rejected_before_read(self, open_url):
        response = FakeResponse(b'{"ok": true}', {"Content-Length": "999"})
        response.read = unittest.mock.Mock(side_effect=AssertionError("body should not be read"))
        open_url.return_value = response
        client = JsonHttpClient(retries=0, min_interval=0, max_response_bytes=32)
        with self.assertRaisesRegex(SourceError, "size limit"):
            client.get_json("https://data.example.test/feed")
        response.read.assert_not_called()

    @patch("src.data.http.urlopen")
    def test_oversized_body_without_content_length_is_rejected(self, open_url):
        open_url.return_value = FakeResponse(b'{"long":"payload"}')
        client = JsonHttpClient(retries=0, min_interval=0, max_response_bytes=8)
        with self.assertRaisesRegex(SourceError, "size limit"):
            client.get_json("https://data.example.test/feed")

    def test_response_limit_must_be_positive(self):
        with self.assertRaises(ValueError):
            JsonHttpClient(max_response_bytes=0)


if __name__ == "__main__":
    unittest.main()
