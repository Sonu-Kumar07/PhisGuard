"""
PhisGuard Feature Extractor
=============================
Extracts multi-modal features from parsed emails:
  - TF-IDF text features
  - URL-based features
  - Email header features
  - Structural / metadata features
"""

import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from scipy.sparse import hstack, csr_matrix

from phisguard.config import CONFIG
from phisguard.preprocessor import ParsedEmail, IP_URL_PATTERN
from phisguard.utils import get_logger, save_pickle, load_pickle

logger = get_logger(__name__)

# Known phishing keywords weighted by importance
PHISHING_KEYWORDS = [
    "verify", "account", "suspended", "urgent", "immediately", "click",
    "confirm", "password", "login", "bank", "paypal", "ebay", "amazon",
    "update", "security", "alert", "attention", "dear", "customer",
    "credit", "card", "expire", "winning", "prize", "claim", "free",
    "limited", "offer", "congratulations", "winner", "selected",
    "transfer", "wire", "bitcoin", "crypto", "refund", "invoice",
    "attachment", "document", "review", "approve", "action", "required",
    "unusual", "activity", "detected", "locked", "disabled", "breach",
]


FREEMAIL_DOMAINS = {
    "gmail.com", "googlemail.com", "yahoo.com", "ymail.com",
    "outlook.com", "hotmail.com", "live.com", "msn.com",
    "icloud.com", "me.com", "aol.com", "proton.me",
    "protonmail.com", "zoho.com", "yandex.com", "mail.com",
}


class URLFeatures:
    """Extract features from URLs found in an email."""

    def __init__(self, config=None):
        self.config = config or CONFIG.features

    def extract(self, urls: List[str], sender_domain: str = "") -> Dict[str, float]:
        """Return a feature dictionary for a list of URLs."""
        if not urls:
            return self._empty_features()

        features: Dict[str, float] = {}

        # Basic counts
        features["url_count"] = len(urls)
        features["unique_domain_count"] = len(set(
            urlparse(u).netloc.lower() for u in urls
        ))

        # IP-based URLs (strong phishing signal)
        ip_urls = [u for u in urls if IP_URL_PATTERN.match(u)]
        features["ip_url_count"] = len(ip_urls)
        features["has_ip_url"] = float(bool(ip_urls))

        # URL shorteners
        short_urls = [
            u for u in urls
            if any(s in urlparse(u).netloc.lower() for s in self.config.url_shorteners)
        ]
        features["shortened_url_count"] = len(short_urls)
        features["has_shortened_url"] = float(bool(short_urls))

        # Suspicious TLDs
        suspicious = [
            u for u in urls
            if any(urlparse(u).netloc.lower().endswith(t)
                   for t in self.config.suspicious_tlds)
        ]
        features["suspicious_tld_count"] = len(suspicious)
        features["has_suspicious_tld"] = float(bool(suspicious))

        # Average URL length
        features["avg_url_length"] = np.mean([len(u) for u in urls])
        features["max_url_length"] = max(len(u) for u in urls)

        # HTTPS ratio
        https_count = sum(1 for u in urls if u.startswith("https://"))
        features["https_ratio"] = https_count / len(urls)

        # Domain mismatch (URL domains different from sender domain)
        # Skip penalty when sender uses a personal freemail provider (e.g. gmail.com)
        # because legitimate users routinely share external links from personal mail.
        if sender_domain and sender_domain not in FREEMAIL_DOMAINS:
            mismatches = [
                u for u in urls
                if sender_domain not in urlparse(u).netloc.lower()
            ]
            features["domain_mismatch_ratio"] = len(mismatches) / len(urls)
        else:
            features["domain_mismatch_ratio"] = 0.0

        # Subdomain depth (deep subdomains are suspicious)
        depths = [len(urlparse(u).netloc.split(".")) for u in urls]
        features["avg_subdomain_depth"] = np.mean(depths)
        features["max_subdomain_depth"] = float(max(depths))

        # Special character ratio in URLs
        features["avg_special_char_ratio"] = np.mean([
            sum(c in "@?=&%#!" for c in u) / max(len(u), 1)
            for u in urls
        ])

        return features

    def _empty_features(self) -> Dict[str, float]:
        return {
            "url_count": 0, "unique_domain_count": 0,
            "ip_url_count": 0, "has_ip_url": 0,
            "shortened_url_count": 0, "has_shortened_url": 0,
            "suspicious_tld_count": 0, "has_suspicious_tld": 0,
            "avg_url_length": 0, "max_url_length": 0, "https_ratio": 0,
            "domain_mismatch_ratio": 0, "avg_subdomain_depth": 0,
            "max_subdomain_depth": 0, "avg_special_char_ratio": 0,
        }


