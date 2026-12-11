"""
PhisGuard Email Preprocessor
==============================
Parses raw emails (.eml, plain text, HTML), cleans content,
extracts metadata, and prepares text for feature engineering.
"""

import email
import html
import re
import string
from email import policy
from email.parser import BytesParser, Parser
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

from phisguard.utils import get_logger

logger = get_logger(__name__)

# ── Regex Patterns ────────────────────────────────────────────────────────────
# Boilerplate XML/DTD schema namespaces embedded in HTML email wrappers (not real user links)
BOILERPLATE_URL_DOMAINS = (
    "www.w3.org",
    "w3.org",
    "schemas.microsoft.com",
    "schemas.openxmlformats.org",
    "purl.org",
    "ns.adobe.com",
    "xml.org",
)
URL_PATTERN = re.compile(
    r"http[s]?://(?:[a-zA-Z0-9$\-_@.&+!*(),]|%[0-9a-fA-F]{2}|[/?=#~:;])+"
)
IP_URL_PATTERN = re.compile(
    r"http[s]?://(?:\d{1,3}\.){3}\d{1,3}"
)
EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
STYLE_SCRIPT_PATTERN = re.compile(
    r"<(?:style|script|head)\b[^>]*>.*?</(?:style|script|head)>|<!--.*?-->",
    re.IGNORECASE | re.DOTALL,
)
HTML_TAG_PATTERN = re.compile(r"<[^>]+>")
WHITESPACE_PATTERN = re.compile(r"\s+")
SPECIAL_CHARS_PATTERN = re.compile(r"[^\w\s]")

# Common English stop words (avoid NLTK download for portability)
STOP_WORDS = {
    "i", "me", "my", "myself", "we", "our", "ours", "ourselves", "you", "your",
    "yours", "yourself", "he", "him", "his", "himself", "she", "her", "hers",
    "herself", "it", "its", "itself", "they", "them", "their", "theirs",
    "themselves", "what", "which", "who", "whom", "this", "that", "these",
    "those", "am", "is", "are", "was", "were", "be", "been", "being", "have",
    "has", "had", "having", "do", "does", "did", "doing", "a", "an", "the",
    "and", "but", "if", "or", "because", "as", "until", "while", "of", "at",
    "by", "for", "with", "about", "against", "between", "into", "through",
    "during", "before", "after", "above", "below", "to", "from", "up", "down",
    "in", "out", "on", "off", "over", "under", "again", "further", "then",
    "once", "here", "there", "when", "where", "why", "how", "all", "both",
    "each", "few", "more", "most", "other", "some", "such", "no", "nor",
    "not", "only", "own", "same", "so", "than", "too", "very", "s", "t",
    "can", "will", "just", "don", "should", "now", "d", "ll", "m", "o",
    "re", "ve", "y", "ain", "aren", "couldn", "didn", "doesn", "hadn",
    "hasn", "haven", "isn", "ma", "mightn", "mustn", "needn", "shan",
    "shouldn", "wasn", "weren", "won", "wouldn",
}


class ParsedEmail:
    """Structured representation of a parsed email."""

    def __init__(self):
        self.subject: str = ""
        self.sender: str = ""
        self.sender_name: str = ""
        self.sender_domain: str = ""
        self.recipients: List[str] = []
        self.reply_to: str = ""
        self.date: str = ""
        self.message_id: str = ""
        self.body_plain: str = ""
        self.body_html: str = ""
        self.urls: List[str] = []
        self.domains: List[str] = []
        self.attachments: List[str] = []
        self.has_html: bool = False
        self.has_attachments: bool = False
        self.spf_pass: Optional[bool] = None
        self.dkim_pass: Optional[bool] = None
        self.headers: Dict[str, str] = {}
        self.readable_text: str = ""  # Decoded subject + body without MIME/HTML noise
        self.full_text: str = ""  # Cleaned, normalized text for ML

    def to_dict(self) -> Dict:
        return {
            "subject": self.subject,
            "sender": self.sender,
            "sender_domain": self.sender_domain,
            "reply_to": self.reply_to,
            "url_count": len(self.urls),
            "urls": self.urls[:20],  # Cap for JSON serialization
            "has_html": self.has_html,
            "has_attachments": self.has_attachments,
            "spf_pass": self.spf_pass,
            "dkim_pass": self.dkim_pass,
            "body_preview": self.full_text[:300],
            "readable_text": self.readable_text[:5000],
        }


