"""
PhisGuard Configuration Module
===============================
Centralized configuration management using dataclasses.
All tunable parameters, paths, and constants are defined here.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# ── Base Paths ────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models" / "saved"
REPORTS_DIR = BASE_DIR / "reports"
LOGS_DIR = BASE_DIR / "logs"

# Ensure directories exist
for _dir in [DATA_DIR / "raw", DATA_DIR / "processed", MODELS_DIR, REPORTS_DIR, LOGS_DIR]:
    _dir.mkdir(parents=True, exist_ok=True)


@dataclass
class PreprocessingConfig:
    """Configuration for email preprocessing pipeline."""
    max_email_length: int = 10_000
    min_token_length: int = 2
    max_token_length: int = 50
    remove_stopwords: bool = True
    lemmatize: bool = True
    lowercase: bool = True
    remove_html: bool = True
    extract_urls: bool = True
    language: str = "english"
    spacy_model: str = "en_core_web_sm"


@dataclass
class FeatureConfig:
    """Configuration for feature extraction."""
    # TF-IDF settings
    tfidf_max_features: int = 20_000
    tfidf_ngram_range: Tuple[int, int] = (1, 3)
    tfidf_min_df: int = 2
    tfidf_max_df: float = 0.95
    tfidf_sublinear_tf: bool = True

    # URL feature settings
    suspicious_tlds: List[str] = field(default_factory=lambda: [
        ".xyz", ".top", ".club", ".work", ".gq", ".ml", ".cf",
        ".tk", ".ga", ".loan", ".online", ".site", ".bid", ".win"
    ])
    url_shorteners: List[str] = field(default_factory=lambda: [
        "bit.ly", "tinyurl.com", "goo.gl", "t.co", "ow.ly",
        "is.gd", "buff.ly", "adf.ly", "short.io"
    ])

    # Header feature settings
    extract_header_features: bool = True
    extract_url_features: bool = True
    extract_text_features: bool = True


@dataclass
class TraditionalMLConfig:
    """Hyperparameters for traditional ML models."""
    test_size: float = 0.2
    random_state: int = 42
    cv_folds: int = 5

    naive_bayes_alpha: float = 0.1

    svm_C: float = 1.0
    svm_kernel: str = "linear"
    svm_max_iter: int = 1000

    lr_C: float = 1.0
    lr_max_iter: int = 1000
    lr_solver: str = "lbfgs"

    rf_n_estimators: int = 200
    rf_max_depth: Optional[int] = None
    rf_min_samples_split: int = 2

    gb_n_estimators: int = 150
    gb_learning_rate: float = 0.1
    gb_max_depth: int = 5


@dataclass
class DeepLearningConfig:
    """Hyperparameters for deep learning models."""
    max_vocab_size: int = 50_000
    max_sequence_length: int = 500
    embedding_dim: int = 128
    batch_size: int = 32
    epochs: int = 10
    validation_split: float = 0.1
    dropout_rate: float = 0.3
    learning_rate: float = 0.001

    # LSTM
    lstm_units: int = 128
    lstm_layers: int = 2

    # CNN
    cnn_filters: int = 128
    cnn_kernel_sizes: List[int] = field(default_factory=lambda: [3, 4, 5])

    early_stopping_patience: int = 3
    reduce_lr_patience: int = 2


@dataclass
class PredictionConfig:
    """Configuration for the prediction engine."""
    phishing_threshold: float = 0.5
    high_risk_threshold: float = 0.80
    ensemble_weights: Dict[str, float] = field(default_factory=lambda: {
        "naive_bayes": 0.10,
        "svm": 0.20,
        "logistic_regression": 0.20,
        "random_forest": 0.25,
        "gradient_boosting": 0.25,
    })


@dataclass
class WebConfig:
    """Flask web application configuration."""
    host: str = "0.0.0.0"
    port: int = 5000
    debug: bool = False
    secret_key: str = os.getenv("PHISGUARD_SECRET_KEY", "phisguard-dev-secret-2024")
    max_content_length: int = 16 * 1024 * 1024  # 16 MB
    rate_limit: str = "100 per minute"


@dataclass
class PhisGuardConfig:
    """Master configuration — combines all sub-configs."""
    preprocessing: PreprocessingConfig = field(default_factory=PreprocessingConfig)
    features: FeatureConfig = field(default_factory=FeatureConfig)
    traditional_ml: TraditionalMLConfig = field(default_factory=TraditionalMLConfig)
    deep_learning: DeepLearningConfig = field(default_factory=DeepLearningConfig)
    prediction: PredictionConfig = field(default_factory=PredictionConfig)
    web: WebConfig = field(default_factory=WebConfig)

    base_dir: Path = BASE_DIR
    data_dir: Path = DATA_DIR
    models_dir: Path = MODELS_DIR
    reports_dir: Path = REPORTS_DIR
    logs_dir: Path = LOGS_DIR

    log_level: str = "INFO"
    log_format: str = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


# Global config singleton
CONFIG = PhisGuardConfig()
