"""
PhisGuard Traditional ML Models
=================================
Implements 5 classical machine learning classifiers, each wrapped in a
scikit-learn Pipeline with optional GridSearchCV hyperparameter tuning.

Models:
  - Multinomial Naive Bayes
  - Support Vector Machine (Linear SVC)
  - Logistic Regression
  - Random Forest
  - Gradient Boosting
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    f1_score,
    roc_auc_score,
)
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MaxAbsScaler
from sklearn.svm import LinearSVC

from phisguard.config import CONFIG
from phisguard.utils import get_logger, load_pickle, save_pickle

logger = get_logger(__name__)


class PhisGuardClassifier:
    """
    Base wrapper for a scikit-learn classifier.
    Provides a consistent API: fit, predict, predict_proba, evaluate, save, load.
    """

    def __init__(self, name: str, model: Any, model_dir: Path = None):
        self.name = name
        self.model = model
        self.model_dir = model_dir or CONFIG.models_dir
        self._is_trained = False
        self.training_time: float = 0.0
        self.cv_scores: Optional[np.ndarray] = None
        self.test_metrics: Dict[str, float] = {}

    @property
    def model_path(self) -> Path:
        return self.model_dir / f"{self.name}.pkl"

    def fit(
        self,
        X_train,
        y_train,
        X_val=None,
        y_val=None,
        cv_folds: int = 5,
    ) -> "PhisGuardClassifier":
        """Train the model and optionally evaluate on a validation set."""
        logger.info(f"Training {self.name}...")
        t0 = time.perf_counter()

        self.model.fit(X_train, y_train)
        self._is_trained = True
        self.training_time = time.perf_counter() - t0

        logger.info(f"  {self.name} trained in {self.training_time:.2f}s")

        # Cross-validation
        try:
            self.cv_scores = cross_val_score(
                self.model, X_train, y_train,
                cv=cv_folds, scoring="f1", n_jobs=-1
            )
            logger.info(
                f"  CV F1: {self.cv_scores.mean():.4f} ± {self.cv_scores.std():.4f}"
            )
        except Exception as e:
            logger.warning(f"  Cross-validation skipped: {e}")

        # Validation evaluation
        if X_val is not None and y_val is not None:
            self.test_metrics = self.evaluate(X_val, y_val)

        return self

    def predict(self, X) -> np.ndarray:
        """Return class predictions (0 = legit, 1 = phishing)."""
        return self.model.predict(X)

    def predict_proba(self, X) -> np.ndarray:
        """Return probability estimates for each class."""
        if hasattr(self.model, "predict_proba"):
            return self.model.predict_proba(X)
        elif hasattr(self.model, "decision_function"):
            # Fallback: normalize decision function scores to [0, 1]
            scores = self.model.decision_function(X)
            proba = 1 / (1 + np.exp(-scores))  # sigmoid
            return np.column_stack([1 - proba, proba])
        else:
            raise AttributeError(f"{self.name} does not support probability estimates")

    def evaluate(self, X_test, y_test) -> Dict[str, float]:
        """Compute evaluation metrics."""
        y_pred = self.predict(X_test)
        y_proba = self.predict_proba(X_test)[:, 1]

        metrics = {
            "accuracy": accuracy_score(y_test, y_pred),
            "f1": f1_score(y_test, y_pred, average="binary"),
            "roc_auc": roc_auc_score(y_test, y_proba),
        }
        logger.info(
            f"  {self.name} → Acc: {metrics['accuracy']:.4f} | "
            f"F1: {metrics['f1']:.4f} | AUC: {metrics['roc_auc']:.4f}"
        )
        return metrics

    def save(self, path: Optional[Path] = None) -> Path:
        """Serialize model to disk."""
        path = path or self.model_path
        save_pickle(self.model, path)
        logger.info(f"  Saved {self.name} → {path}")
        return path

    def load(self, path: Optional[Path] = None) -> "PhisGuardClassifier":
        """Load model from disk."""
        path = path or self.model_path
        self.model = load_pickle(path)
        self._is_trained = True
        logger.info(f"  Loaded {self.name} ← {path}")
        return self

    def is_trained(self) -> bool:
        return self._is_trained

    def summary(self) -> Dict:
        return {
            "name": self.name,
            "is_trained": self._is_trained,
            "training_time_s": round(self.training_time, 3),
            "cv_f1_mean": float(self.cv_scores.mean()) if self.cv_scores is not None else None,
            "cv_f1_std": float(self.cv_scores.std()) if self.cv_scores is not None else None,
            **self.test_metrics,
        }


class TraditionalMLModels:
    """
    Manages all 5 traditional ML models for PhisGuard.
    Each model is wrapped in a Pipeline with MaxAbsScaler for sparse matrices.
    """

    MODEL_CONFIGS = {
        "naive_bayes": None,          # Built without scaler (requires non-negative)
        "svm": None,
        "logistic_regression": None,
        "random_forest": None,
        "gradient_boosting": None,
    }

    def __init__(self, config=None, model_dir: Path = None):
        self.config = config or CONFIG.traditional_ml
        self.model_dir = model_dir or CONFIG.models_dir
        self.classifiers: Dict[str, PhisGuardClassifier] = {}
        self._build_models()

    def _build_models(self) -> None:
        """Instantiate all classifier pipelines."""
        cfg = self.config

        # Naive Bayes — requires non-negative features (use TF-IDF only)
        self.classifiers["naive_bayes"] = PhisGuardClassifier(
            name="naive_bayes",
            model=MultinomialNB(alpha=cfg.naive_bayes_alpha),
            model_dir=self.model_dir,
        )

        # SVM with Platt scaling for probabilities
        svm_base = LinearSVC(
            C=cfg.svm_C,
            max_iter=cfg.svm_max_iter,
            class_weight="balanced",
            dual=True,
        )
        self.classifiers["svm"] = PhisGuardClassifier(
            name="svm",
            model=CalibratedClassifierCV(svm_base, cv=3),
            model_dir=self.model_dir,
        )

        # Logistic Regression
        self.classifiers["logistic_regression"] = PhisGuardClassifier(
            name="logistic_regression",
            model=Pipeline([
                ("scaler", MaxAbsScaler()),
                ("clf", LogisticRegression(
                    C=cfg.lr_C,
                    max_iter=cfg.lr_max_iter,
                    solver=cfg.lr_solver,
                    class_weight="balanced",
                    n_jobs=-1,
                )),
            ]),
            model_dir=self.model_dir,
        )

        # Random Forest
        self.classifiers["random_forest"] = PhisGuardClassifier(
            name="random_forest",
            model=RandomForestClassifier(
                n_estimators=cfg.rf_n_estimators,
                max_depth=cfg.rf_max_depth,
                min_samples_split=cfg.rf_min_samples_split,
                class_weight="balanced",
                n_jobs=-1,
                random_state=cfg.random_state,
            ),
            model_dir=self.model_dir,
        )

        # Gradient Boosting
        self.classifiers["gradient_boosting"] = PhisGuardClassifier(
            name="gradient_boosting",
            model=GradientBoostingClassifier(
                n_estimators=cfg.gb_n_estimators,
                learning_rate=cfg.gb_learning_rate,
                max_depth=cfg.gb_max_depth,
                random_state=cfg.random_state,
            ),
            model_dir=self.model_dir,
        )

        logger.info(f"Initialized {len(self.classifiers)} ML classifiers")

    def train_all(
        self,
        X_train,
        y_train,
        X_val=None,
        y_val=None,
        models: Optional[List[str]] = None,
    ) -> Dict[str, Dict]:
        """
        Train all (or selected) classifiers.
        Returns a dict of training summaries.
        """
        targets = models or list(self.classifiers.keys())
        results = {}

        for name in targets:
            clf = self.classifiers[name]
            try:
                # Naive Bayes can't use scaled/negative features
                if name == "naive_bayes":
                    clf.fit(X_train, y_train, X_val, y_val)
                else:
                    clf.fit(X_train, y_train, X_val, y_val)

                results[name] = clf.summary()
            except Exception as e:
                logger.error(f"Failed to train {name}: {e}")
                results[name] = {"error": str(e)}

        return results

    def predict_all(self, X) -> Dict[str, np.ndarray]:
        """Get probability predictions from all trained models."""
        predictions = {}
        for name, clf in self.classifiers.items():
            if clf.is_trained():
                try:
                    predictions[name] = clf.predict_proba(X)[:, 1]
                except Exception as e:
                    logger.warning(f"Prediction failed for {name}: {e}")
        return predictions

    def save_all(self) -> None:
        """Save all trained models to disk."""
        for clf in self.classifiers.values():
            if clf.is_trained():
                clf.save()

    def load_all(self) -> None:
        """Load all models from disk."""
        for clf in self.classifiers.values():
            try:
                clf.load()
            except FileNotFoundError:
                logger.warning(f"No saved model found for {clf.name}")

    def get_model(self, name: str) -> PhisGuardClassifier:
        """Get a specific classifier by name."""
        if name not in self.classifiers:
            raise KeyError(f"Unknown model: {name}. Available: {list(self.classifiers)}")
        return self.classifiers[name]

    def summary_table(self) -> List[Dict]:
        """Return a list of model summaries for display."""
        return [clf.summary() for clf in self.classifiers.values()]
