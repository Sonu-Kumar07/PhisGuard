"""
PhisGuard Predictor
====================
The main inference engine for PhisGuard.
Accepts raw email text, .eml files, or file paths and returns a
complete, structured phishing risk assessment.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Dict, List, Optional, Union

import numpy as np
from scipy.sparse import hstack, csr_matrix

from phisguard.config import CONFIG
from phisguard.feature_extractor import FeatureExtractor
from phisguard.models.ensemble import EnsemblePredictor
from phisguard.models.traditional import TraditionalMLModels
from phisguard.preprocessor import EmailPreprocessor
from phisguard.utils import get_logger, risk_label, risk_color, RESET

logger = get_logger(__name__)


class PredictionResult:
    """Structured result object from a PhisGuard analysis."""

    def __init__(self, raw_result: Dict):
        self._data = raw_result

    @property
    def is_phishing(self) -> bool:
        return self._data["is_phishing"]

    @property
    def confidence(self) -> float:
        return self._data["confidence"]

    @property
    def risk_level(self) -> str:
        return self._data["risk_level"]

    @property
    def model_scores(self) -> Dict[str, float]:
        return self._data.get("model_scores", {})

    @property
    def top_features(self) -> List[Dict]:
        return self._data.get("top_features", [])

    @property
    def explanation(self) -> str:
        return self._data.get("explanation", "")

    def to_dict(self) -> Dict:
        return self._data

    def __repr__(self) -> str:
        status = "🚨 PHISHING" if self.is_phishing else "✅ LEGITIMATE"
        color = risk_color(self.risk_level)
        return (
            f"\n{'='*55}\n"
            f"  PhisGuard Analysis Result\n"
            f"{'='*55}\n"
            f"  Verdict:    {color}{status}{RESET}\n"
            f"  Risk Level: {color}{self.risk_level}{RESET}\n"
            f"  Confidence: {self.confidence:.1%}\n"
            f"  Processing: {self._data.get('processing_time_ms', 0):.1f}ms\n"
            f"{'─'*55}\n"
            f"  Model Scores:\n"
            + "\n".join(
                f"    {k:<22} {v:.1%}"
                for k, v in self.model_scores.items()
            )
            + f"\n{'='*55}"
        )


class PhisGuardPredictor:
    """
    High-level inference API for PhisGuard.

    Usage:
        predictor = PhisGuardPredictor()
        predictor.load()

        result = predictor.predict_text("Dear customer, your account has been suspended...")
        result = predictor.predict_file(Path("email.eml"))
        results = predictor.predict_batch(["email1 body", "email2 body"])
    """

    def __init__(self, config=None, model_dir: Path = None):
        self.config = config or CONFIG
        self.model_dir = model_dir or CONFIG.models_dir
        self.preprocessor = EmailPreprocessor(config.preprocessing if config else None)
        self.feature_extractor = FeatureExtractor(config.features if config else None)
        self.ml_models = TraditionalMLModels(model_dir=self.model_dir)
        self.ensemble = EnsemblePredictor()
        self._loaded = False

    def load(self) -> "PhisGuardPredictor":
        """Load all trained models and the TF-IDF vectorizer from disk."""
        logger.info("Loading PhisGuard models...")

        try:
            self.feature_extractor.load_vectorizer()
        except FileNotFoundError:
            logger.warning("TF-IDF vectorizer not found — predictions will use raw text features")

        self.ml_models.load_all()
        self._loaded = True
        logger.info("PhisGuard predictor ready ✓")
        return self

    def predict_text(self, raw_email: str) -> PredictionResult:
        """
        Analyze a raw email string (plain text or .eml format).

        Args:
            raw_email: Raw email content

        Returns:
            PredictionResult with verdict, confidence, and explanation
        """
        t0 = time.perf_counter()
        parsed = self.preprocessor.parse_raw_text(raw_email)
        return self._predict_parsed(parsed, t0)

    def predict_bytes(self, raw_bytes: bytes) -> PredictionResult:
        """Analyze raw RFC 822 email bytes (preserves MIME part charsets)."""
        t0 = time.perf_counter()
        parsed = self.preprocessor.parse_raw_bytes(raw_bytes)
        return self._predict_parsed(parsed, t0)

    def _predict_parsed(self, parsed, t0: float) -> PredictionResult:
        """Run unified inference on a ParsedEmail instance."""
        clean_text = parsed.full_text

        # Extract features
        try:
            tfidf_features = self.feature_extractor.transform_text([clean_text])
        except Exception:
            tfidf_features = csr_matrix((1, 1))

        structured = self.feature_extractor.extract_structured([parsed])
        structured_sparse = csr_matrix(structured)

        try:
            X = hstack([tfidf_features, structured_sparse])
        except Exception:
            X = tfidf_features

        # Get ML model predictions
        model_probas = {}
        for name, clf in self.ml_models.classifiers.items():
            if clf.is_trained():
                try:
                    p = clf.predict_proba(X)
                    model_probas[name] = p[:, 1]
                except Exception as e:
                    logger.debug(f"Skipping {name}: {e}")

        # Compute rule-based structured score
        url_feats = self.feature_extractor.url_extractor.extract(
            parsed.urls, parsed.sender_domain
        )
        header_feats = self.feature_extractor.header_extractor.extract(parsed)
        all_feats = {**url_feats, **header_feats}
        structured_score = self.ensemble.compute_rule_score(all_feats)

        # Ensemble prediction
        if model_probas:
            result = self.ensemble.predict(model_probas, structured_score)
        else:
            # Fallback to rule-based only
            is_phishing = structured_score >= self.config.prediction.phishing_threshold
            result = {
                "confidence": structured_score,
                "phishing_probability": structured_score,
                "legitimate_probability": 1.0 - structured_score,
                "is_phishing": is_phishing,
                "risk_level": risk_label(structured_score),
                "threshold_used": self.config.prediction.phishing_threshold,
                "model_scores": {"rule_based": structured_score},
                "agreement_rate": 1.0,
            }

        # Add enrichment
        elapsed_ms = (time.perf_counter() - t0) * 1000
        result.update({
            "processing_time_ms": round(elapsed_ms, 2),
            "email_metadata": parsed.to_dict(),
            "top_features": self._get_top_features(all_feats),
            "explanation": self._generate_explanation(result, parsed, all_feats),
            "url_analysis": {
                "total_urls": len(parsed.urls),
                "urls": parsed.urls[:10],
                "has_ip_urls": bool(url_feats.get("has_ip_url")),
                "has_shortened_urls": bool(url_feats.get("has_shortened_url")),
            },
        })

        return PredictionResult(result)

    def predict_file(self, path: Union[str, Path]) -> PredictionResult:
        """Analyze an .eml file from disk."""
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Email file not found: {path}")

        logger.info(f"Analyzing: {path.name}")
        raw = path.read_text(encoding="utf-8", errors="replace")
        return self.predict_text(raw)

    def predict_batch(
        self,
        emails: List[str],
        show_progress: bool = True,
    ) -> List[PredictionResult]:
        """Analyze a list of raw email strings."""
        from phisguard.utils import ProgressBar

        results = []
        bar = ProgressBar(len(emails), "Batch Analysis") if show_progress else None

        for i, email_text in enumerate(emails):
            result = self.predict_text(email_text)
            results.append(result)
            if bar:
                bar.update(1, f"[{i+1}/{len(emails)}]")

        return results

    def _get_top_features(self, features: Dict[str, float], top_n: int = 10) -> List[Dict]:
        """Return the most informative features for the prediction."""
        FEATURE_DESCRIPTIONS = {
            "has_ip_url": "Email contains IP-address based URL",
            "has_suspicious_tld": "URL with suspicious top-level domain",
            "reply_to_mismatch": "Reply-To domain doesn't match sender domain",
            "domain_mismatch_ratio": "URLs point to different domain than sender",
            "has_shortened_url": "URL shortener detected (hides real destination)",
            "subject_urgency_score": "Urgency/pressure words in subject",
            "phishing_keyword_density": "High density of phishing keywords",
            "spf_pass": "SPF authentication check",
            "dkim_pass": "DKIM signature verification",
            "text_html_ratio": "Very little text relative to HTML",
        }

        top = []
        for name, value in sorted(features.items(), key=lambda x: abs(x[1]), reverse=True)[:top_n]:
            if isinstance(value, float) and value != 0:
                top.append({
                    "feature": name,
                    "value": round(float(value), 4),
                    "description": FEATURE_DESCRIPTIONS.get(name, name.replace("_", " ").title()),
                    "is_phishing_signal": value > 0 and name not in ("spf_pass", "dkim_pass"),
                })
        return top

    def _generate_explanation(
        self,
        result: Dict,
        parsed,
        features: Dict[str, float],
    ) -> str:
        """Generate a human-readable explanation of the prediction."""
        lines = []
        is_phishing = result["is_phishing"]
        confidence = result["confidence"]
        level = result["risk_level"]

        if is_phishing:
            lines.append(
                f"PhisGuard identified this email as PHISHING with {confidence:.1%} confidence ({level} risk)."
            )
            reasons = []
            if features.get("has_ip_url"):
                reasons.append("it contains URLs with raw IP addresses")
            if features.get("has_suspicious_tld"):
                reasons.append("URLs use suspicious top-level domains")
            if features.get("reply_to_mismatch"):
                reasons.append("the Reply-To domain doesn't match the sender")
            if features.get("has_shortened_url"):
                reasons.append("shortened URLs are used to hide the real destination")
            if features.get("subject_urgency_score", 0) > 0:
                reasons.append("the subject line uses urgency/pressure language")
            if features.get("spf_pass") == 0 and features.get("spf_missing") != 1:
                reasons.append("SPF authentication failed")
            if features.get("dkim_pass") == 0 and features.get("dkim_missing") != 1:
                reasons.append("DKIM signature verification failed")
            if features.get("phishing_keyword_density", 0) > 0.01:
                reasons.append("high density of phishing-related keywords")
            if reasons:
                lines.append("Key indicators: " + "; ".join(reasons) + ".")
            lines.append("⚠️  Do NOT click any links or open attachments in this email.")
        else:
            lines.append(
                f"PhisGuard classified this email as LEGITIMATE with {1-confidence:.1%} confidence."
            )
            positives = []
            if features.get("spf_pass"):
                positives.append("SPF authentication passed")
            if features.get("dkim_pass"):
                positives.append("DKIM signature is valid")
            if not features.get("has_ip_url"):
                positives.append("no IP-based URLs detected")
            if positives:
                lines.append("Positive signals: " + "; ".join(positives) + ".")

        return " ".join(lines)