class HeaderFeatures:
    """Extract features from email headers."""

    def extract(self, parsed_email: ParsedEmail) -> Dict[str, float]:
        features: Dict[str, float] = {}

        # Authentication signals
        features["spf_pass"] = float(parsed_email.spf_pass or 0)
        features["dkim_pass"] = float(parsed_email.dkim_pass or 0)
        features["spf_missing"] = float(parsed_email.spf_pass is None)
        features["dkim_missing"] = float(parsed_email.dkim_pass is None)

        # Reply-To domain mismatch
        if parsed_email.reply_to and parsed_email.sender_domain:
            rt_domain = ""
            m = re.search(r"@([\w.-]+)", parsed_email.reply_to)
            if m:
                rt_domain = m.group(1).lower()
            features["reply_to_mismatch"] = float(
                rt_domain and rt_domain != parsed_email.sender_domain
            )
        else:
            features["reply_to_mismatch"] = 0.0

        # Sender signals
        features["has_sender_name"] = float(bool(parsed_email.sender_name))
        features["sender_domain_length"] = float(len(parsed_email.sender_domain))
        features["subject_length"] = float(len(parsed_email.subject))
        features["subject_has_re_fw"] = float(
            parsed_email.subject.lower().startswith(("re:", "fw:", "fwd:"))
        )
        features["subject_all_caps_ratio"] = (
            sum(c.isupper() for c in parsed_email.subject)
            / max(len(parsed_email.subject), 1)
        )

        # Structural signals
        features["has_html_body"] = float(parsed_email.has_html)
        features["has_attachments"] = float(parsed_email.has_attachments)
        features["num_recipients"] = float(len(parsed_email.recipients))

        # Urgency/phishing signals in subject
        urgency_words = ["urgent", "immediate", "action", "required", "alert",
                         "verify", "suspended", "account", "confirm", "winning"]
        subj_lower = parsed_email.subject.lower()
        features["subject_urgency_score"] = float(
            sum(w in subj_lower for w in urgency_words)
        )
        features["subject_has_exclamation"] = float("!" in parsed_email.subject)
        features["subject_has_numbers"] = float(
            bool(re.search(r"\d+", parsed_email.subject))
        )

        # Number of exclamation marks in body
        features["body_exclamation_count"] = float(
            parsed_email.body_plain.count("!")
        )
        features["body_question_mark_count"] = float(
            parsed_email.body_plain.count("?")
        )

        # Phishing keyword density in body
        body_lower = parsed_email.body_plain.lower()
        word_count = max(len(body_lower.split()), 1)
        features["phishing_keyword_density"] = (
            sum(kw in body_lower for kw in PHISHING_KEYWORDS) / word_count
        )

        # Text-to-HTML ratio (phishing emails often have lots of HTML but little text)
        if parsed_email.has_html:
            html_len = max(len(parsed_email.body_html), 1)
            plain_len = len(parsed_email.body_plain)
            features["text_html_ratio"] = plain_len / html_len
        else:
            features["text_html_ratio"] = 1.0

        return features


