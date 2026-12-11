"""
Tests for ML Models and Ensemble
Uses Python's standard library unittest.
"""

import unittest
import numpy as np
from sklearn.datasets import make_classification
from scipy.sparse import csr_matrix


class TestTraditionalMLModels(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        X, y = make_classification(
            n_samples=100,
            n_features=50,
            n_informative=15,
            n_classes=2,
            random_state=42,
        )
        cls.X = csr_matrix(X)
        cls.y = y

    def test_model_initialization(self):
        from phisguard.models.traditional import TraditionalMLModels
        models = TraditionalMLModels()
        self.assertEqual(len(models.classifiers), 5)
        expected_names = {"naive_bayes", "svm", "logistic_regression",
                          "random_forest", "gradient_boosting"}
        self.assertEqual(set(models.classifiers.keys()), expected_names)

    def test_logistic_regression_training(self):
        from phisguard.models.traditional import TraditionalMLModels
        from sklearn.model_selection import train_test_split
        X_train, X_test, y_train, y_test = train_test_split(
            self.X, self.y, test_size=0.2, random_state=42
        )

        models = TraditionalMLModels()
        clf = models.classifiers["logistic_regression"]
        clf.fit(X_train, y_train, X_test, y_test)

        self.assertTrue(clf.is_trained())
        predictions = clf.predict(X_test)
        self.assertEqual(len(predictions), len(y_test))
        self.assertTrue(set(predictions).issubset({0, 1}))

    def test_random_forest_predict_proba(self):
        from phisguard.models.traditional import TraditionalMLModels
        from sklearn.model_selection import train_test_split
        X_train, X_test, y_train, y_test = train_test_split(
            self.X, self.y, test_size=0.2, random_state=42
        )

        models = TraditionalMLModels()
        clf = models.classifiers["random_forest"]
        clf.fit(X_train, y_train)

        probas = clf.predict_proba(X_test)
        self.assertEqual(probas.shape, (len(y_test), 2))
        self.assertTrue(np.allclose(probas.sum(axis=1), 1.0, atol=1e-5))
        self.assertTrue((probas >= 0).all() and (probas <= 1).all())

    def test_untrained_model_not_trained(self):
        from phisguard.models.traditional import TraditionalMLModels
        models = TraditionalMLModels()
        self.assertFalse(models.classifiers["svm"].is_trained())


class TestEnsemblePredictor(unittest.TestCase):

    def test_basic_ensemble_phishing(self):
        from phisguard.models.ensemble import EnsemblePredictor
        ensemble = EnsemblePredictor()

        model_probas = {
            "svm":                 np.array([0.92]),
            "logistic_regression": np.array([0.88]),
            "random_forest":       np.array([0.95]),
            "gradient_boosting":   np.array([0.91]),
        }
        result = ensemble.predict(model_probas)

        self.assertTrue(result["is_phishing"])
        self.assertGreater(result["confidence"], 0.5)
        self.assertIn(result["risk_level"], ("HIGH", "CRITICAL"))

    def test_basic_ensemble_legitimate(self):
        from phisguard.models.ensemble import EnsemblePredictor
        ensemble = EnsemblePredictor()

        model_probas = {
            "svm":                 np.array([0.08]),
            "logistic_regression": np.array([0.12]),
            "random_forest":       np.array([0.05]),
            "gradient_boosting":   np.array([0.09]),
        }
        result = ensemble.predict(model_probas)

        self.assertFalse(result["is_phishing"])
        self.assertLess(result["confidence"], 0.5)

    def test_ensemble_confidence_range(self):
        from phisguard.models.ensemble import EnsemblePredictor
        ensemble = EnsemblePredictor()
        for _ in range(10):
            probas = {"model_a": np.array([np.random.random()])}
            result = ensemble.predict(probas)
            self.assertTrue(0.0 <= result["confidence"] <= 1.0)

    def test_rule_score_ip_url(self):
        from phisguard.models.ensemble import EnsemblePredictor
        ensemble = EnsemblePredictor()
        features = {"has_ip_url": 1.0, "has_suspicious_tld": 1.0, "reply_to_mismatch": 1.0}
        score = ensemble.compute_rule_score(features)
        self.assertGreater(score, 0.5)

    def test_rule_score_legit(self):
        from phisguard.models.ensemble import EnsemblePredictor
        ensemble = EnsemblePredictor()
        features = {"spf_pass": 1.0, "dkim_pass": 1.0, "has_ip_url": 0.0}
        score = ensemble.compute_rule_score(features)
        self.assertLess(score, 0.5)


if __name__ == "__main__":
    unittest.main()
