"""
PhisGuard Explainer
====================
Provides human-readable explanations for model predictions.
Highlights key phishing indicators, top contributing features,
and generates structured risk reports.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from phisguard.utils import get_logger, risk_color, RESET

logger = get_logger(__name__)

# Phishing keyword categories
KEYWORD_CATEGORIES = {
    "urgency": [
        "urgent", "immediately", "right now", "within 24 hours", "expire",
        "action required", "final notice", "last chance", "limited time",
    ],
    "credential_theft": [
        "verify", "confirm", "validate", "authenticate", "sign in",
        "log in", "login", "password", "username", "credentials",
    ],
    "financial": [
        "bank", "credit card", "payment", "refund", "transfer", "wire",
        "bitcoin", "crypto", "invoice", "account", "billing",
    ],
    "rewards": [
        "winner", "won", "prize", "congratulations", "selected",
        "free", "gift", "reward", "bonus", "claim",
    ],
    "threats": [
        "suspended", "disabled", "blocked", "deleted", "terminated",
        "breach", "compromised", "unauthorized", "unusual activity",
    ],
    "impersonation": [
        "paypal", "amazon", "netflix", "microsoft", "apple", "google",
        "facebook", "instagram", "bank of america", "chase", "wells fargo",
        "irs", "federal", "government",
    ],
}


class PhishingExplainer:
    """
    Generates detailed, human-readable explanations for PhisGuard predictions.
    """

    def explain(
        self,
        prediction_result: Dict,
        email_text: str = "",
        top_n_keywords: int = 10,
    ) -> Dict:
        """
        Generate a full explanation for a prediction result.

        Returns:
            Dict with keys: summary, indicators, keyword_hits, recommendations
        """
        is_phishing = prediction_result.get("is_phishing", False)
        confidence = prediction_result.get("confidence", 0.0)
        risk_level = prediction_result.get("risk_level", "UNKNOWN")
        model_scores = prediction_result.get("model_scores", {})
        top_features = prediction_result.get("top_features", [])

        # Find keyword hits in email text
        keyword_hits = self._find_keywords(email_text) if email_text else {}

        # Build indicator list
        indicators = self._build_indicators(top_features, keyword_hits)

        # Model consensus
        consensus = self._model_consensus(model_scores)

        # Recommendations
        recommendations = self._get_recommendations(is_phishing, top_features)

        return {
            "summary": self._build_summary(is_phishing, confidence, risk_level),
            "verdict": "PHISHING" if is_phishing else "LEGITIMATE",
            "risk_level": risk_level,
            "confidence_percent": round(confidence * 100, 1),
            "indicators": indicators,
            "keyword_hits": keyword_hits,
            "model_consensus": consensus,
            "recommendations": recommendations,
            "technical_detail": self._technical_detail(prediction_result),
        }

    def _find_keywords(self, text: str) -> Dict[str, List[str]]:
        """Find phishing keywords by category in email text."""
        text_lower = text.lower()
        hits: Dict[str, List[str]] = {}
        for category, keywords in KEYWORD_CATEGORIES.items():
            found = [kw for kw in keywords if kw in text_lower]
            if found:
                hits[category] = found
        return hits

    def _build_indicators(
        self,
        top_features: List[Dict],
        keyword_hits: Dict[str, List[str]],
    ) -> List[Dict]:
        """Build a prioritized list of phishing indicators."""
        indicators = []

        INDICATOR_MAP = {
            "has_ip_url": {
                "severity": "CRITICAL",
                "title": "IP-Based URL Detected",
                "detail": "The email contains URLs with raw IP addresses instead of domain names. "
                          "This is a strong indicator of phishing.",
            },
            "reply_to_mismatch": {
                "severity": "HIGH",
                "title": "Reply-To Domain Mismatch",
                "detail": "The Reply-To email address belongs to a different domain than the sender. "
                          "Attackers use this to intercept your replies.",
            },
            "has_suspicious_tld": {
                "severity": "HIGH",
                "title": "Suspicious Top-Level Domain",
                "detail": "URLs use unusual or free top-level domains (.xyz, .tk, .ml, .cf) "
                          "commonly associated with phishing.",
            },
            "has_shortened_url": {
                "severity": "MEDIUM",
                "title": "URL Shortener Detected",
                "detail": "URL shorteners hide the real destination URL and are often "
                          "used in phishing to bypass link scanners.",
            },
            "domain_mismatch_ratio": {
                "severity": "MEDIUM",
                "title": "Domain Mismatch in Links",
                "detail": "Links in the email point to domains different from the sender's domain.",
            },
            "subject_urgency_score": {
                "severity": "MEDIUM",
                "title": "Urgency Language in Subject",
                "detail": "The subject line uses psychological pressure tactics "
                          "(urgency, fear, deadlines) to manipulate the recipient.",
            },
            "phishing_keyword_density": {
                "severity": "LOW",
                "title": "High Phishing Keyword Density",
                "detail": "The email body contains an unusually high number of words "
                          "commonly found in phishing emails.",
            },
        }

        for feat in top_features:
            feat_name = feat.get("feature", "")
            value = feat.get("value", 0)
            is_signal = feat.get("is_phishing_signal", False)

            if is_signal and value > 0 and feat_name in INDICATOR_MAP:
                indicator = INDICATOR_MAP[feat_name].copy()
                indicator["feature"] = feat_name
                indicator["value"] = value
                indicators.append(indicator)

        # Add keyword indicators
        if keyword_hits:
            for category, keywords in keyword_hits.items():
                indicators.append({
                    "severity": "LOW",
                    "title": f"Phishing Keywords: {category.replace('_', ' ').title()}",
                    "detail": f"Found keywords: {', '.join(keywords[:5])}",
                    "feature": f"keywords_{category}",
                    "value": len(keywords),
                })

        # Sort by severity
        severity_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
        indicators.sort(key=lambda x: severity_order.get(x.get("severity", "LOW"), 4))

        return indicators

    def _model_consensus(self, model_scores: Dict[str, float]) -> Dict:
        """Summarize model agreement."""
        if not model_scores:
            return {"agreement": "N/A", "models_flagging": 0, "total_models": 0}

        threshold = 0.5
        flagging = sum(1 for s in model_scores.values() if s >= threshold)
        total = len(model_scores)
        agreement_pct = flagging / total if total else 0

        return {
            "models_flagging": flagging,
            "total_models": total,
            "agreement_percent": round(agreement_pct * 100, 1),
            "agreement_label": (
                "Strong Consensus" if agreement_pct >= 0.8
                else "Moderate Agreement" if agreement_pct >= 0.5
                else "Divided"
            ),
        }

    def _get_recommendations(
        self,
        is_phishing: bool,
        top_features: List[Dict],
    ) -> List[str]:
        """Generate actionable recommendations."""
        if is_phishing:
            recs = [
                "🚫 Do NOT click any links in this email",
                "🚫 Do NOT download or open any attachments",
                "🚫 Do NOT reply with personal or financial information",
                "🔒 Report this email to your IT/security team",
                "🗑️ Delete this email immediately",
            ]
            has_url_risk = any(
                f.get("feature") in ("has_ip_url", "has_shortened_url", "has_suspicious_tld")
                for f in top_features
            )
            if has_url_risk:
                recs.append("🔍 If you already clicked a link, change your passwords immediately")
            return recs
        else:
            return [
                "✅ This email appears legitimate based on current analysis",
                "💡 Always verify unexpected requests through official channels",
                "💡 When in doubt, contact the sender directly via phone",
            ]

    def _build_summary(
        self,
        is_phishing: bool,
        confidence: float,
        risk_level: str,
    ) -> str:
        """Build a concise one-paragraph summary."""
        if is_phishing:
            return (
                f"PhisGuard has flagged this email as a PHISHING ATTEMPT "
                f"with {confidence:.1%} confidence (Risk Level: {risk_level}). "
                f"Multiple machine learning models and rule-based checks identified "
                f"suspicious patterns consistent with known phishing techniques. "
                f"Exercise extreme caution."
            )
        else:
            return (
                f"PhisGuard classified this email as LEGITIMATE "
                f"with {1-confidence:.1%} confidence. "
                f"No significant phishing indicators were detected. "
                f"The email passed authentication checks and content analysis."
            )

    def _technical_detail(self, result: Dict) -> Dict:
        """Extract technical details for security professionals."""
        return {
            "phishing_probability": result.get("phishing_probability"),
            "legitimate_probability": result.get("legitimate_probability"),
            "threshold_used": result.get("threshold_used"),
            "agreement_rate": result.get("agreement_rate"),
            "processing_time_ms": result.get("processing_time_ms"),
            "model_scores": result.get("model_scores", {}),
        }

    def format_terminal_report(self, explanation: Dict) -> str:
        """Format the explanation for terminal output."""
        lines = []
        is_phishing = explanation["verdict"] == "PHISHING"
        color = risk_color(explanation["risk_level"])

        lines.append(f"\n{'═'*60}")
        lines.append(f"  🛡️  PhisGuard Analysis Report")
        lines.append(f"{'═'*60}")
        lines.append(f"  Verdict:    {color}{'🚨 PHISHING' if is_phishing else '✅ LEGITIMATE'}{RESET}")
        lines.append(f"  Risk Level: {color}{explanation['risk_level']}{RESET}")
        lines.append(f"  Confidence: {explanation['confidence_percent']}%")
        lines.append(f"{'─'*60}")

        if explanation["indicators"]:
            lines.append("  ⚠️  Phishing Indicators Detected:")
            for ind in explanation["indicators"][:5]:
                lines.append(f"    [{ind['severity']:>8}] {ind['title']}")

        consensus = explanation["model_consensus"]
        lines.append(f"{'─'*60}")
        lines.append(
            f"  🤖 Model Consensus: {consensus['models_flagging']}/{consensus['total_models']} "
            f"models flagged ({consensus.get('agreement_label', '')})"
        )

        lines.append(f"{'─'*60}")
        lines.append("  📋 Recommendations:")
        for rec in explanation["recommendations"]:
            lines.append(f"    {rec}")

        lines.append(f"{'═'*60}\n")
        return "\n".join(lines)
