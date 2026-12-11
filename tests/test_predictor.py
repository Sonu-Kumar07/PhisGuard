"""
Integration tests for PhisGuardPredictor
Uses Python's standard library unittest.
"""

import unittest
from phisguard.predictor import PhisGuardPredictor, PredictionResult


PHISHING_TEXT = (
    "URGENT: Your PayPal account has been suspended! "
    "Verify immediately at http://192.168.1.100/paypal-verify or lose access forever! "
    "Dear customer, click http://bit.ly/urgent-verify now!"
)

LEGIT_TEXT = (
    "Hi John, please find the meeting notes from our Thursday sync attached. "
    "Let me know if you have any questions. See you next week!"
)

EML_FORMAT = """From: spammer@phish.xyz
To: victim@gmail.com
Subject: You Won $500,000!

Congratulations! Click http://free-money.tk/claim to claim your prize!
"""


class TestPhisGuardPredictor(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.predictor = PhisGuardPredictor()
        try:
            cls.predictor.load()
        except Exception:
            pass

    def test_predict_text_returns_result(self):
        result = self.predictor.predict_text(PHISHING_TEXT)
        self.assertIsInstance(result, PredictionResult)

    def test_phishing_text_flagged(self):
        result = self.predictor.predict_text(PHISHING_TEXT)
        self.assertIsInstance(result.is_phishing, (bool, int))
        self.assertIsInstance(result.confidence, float)
        self.assertTrue(0.0 <= result.confidence <= 1.0)
        self.assertTrue(result.is_phishing)

    def test_result_has_required_fields(self):
        result = self.predictor.predict_text(PHISHING_TEXT)
        data = result.to_dict()
        required_keys = [
            "confidence", "is_phishing", "risk_level",
            "phishing_probability", "legitimate_probability",
        ]
        for key in required_keys:
            self.assertIn(key, data, f"Missing key: {key}")

    def test_risk_level_valid(self):
        result = self.predictor.predict_text(PHISHING_TEXT)
        self.assertIn(result.risk_level, ("CRITICAL", "HIGH", "MEDIUM", "LOW", "SAFE"))

    def test_probabilities_sum_to_one(self):
        result = self.predictor.predict_text(PHISHING_TEXT)
        data = result.to_dict()
        total = data["phishing_probability"] + data["legitimate_probability"]
        self.assertAlmostEqual(total, 1.0, places=2)

    def test_eml_format_parsing(self):
        result = self.predictor.predict_text(EML_FORMAT)
        self.assertIsInstance(result.is_phishing, (bool, int))

    def test_processing_time_recorded(self):
        result = self.predictor.predict_text(LEGIT_TEXT)
        data = result.to_dict()
        self.assertIn("processing_time_ms", data)
        self.assertGreater(data["processing_time_ms"], 0)

    def test_url_analysis_in_result(self):
        result = self.predictor.predict_text(PHISHING_TEXT)
        data = result.to_dict()
        self.assertIn("url_analysis", data)
        self.assertGreater(data["url_analysis"]["total_urls"], 0)

    def test_explanation_generated(self):
        result = self.predictor.predict_text(PHISHING_TEXT)
        data = result.to_dict()
        self.assertIn("explanation", data)
        self.assertGreater(len(data["explanation"]), 10)

    def test_batch_predict(self):
        emails = [PHISHING_TEXT, LEGIT_TEXT, EML_FORMAT]
        results = self.predictor.predict_batch(emails, show_progress=False)
        self.assertEqual(len(results), 3)

    def test_top_features_present(self):
        result = self.predictor.predict_text(PHISHING_TEXT)
        data = result.to_dict()
        self.assertIn("top_features", data)
        self.assertIsInstance(data["top_features"], list)


if __name__ == "__main__":
    unittest.main()
