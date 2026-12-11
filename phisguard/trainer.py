"""
PhisGuard Training Pipeline
=============================
End-to-end pipeline for training all PhisGuard models:
  data loading → preprocessing → feature extraction → model training → evaluation → save
"""

from __future__ import annotations

import csv
import os
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from sklearn.model_selection import train_test_split

from phisguard.config import CONFIG
from phisguard.feature_extractor import FeatureExtractor
from phisguard.models.traditional import TraditionalMLModels
from phisguard.preprocessor import EmailPreprocessor
from phisguard.utils import get_logger, save_json, ProgressBar

logger = get_logger(__name__)


SAMPLE_PHISHING_EMAILS = [
    "URGENT: Your PayPal account has been suspended. Click here immediately to verify your account and avoid permanent closure. http://192.168.1.1/verify",
    "Dear Customer, your bank account shows unusual activity. Confirm your identity now at http://bit.ly/secure-login or your account will be locked.",
    "Congratulations! You have won $1,000,000 in our lottery. Click to claim your prize: http://free-prizes.xyz/claim?id=WIN2024",
    "ALERT: Your Amazon account was accessed from an unknown device. Verify your password at http://amazon-secure.tk/login",
    "Your Netflix subscription expires today! Update payment info immediately: http://netflix-billing.cf/update",
    "Important security notice: unusual sign-in to your Google account from Russia. Verify now: http://google-verify.gq/check",
    "Your Apple ID has been disabled for security reasons. Click here to unlock: http://apple-id-unlock.ml/restore",
    "Dear user, please confirm your email address to avoid account deletion: http://confirm-now.work/verify",
    "You are selected for a $500 gift card! No purchase necessary. Claim at: http://gift-offer.club/redeem",
    "FINAL WARNING: Your Microsoft account will be deleted in 24 hours unless you verify: http://microsoft-alert.top/verify",
    "Your Chase Bank statement is ready. Download it here: http://chase-bank.xyz/statement.pdf — urgent action required.",
    "PayPal: We've detected suspicious activity. Secure your account now — verify your identity: http://paypal-verify.bid/secure",
    "Dear account holder, your wire transfer of $4,500 is pending confirmation. Reply with authorization code.",
    "IRS TAX REFUND: You are eligible for a $2,340 refund. Claim it at: http://irs-refund-2024.win/claim",
    "CRYPTO OPPORTUNITY: Invest $200, get $5000 in 24 hours! Limited offer: http://crypto-earn.online/invest",
]

SAMPLE_LEGIT_EMAILS = [
    "Hi John, please find attached the meeting notes from yesterday's project sync. Let me know if you have any questions.",
    "Your order #12345 has been shipped. Expected delivery: Monday, November 25. Track at amazon.com/orders.",
    "Monthly newsletter: Top 10 Python tips for 2024. Read more on our blog at realpython.com.",
    "Team standup reminder: Daily standup is at 9:30 AM tomorrow. Join via Google Meet link in the calendar invite.",
    "Invoice #INV-2024-089 from Acme Corp — payment due December 1, 2024. See attached PDF.",
    "GitHub notification: Pull request #142 has been merged into main by alice. Review the changes at github.com.",
    "Your Spotify Premium subscription renewed for $9.99. Next billing date: December 20, 2024.",
    "Hi, I wanted to follow up on our conversation about the Q4 roadmap. Can we schedule a call next week?",
    "Password changed successfully for your account. If you didn't make this change, contact support immediately.",
    "Welcome to the team! Your onboarding starts Monday. Please complete the forms in the HR portal.",
    "New comment on your Stack Overflow answer: 'Great explanation, this solved my problem!'",
    "Your flight booking is confirmed: AA1234, New York to Los Angeles, November 28. Check-in opens 24h before.",
    "Reminder: Your annual performance review is due by Friday. Please complete the self-assessment form.",
    "Thank you for your feedback on our product. We really appreciate your time and will incorporate your suggestions.",
    "Git commit reminder: You have 3 uncommitted changes in your local branch. Don't forget to push before EOD.",
]


def load_dataset_from_csv(path: Path) -> Tuple[List[str], List[int]]:
    """Load dataset from a CSV file with 'text' and 'label' columns."""
    texts, labels = [], []
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        reader = csv.DictReader(f)
        for row in reader:
            text_col = row.get("text") or row.get("body") or row.get("email") or ""
            label_col = row.get("label") or row.get("class") or row.get("target") or "0"
            texts.append(text_col)
            labels.append(int(label_col))
    return texts, labels


def load_dataset_from_directory(data_dir: Path) -> Tuple[List[str], List[int]]:
    """
    Load emails from a directory structure:
        data_dir/
          phishing/   *.txt or *.eml
          legitimate/ *.txt or *.eml
    """
    texts, labels = [], []
    for label_name, label_value in [("phishing", 1), ("legitimate", 0)]:
        folder = data_dir / label_name
        if not folder.exists():
            continue
        for file in folder.glob("*.txt"):
            texts.append(file.read_text(encoding="utf-8", errors="replace"))
            labels.append(label_value)
        for file in folder.glob("*.eml"):
            texts.append(file.read_text(encoding="utf-8", errors="replace"))
            labels.append(label_value)
        logger.info(f"Loaded {sum(1 for l in labels if l == label_value)} {label_name} emails")
    return texts, labels