class FeatureExtractor:
    """
    Master feature extractor that combines:
    1. TF-IDF text features (sparse)
    2. URL features (dense)
    3. Header/structural features (dense)
    """

    TFIDF_PATH = CONFIG.models_dir / "tfidf_vectorizer.pkl"

    def __init__(self, config=None):
        self.config = config or CONFIG.features
        self.url_extractor = URLFeatures(config)
        self.header_extractor = HeaderFeatures()
        self._vectorizer: Optional[TfidfVectorizer] = None
        self._feature_names: List[str] = []

    @property
    def vectorizer(self) -> TfidfVectorizer:
        if self._vectorizer is None:
            self._vectorizer = TfidfVectorizer(
                max_features=self.config.tfidf_max_features,
                ngram_range=self.config.tfidf_ngram_range,
                min_df=self.config.tfidf_min_df,
                max_df=self.config.tfidf_max_df,
                sublinear_tf=self.config.tfidf_sublinear_tf,
                strip_accents="unicode",
                analyzer="word",
            )
        return self._vectorizer

    def fit(self, texts: List[str]) -> "FeatureExtractor":
        """Fit the TF-IDF vectorizer on a corpus of cleaned texts."""
        logger.info(f"Fitting TF-IDF vectorizer on {len(texts):,} documents...")
        self.vectorizer.fit(texts)
        self._feature_names = list(self.vectorizer.get_feature_names_out())
        logger.info(f"TF-IDF vocabulary size: {len(self._feature_names):,}")
        return self

    def transform_text(self, texts: List[str]):
        """Transform texts to TF-IDF sparse matrix."""
        return self.vectorizer.transform(texts)

    def fit_transform_text(self, texts: List[str]):
        """Fit and transform in one step."""
        self.fit(texts)
        return self.vectorizer.transform(texts)

    def extract_structured(self, parsed_emails: List[ParsedEmail]) -> np.ndarray:
        """Extract dense structured features from a list of ParsedEmail objects."""
        rows = []
        for email_obj in parsed_emails:
            url_feats = self.url_extractor.extract(
                email_obj.urls, email_obj.sender_domain
            )
            header_feats = self.header_extractor.extract(email_obj)
            combined = {**url_feats, **header_feats}
            rows.append(list(combined.values()))

        return np.array(rows, dtype=np.float32)

    def extract_all(
        self,
        texts: List[str],
        parsed_emails: List[ParsedEmail],
        fit: bool = False,
    ) -> Tuple[Any, List[str]]:
        """
        Full feature extraction pipeline.
        Returns (feature_matrix, feature_names).
        """
        # TF-IDF
        if fit:
            tfidf_matrix = self.fit_transform_text(texts)
        else:
            tfidf_matrix = self.transform_text(texts)

        # Structured features
        structured = self.extract_structured(parsed_emails)
        structured_sparse = csr_matrix(structured)

        # Combine
        combined = hstack([tfidf_matrix, structured_sparse])

        # Build feature name list
        url_names = list(URLFeatures().extract([], "").keys())
        header_names = list(
            HeaderFeatures().extract(ParsedEmail()).keys()
        )
        all_names = self._feature_names + url_names + header_names

        return combined, all_names

    def save_vectorizer(self, path=None) -> None:
        """Persist the fitted TF-IDF vectorizer."""
        path = path or self.TFIDF_PATH
        save_pickle(self.vectorizer, path)
        logger.info(f"Saved TF-IDF vectorizer → {path}")

    def load_vectorizer(self, path=None) -> None:
        """Load a previously fitted TF-IDF vectorizer."""
        path = path or self.TFIDF_PATH
        self._vectorizer = load_pickle(path)
        self._feature_names = list(self._vectorizer.get_feature_names_out())
        logger.info(f"Loaded TF-IDF vectorizer ← {path}")

    @property
    def n_features(self) -> int:
        return len(self._feature_names)
