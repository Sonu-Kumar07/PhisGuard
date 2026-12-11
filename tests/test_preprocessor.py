"""
Unit tests for EmailPreprocessor
Uses Python's standard library unittest so it works with zero setup.
"""

import unittest
from phisguard.preprocessor import EmailPreprocessor, ParsedEmail


PHISHING_EMAIL = """From: security@paypa1-verify.xyz
To: victim@example.com
Subject: URGENT: Your account has been suspended
Reply-To: collect@hacker.ml
Date: Mon, 20 Nov 2024 10:30:00 +0000

Dear Valued Customer,

Your account has been SUSPENDED! Click immediately:
http://192.168.1.1/verify?token=abc123

Also visit: http://bit.ly/suspicious-link

PayPal Security Team
"""

LEGIT_EMAIL = """From: orders@amazon.com
To: john@example.com
Subject: Your order has shipped
Date: Mon, 20 Nov 2024 09:15:00 +0000
Authentication-Results: spf=pass; dkim=pass

Hi John, your order #12345 has shipped.
Track at: https://amazon.com/orders/12345

Thanks,
Amazon
"""

PLAIN_TEXT = "Hello, please verify your account at http://bit.ly/xyz"


class TestEmailPreprocessor(unittest.TestCase):

    def setUp(self):
        self.preprocessor = EmailPreprocessor()

    def test_parse_raw_eml_format(self):
        parsed = self.preprocessor.parse_raw_text(PHISHING_EMAIL)
        self.assertIsInstance(parsed, ParsedEmail)
        self.assertEqual(parsed.subject, "URGENT: Your account has been suspended")
        self.assertIn("paypa1-verify.xyz", parsed.sender)
        self.assertEqual(parsed.sender_domain, "paypa1-verify.xyz")

    def test_extract_urls(self):
        parsed = self.preprocessor.parse_raw_text(PHISHING_EMAIL)
        self.assertGreaterEqual(len(parsed.urls), 1)
        ip_urls = [u for u in parsed.urls if "192.168" in u]
        self.assertGreaterEqual(len(ip_urls), 1)

    def test_reply_to_parsing(self):
        parsed = self.preprocessor.parse_raw_text(PHISHING_EMAIL)
        self.assertIn("hacker.ml", parsed.reply_to)

    def test_spf_dkim_pass(self):
        parsed = self.preprocessor.parse_raw_text(LEGIT_EMAIL)
        self.assertTrue(parsed.spf_pass)
        self.assertTrue(parsed.dkim_pass)

    def test_clean_text_lowercase(self):
        result = self.preprocessor.clean_text("Hello WORLD Test")
        self.assertEqual(result, result.lower())

    def test_clean_text_removes_stopwords(self):
        result = self.preprocessor.clean_text("the quick brown fox and the lazy dog")
        words = result.split()
        self.assertNotIn("the", words)
        self.assertNotIn("and", words)

    def test_clean_text_removes_urls(self):
        result = self.preprocessor.clean_text("Visit http://example.com for details")
        self.assertNotIn("http://example.com", result)
        self.assertIn("urltoken", result)

    def test_plain_text_parsing(self):
        parsed = self.preprocessor.parse_raw_text(PLAIN_TEXT)
        self.assertIsInstance(parsed, ParsedEmail)
        self.assertGreater(len(parsed.full_text), 0)
        self.assertGreater(len(parsed.urls), 0)

    def test_batch_process(self):
        texts = [PHISHING_EMAIL, LEGIT_EMAIL, PLAIN_TEXT]
        results = self.preprocessor.batch_process(texts)
        self.assertEqual(len(results), 3)
        self.assertTrue(all(isinstance(r, str) for r in results))

    def test_empty_email(self):
        parsed = self.preprocessor.parse_raw_text("")
        self.assertEqual(parsed.full_text, "")

    def test_multipart_mime_no_recursion_and_clean_body(self):
        import base64
        body_text = "Hi Sonu, please find the project sync notes attached. Thank you."
        b64 = base64.b64encode(body_text.encode("utf-8")).decode("ascii")
        multipart_eml = (
            "From: Vikram <vikram@gmail.com>\n"
            "To: sonukumar@gmail.com\n"
            "Subject: Project Sync Notes\n"
            "Authentication-Results: mx.google.com; spf=pass; dkim=pass\n"
            "MIME-Version: 1.0\n"
            'Content-Type: multipart/alternative; boundary="b1"\n\n'
            "--b1\n"
            'Content-Type: text/plain; charset="UTF-8"\n'
            "Content-Transfer-Encoding: base64\n\n"
            f"{b64}\n"
            "--b1\n"
            'Content-Type: text/html; charset="UTF-8"\n\n'
            '<html xmlns="http://www.w3.org/1999/xhtml"><head>'
            "<style>.cssnoise{color:red;}</style></head>"
            f"<body><p>{body_text}</p></body></html>\n"
            "--b1--\n"
        )
        parsed = self.preprocessor.parse_raw_text(multipart_eml)
        self.assertEqual(parsed.subject, "Project Sync Notes")
        self.assertTrue(parsed.spf_pass)
        self.assertTrue(parsed.dkim_pass)
        self.assertIn("project sync notes", parsed.body_plain.lower())
        self.assertNotIn("cssnoise", parsed.full_text)
        self.assertNotIn("authentication", parsed.full_text)
        self.assertEqual(parsed.urls, [])

    def test_html_only_email_populates_body_plain(self):
        html_only = (
            "From: alerts@bank.example\n"
            "To: user@example.com\n"
            "Subject: Verify Account\n"
            "Content-Type: text/html; charset=utf-8\n\n"
            "<html><body><p>Urgent: verify your password immediately at "
            "<a href='http://192.168.1.50/login'>link</a></p></body></html>"
        )
        parsed = self.preprocessor.parse_raw_text(html_only)
        self.assertIn("verify your password", parsed.body_plain.lower())
        self.assertIn("http://192.168.1.50/login", parsed.urls)


if __name__ == "__main__":
    unittest.main()
