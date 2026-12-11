"""
PhisGuard Ensemble Predictor
==============================
Combines predictions from all trained models using weighted soft-voting.
Applies confidence calibration and produces a final risk assessment.
"""

from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np

from phisguard.config import CONFIG
from phisguard.utils import get_logger, risk_label

logger = get_logger(__name__)


class EnsemblePredictor:
    """
    Weighted soft-voting ensemble that aggregates predictions
    from all PhisGuard models into a single confidence score.
    """

    DEFAULT_WEIGHTS: Dict[str, float] = {
        "naive_bayes":        0.08,
        "svm":                0.20,
        "logistic_regression": 0.20,
        "random_forest":      0.26,
        "gradient_boosting":  0.26,
    }

    def __init__(
        self,
        weights: Optional[Dict[str, float]] = None,
        threshold: float = None,
    ):
        cfg = CONFIG.prediction
        self.weights = weights or cfg.ensemble_weights or self.DEFAULT_WEIGHTS
        self.threshold = threshold or cfg.phishing_threshold

        # Normalize weights to sum to 1
        total = sum(self.weights.values())
        self.weights = {k: v / total for k, v in self.weights.items()}

    def predict(
        self,
        model_probas: Dict[str, np.ndarray],
        structured_score: Optional[float] = None,
    ) -> Dict:
        """
        Aggregate model probability scores into a final ensemble prediction.

        Args:
            model_probas: Dict of {model_name: proba_array} for phishing class
            structured_score: Optional extra signal from rule-based features (0-1)

        Returns:
            Dict with keys: confidence, is_phishing, risk_level, model_scores
        """
        if not model_probas:
            raise ValueError("No model predictions provided to ensemble")

        # Weighted average
        weighted_sum = 0.0
        total_weight = 0.0
        model_scores: Dict[str, float] = {}

        for model_name, probas in model_probas.items():
            w = self.weights.get(model_name, 0.1)
            score = float(np.mean(probas)) if probas.ndim > 0 else float(probas)
            model_scores[model_name] = round(score, 4)
            weighted_sum += w * score
            total_weight += w

        ensemble_score = weighted_sum / total_weight if total_weight > 0 else 0.5

        # Blend with structured rule-based score if provided
        if structured_score is not None:
            ensemble_score = 0.80 * ensemble_score + 0.20 * structured_score

        # Clip to valid probability range
        ensemble_score = float(np.clip(ensemble_score, 0.0, 1.0))

        is_phishing = ensemble_score >= self.threshold
        label = risk_label(ensemble_score)

        return {
            "confidence": round(ensemble_score, 4),
            "phishing_probability": round(ensemble_score, 4),
            "legitimate_probability": round(1.0 - ensemble_score, 4),
            "is_phishing": is_phishing,
            "risk_level": label,
            "threshold_used": self.threshold,
            "model_scores": model_scores,
            "agreement_rate": self._agreement_rate(model_probas, self.threshold),
        }

    def predict_single(
        self,
        model_probas: Dict[str, float],
        structured_score: Optional[float] = None,
    ) -> Dict:
        """
        Aggregate scalar probability scores (single sample).

        Args:
            model_probas: Dict of {model_name: float_probability}
        """
        # Convert scalars to 1-element arrays for unified interface
        array_probas = {
            name: np.array([score])
            for name, score in model_probas.items()
        }
        return self.predict(array_probas, structured_score)

    def _agreement_rate(
        self,
        model_probas: Dict[str, np.ndarray],
        threshold: float,
    ) -> float:
        """
        Fraction of models that agree with the final prediction.
        High agreement → higher confidence in the result.
        """
        predictions = [
            (np.mean(p) >= threshold)
            for p in model_probas.values()
        ]
        if not predictions:
            return 0.0
        votes = sum(predictions)
        return round(votes / len(predictions), 4)

    def compute_rule_score(self, features: Dict[str, float]) -> float:
        """
        Compute a rule-based structured feature score (0 to 1).
        Acts as an extra signal for the ensemble.
        """
        score = 0.0

        # High-risk phishing signals
        if features.get("has_ip_url", 0.0) > 0:
            score += 0.45
        if features.get("reply_to_mismatch", 0.0) > 0:
            score += 0.35
        if features.get("has_suspicious_tld", 0.0) > 0:
            score += 0.30
        if features.get("has_shortened_url", 0.0) > 0:
            score += 0.25
        if features.get("domain_mismatch_ratio", 0.0) > 0.5:
            score += 0.20
        if features.get("subject_urgency_score", 0.0) > 0:
            score += 0.15
        if features.get("phishing_keyword_density", 0.0) > 0.02:
            score += 0.25
        elif features.get("phishing_keyword_density", 0.0) > 0.005:
            score += 0.15

        # Explicit authentication failures increase risk
        if features.get("spf_missing", 1.0) == 0.0 and features.get("spf_pass", 0.0) == 0.0:
            score += 0.15
        if features.get("dkim_missing", 1.0) == 0.0 and features.get("dkim_pass", 0.0) == 0.0:
            score += 0.15

        # Positive trust signals (gentle adjustment so Gmail-signed phishing isn't masked)
        if features.get("spf_pass", 0.0) > 0:
            score -= 0.05
        if features.get("dkim_pass", 0.0) > 0:
            score -= 0.05

        return float(np.clip(score, 0.0, 1.0))

    def update_weights(self, new_weights: Dict[str, float]) -> None:
        """Update model weights dynamically (e.g., based on validation performance)."""
        total = sum(new_weights.values())
        self.weights = {k: v / total for k, v in new_weights.items()}
        logger.info(f"Updated ensemble weights: {self.weights}")
