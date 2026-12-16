import socket
import unittest
from unittest.mock import patch

from src.data.providers import RssFeedProvider


class TestRssProviderUrlSafety(unittest.TestCase):
    def test_rejects_loopback_and_private_ip_literals(self):
        for url in (
            "http://127.0.0.1/feed.xml",
            "http://10.0.0.5/feed.xml",
            "http://[::1]/feed.xml",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                RssFeedProvider._validate_public_url(url)

    def test_rejects_localhost_names(self):
        for url in (
            "http://localhost/feed.xml",
            "http://printer.local/feed.xml",
            "http://service.localhost/feed.xml",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                RssFeedProvider._validate_public_url(url)

    @patch("src.data.providers.socket.getaddrinfo")
    def test_rejects_public_hostname_resolving_to_private_address(self, resolve):
        resolve.return_value = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.168.1.10", 80))
        ]
        with self.assertRaises(ValueError):
            RssFeedProvider._validate_public_url("http://feeds.example.org/rss")

    @patch("src.data.providers.socket.getaddrinfo")
    def test_accepts_hostname_only_when_all_dns_answers_are_public(self, resolve):
        resolve.return_value = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 80))
        ]
        parsed = RssFeedProvider._validate_public_url("http://feeds.example.org/rss")
        self.assertEqual(parsed.hostname, "feeds.example.org")

    def test_rejects_credentials_and_unsupported_schemes(self):
        for url in (
            "https://user:pass@example.org/rss",
            "file:///etc/passwd",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                RssFeedProvider._validate_public_url(url)


if __name__ == "__main__":
    unittest.main()