class EmailPreprocessor:
    """
    Full-stack email preprocessing pipeline.

    Handles:
    - Raw .eml file parsing
    - Plain text email parsing
    - HTML stripping and cleaning
    - URL and domain extraction
    - Header analysis (SPF, DKIM, Reply-To)
    - Text normalization for ML
    """

    def __init__(self, config=None):
        from phisguard.config import CONFIG
        self.config = config or CONFIG.preprocessing
        self._nlp = None  # Lazy-load spaCy

    @property
    def nlp(self):
        """Lazy-load spaCy model."""
        if self._nlp is None:
            try:
                import spacy
                self._nlp = spacy.load(self.config.spacy_model,
                                       disable=["parser", "ner"])
                logger.info(f"Loaded spaCy model: {self.config.spacy_model}")
            except (ImportError, OSError):
                logger.warning("spaCy model not found — using simple lemmatization fallback")
                self._nlp = None
        return self._nlp

    def parse_eml_file(self, path: Path) -> ParsedEmail:
        """Parse a .eml file from disk."""
        with open(path, "rb") as f:
            msg = BytesParser(policy=policy.default).parse(f)
        return self._parse_message(msg)

    def parse_raw_bytes(self, raw_bytes: bytes) -> ParsedEmail:
        """Parse raw RFC 822 email bytes (preserving per-part MIME charsets)."""
        try:
            msg = BytesParser(policy=policy.default).parsebytes(raw_bytes)
            if msg.get("From") or msg.get("Subject") or msg.is_multipart():
                return self._parse_message(msg)
        except Exception as e:
            logger.debug(f"BytesParser fallback to text: {e}")
        return self.parse_raw_text(raw_bytes.decode("utf-8", errors="replace"))

    def parse_raw_text(self, raw: str) -> ParsedEmail:
        """Parse a raw email string (may be .eml format or plain body)."""
        raw_stripped = raw.lstrip() if raw else ""
        try:
            msg = Parser(policy=policy.default).parsestr(raw_stripped)
            # Check if it looks like a real email (has From/Subject headers)
            if msg.get("From") or msg.get("Subject"):
                return self._parse_message(msg)
        except Exception as e:
            logger.debug(f"Parser fallback to plain body: {e}")
        # Treat as plain email body
        result = ParsedEmail()
        result.body_plain = raw
        result.readable_text = raw
        result.urls = self._extract_urls(raw)
        result.domains = [self._get_domain(u) for u in result.urls if self._get_domain(u)]
        result.full_text = self.clean_text(raw)
        return result

    def _parse_message(self, msg) -> ParsedEmail:
        """Extract all relevant fields from an email.message.Message object."""
        result = ParsedEmail()

        # ── Headers ────────────────────────────────────────────────────────
        result.subject = str(msg.get("Subject", "")).strip()
        result.sender = str(msg.get("From", "")).strip()
        result.reply_to = str(msg.get("Reply-To", "")).strip()
        result.date = str(msg.get("Date", "")).strip()
        result.message_id = str(msg.get("Message-ID", "")).strip()

        # Collect all headers
        for key in msg.keys():
            result.headers[key.lower()] = str(msg[key])

        # Analyze SPF/DKIM from Received/Authentication-Results
        result.spf_pass = self._check_spf(msg)
        result.dkim_pass = self._check_dkim(msg)

        # Parse sender domain
        result.sender_name, result.sender_domain = self._parse_sender(result.sender)

        # Reply-To domain mismatch is a phishing signal (handled in feature extractor)
        result.recipients = [
            addr.strip() for addr in str(msg.get("To", "")).split(",") if addr.strip()
        ]

        # ── Body ───────────────────────────────────────────────────────────
        plain_parts, html_parts, attachments = [], [], []
        self._walk_parts(msg, plain_parts, html_parts, attachments)

        plain_joined = " ".join(plain_parts).strip()
        result.body_html = " ".join(html_parts).strip()
        result.has_html = bool(html_parts)
        result.attachments = attachments
        result.has_attachments = bool(attachments)

        stripped_html = self._strip_html(result.body_html) if result.body_html else ""

        # Avoid duplicating text when multipart/alternative carries both plain & HTML
        # of the same message, while ensuring HTML-only emails still populate body_plain.
        if plain_joined and (not stripped_html or len(plain_joined) >= len(stripped_html) * 0.4):
            effective_body = plain_joined
        else:
            effective_body = stripped_html or plain_joined

        result.body_plain = effective_body

        # Build full readable text: subject + deduplicated body
        combined = f"{result.subject} {effective_body}".strip() if result.subject else effective_body
        result.readable_text = combined

        # ── URL Extraction ─────────────────────────────────────────────────
        html_clean_for_urls = STYLE_SCRIPT_PATTERN.sub(" ", html.unescape(result.body_html)) if result.body_html else ""
        result.urls = self._extract_urls(f"{combined} {html_clean_for_urls}")
        result.domains = [self._get_domain(u) for u in result.urls if self._get_domain(u)]

        # ── Cleaned text for ML ────────────────────────────────────────────
        result.full_text = self.clean_text(combined)

        return result

    def _walk_parts(self, msg, plain: list, html_list: list, attachments: list) -> None:
        """Walk all MIME parts safely (msg.walk() already traverses recursively)."""
        for part in msg.walk():
            if part.is_multipart():
                continue

            content_type = part.get_content_type()
            disposition = str(part.get("Content-Disposition", ""))

            if "attachment" in disposition.lower():
                filename = part.get_filename("unnamed")
                attachments.append(filename)
                continue

            try:
                payload = part.get_payload(decode=True)
                if payload is None:
                    raw_payload = part.get_payload()
                    decoded = raw_payload if isinstance(raw_payload, str) else ""
                else:
                    charset = part.get_content_charset() or "utf-8"
                    decoded = payload.decode(charset, errors="replace")
            except Exception:
                continue

            if not decoded:
                continue

            if content_type == "text/plain":
                plain.append(decoded)
            elif content_type == "text/html":
                html_list.append(decoded)

    def _strip_html(self, html_text: str) -> str:
        """Remove style/script/comments, HTML tags, and decode entities."""
        text = html.unescape(html_text)
        text = STYLE_SCRIPT_PATTERN.sub(" ", text)
        text = HTML_TAG_PATTERN.sub(" ", text)
        return WHITESPACE_PATTERN.sub(" ", text).strip()

    def _extract_urls(self, text: str) -> List[str]:
        """Extract all meaningful URLs from text, excluding HTML XML schema namespaces."""
        raw_urls = URL_PATTERN.findall(text)
        cleaned = []
        seen = set()
        for url in raw_urls:
            url = url.rstrip(").,;:\"'>]")
            if not url or url in seen:
                continue
            domain = self._get_domain(url) or ""
            if any(domain == b or domain.endswith("." + b) for b in BOILERPLATE_URL_DOMAINS):
                continue
            seen.add(url)
            cleaned.append(url)
        return cleaned

    def _get_domain(self, url: str) -> Optional[str]:
        """Extract the domain from a URL."""
        try:
            return urlparse(url).netloc.lower()
        except Exception:
            return None

    def _parse_sender(self, sender: str) -> Tuple[str, str]:
        """Extract name and domain from sender field."""
        name, domain = "", ""
        email_match = EMAIL_PATTERN.search(sender)
        if email_match:
            addr = email_match.group()
            parts = addr.split("@")
            domain = parts[-1].lower() if len(parts) > 1 else ""
        # Name is whatever's before the email
        name = re.sub(r"[<>\"']", "", sender.split("<")[0]).strip() if "<" in sender else ""
        return name, domain

    def _check_spf(self, msg) -> Optional[bool]:
        """Check SPF pass/fail from Authentication-Results and Received-SPF headers."""
        headers = (
            msg.get_all("Authentication-Results", [])
            + msg.get_all("ARC-Authentication-Results", [])
            + msg.get_all("Received-SPF", [])
        )
        combined = " ".join(str(h).lower() for h in headers)
        if "spf=pass" in combined or combined.strip().startswith("pass "):
            return True
        elif "spf=fail" in combined or "spf=softfail" in combined or combined.strip().startswith(("fail ", "softfail ")):
            return False
        return None

    def _check_dkim(self, msg) -> Optional[bool]:
        """Check DKIM pass/fail from Authentication-Results headers."""
        headers = (
            msg.get_all("Authentication-Results", [])
            + msg.get_all("ARC-Authentication-Results", [])
        )
        combined = " ".join(str(h).lower() for h in headers)
        if "dkim=pass" in combined:
            return True
        elif "dkim=fail" in combined:
            return False
        return None

    def clean_text(self, text: str) -> str:
        """
        Full text cleaning pipeline:
        lowercase → remove HTML → remove URLs → remove punctuation
        → remove stopwords → normalize whitespace → (lemmatize)
        """
        if not text:
            return ""

        # Lowercase
        if self.config.lowercase:
            text = text.lower()

        # Remove HTML (including style/script blocks)
        if self.config.remove_html:
            unescaped = html.unescape(text)
            unescaped = STYLE_SCRIPT_PATTERN.sub(" ", unescaped)
            text = HTML_TAG_PATTERN.sub(" ", unescaped)

        # Remove URLs (replace with token)
        if self.config.extract_urls:
            text = URL_PATTERN.sub(" urltoken ", text)

        # Remove punctuation
        text = text.translate(str.maketrans(string.punctuation, " " * len(string.punctuation)))

        # Tokenize and filter
        tokens = text.split()
        tokens = [
            t for t in tokens
            if (self.config.min_token_length <= len(t) <= self.config.max_token_length)
            and t.isalpha()
        ]

        # Remove stopwords
        if self.config.remove_stopwords:
            tokens = [t for t in tokens if t not in STOP_WORDS]

        # Lemmatize with spaCy
        if self.config.lemmatize and self.nlp:
            doc = self.nlp(" ".join(tokens))
            tokens = [token.lemma_ for token in doc if not token.is_stop]

        return " ".join(tokens)[:self.config.max_email_length]

    def batch_process(self, texts: List[str]) -> List[str]:
        """Clean a list of raw email texts."""
        return [self.parse_raw_text(t).full_text for t in texts]
