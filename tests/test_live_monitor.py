"""
Unit tests for PhisGuard Live Inbox Monitor
"""

import unittest
from phisguard.live_monitor import LiveEmailMonitor, DEFAULT_PROVIDERS


class TestLiveMonitor(unittest.TestCase):

    def setUp(self):
        self.monitor = LiveEmailMonitor()

    def test_providers_defined(self):
        self.assertIn("gmail", DEFAULT_PROVIDERS)
        self.assertIn("outlook", DEFAULT_PROVIDERS)
        self.assertIn("yahoo", DEFAULT_PROVIDERS)
        self.assertEqual(DEFAULT_PROVIDERS["gmail"]["host"], "imap.gmail.com")
        self.assertEqual(DEFAULT_PROVIDERS["gmail"]["port"], 993)

    def test_initial_state(self):
        status = self.monitor.get_status()
        self.assertFalse(status["is_running"])
        self.assertFalse(status["is_connected"])
        self.assertEqual(status["metrics"]["scanned_count"], 0)

    def test_test_connection_invalid_credentials(self):
        # Testing with deliberately invalid credentials shouldn't crash
        res = self.monitor.test_connection(
            host="imap.gmail.com",
            port=993,
            email_address="invalid_test_address_12345@gmail.com",
            password="fake_password_1234",
        )
        self.assertFalse(res["success"])
        self.assertIn("failed", res["message"].lower())


if __name__ == "__main__":
    unittest.main()