class PhisGuardTrainer:
    """
    Orchestrates the full training pipeline.

    1. Load data (CSV, directory, or built-in demo data)
    2. Preprocess emails
    3. Extract features (TF-IDF + structured)
    4. Train-test split
    5. Train all classifiers
    6. Evaluate and save
    7. Export metrics report
    """

    def __init__(self, config=None, model_dir: Path = None):
        self.config = config or CONFIG
        self.model_dir = model_dir or CONFIG.models_dir
        self.preprocessor = EmailPreprocessor(self.config.preprocessing)
        self.feature_extractor = FeatureExtractor(self.config.features)
        self.ml_models = TraditionalMLModels(self.config.traditional_ml, self.model_dir)
        self.results: Dict = {}

    def load_data(
        self,
        source: Optional[str] = None,
        use_demo: bool = False,
    ) -> Tuple[List[str], List[int]]:
        """
        Load training data from:
        - A CSV file path
        - A directory with phishing/ and legitimate/ subdirs
        - Demo data (built-in samples)
        """
        if use_demo or not source:
            logger.info("Using built-in demo dataset (30 samples)")
            texts = SAMPLE_PHISHING_EMAILS + SAMPLE_LEGIT_EMAILS
            labels = [1] * len(SAMPLE_PHISHING_EMAILS) + [0] * len(SAMPLE_LEGIT_EMAILS)
            return texts, labels

        path = Path(source)
        if path.is_file() and path.suffix == ".csv":
            logger.info(f"Loading CSV dataset: {path}")
            return load_dataset_from_csv(path)
        elif path.is_dir():
            logger.info(f"Loading directory dataset: {path}")
            return load_dataset_from_directory(path)
        else:
            raise ValueError(f"Invalid data source: {source}")

    def run(
        self,
        source: Optional[str] = None,
        use_demo: bool = False,
        models: Optional[List[str]] = None,
    ) -> Dict:
        """
        Execute the full training pipeline.

        Args:
            source: Path to CSV or directory
            use_demo: Use built-in demo data
            models: Specific model names to train (default: all)

        Returns:
            Training results dictionary
        """
        logger.info("=" * 60)
        logger.info("  PhisGuard Training Pipeline")
        logger.info("=" * 60)
        t_start = time.perf_counter()

        # ── 1. Load Data ──────────────────────────────────────────────
        raw_texts, labels = self.load_data(source, use_demo)
        labels_arr = np.array(labels)
        logger.info(
            f"Dataset: {len(raw_texts)} emails | "
            f"{sum(labels)} phishing | {len(labels)-sum(labels)} legitimate"
        )

        # ── 2. Preprocess ─────────────────────────────────────────────
        logger.info("Preprocessing emails...")
        bar = ProgressBar(len(raw_texts), "Preprocessing")
        parsed_emails = []
        clean_texts = []
        for text in raw_texts:
            parsed = self.preprocessor.parse_raw_text(text)
            parsed_emails.append(parsed)
            clean_texts.append(parsed.full_text)
            bar.update(1)

        # ── 3. Feature Extraction ─────────────────────────────────────
        logger.info("Extracting features...")
        X, feature_names = self.feature_extractor.extract_all(
            clean_texts, parsed_emails, fit=True
        )
        logger.info(f"Feature matrix: {X.shape[0]} × {X.shape[1]}")

        # ── 4. Train-Test Split ───────────────────────────────────────
        cfg = self.config.traditional_ml
        X_train, X_test, y_train, y_test = train_test_split(
            X, labels_arr,
            test_size=cfg.test_size,
            random_state=cfg.random_state,
            stratify=labels_arr,
        )
        logger.info(
            f"Split: {X_train.shape[0]} train | {X_test.shape[0]} test"
        )

        # ── 5. Train Models ───────────────────────────────────────────
        logger.info("Training models...")
        # Naive Bayes can't use combined sparse+dense, use TF-IDF only
        from phisguard.feature_extractor import FeatureExtractor as FE
        tfidf_only_train = self.feature_extractor.transform_text(
            [clean_texts[i] for i in range(X_train.shape[0])]
        ) if hasattr(self.feature_extractor, '_vectorizer') and self.feature_extractor._vectorizer else X_train

        training_results = self.ml_models.train_all(
            X_train, y_train, X_test, y_test, models=models
        )

        # ── 6. Save Everything ────────────────────────────────────────
        logger.info("Saving models...")
        self.feature_extractor.save_vectorizer()
        self.ml_models.save_all()

        # ── 7. Report ─────────────────────────────────────────────────
        total_time = time.perf_counter() - t_start
        self.results = {
            "dataset": {
                "total": len(raw_texts),
                "phishing": int(sum(labels)),
                "legitimate": len(labels) - int(sum(labels)),
                "feature_count": X.shape[1],
            },
            "models": training_results,
            "training_time_s": round(total_time, 2),
        }

        self._print_summary(self.results)
        report_path = CONFIG.reports_dir / "training_report.json"
        save_json(self.results, report_path)
        logger.info(f"Training report saved → {report_path}")

        return self.results

    def _print_summary(self, results: Dict) -> None:
        """Print a formatted training summary table."""
        print("\n" + "=" * 65)
        print(f"  {'Model':<25} {'Accuracy':>9} {'F1':>8} {'AUC':>8}  {'Time':>7}")
        print("─" * 65)
        for name, metrics in results["models"].items():
            if "error" in metrics:
                print(f"  {name:<25} {'ERROR':<35}")
                continue
            acc = metrics.get("accuracy", 0)
            f1 = metrics.get("f1", 0)
            auc = metrics.get("roc_auc", 0)
            t = metrics.get("training_time_s", 0)
            print(f"  {name:<25} {acc:>8.3f}  {f1:>7.3f}  {auc:>7.3f}  {t:>6.2f}s")
        print("=" * 65)
        print(f"  Total training time: {results['training_time_s']}s")
        print("=" * 65 + "\n")
