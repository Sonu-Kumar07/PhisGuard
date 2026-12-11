"""
PhisGuard Model Evaluator
==========================
Computes, displays, and saves comprehensive ML evaluation metrics:
  - Confusion matrix
  - Classification report (precision, recall, F1)
  - ROC-AUC curves
  - Per-model comparison table
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    auc,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

from phisguard.config import CONFIG
from phisguard.utils import get_logger, save_json

logger = get_logger(__name__)


class ModelEvaluator:
    """
    Evaluates one or more trained classifiers on a held-out test set.
    Produces metrics tables, confusion matrices, and ROC curves.
    """

    def __init__(self, report_dir: Path = None):
        self.report_dir = report_dir or CONFIG.reports_dir
        self.report_dir.mkdir(parents=True, exist_ok=True)

    def evaluate_model(
        self,
        model_name: str,
        y_true: np.ndarray,
        y_pred: np.ndarray,
        y_proba: Optional[np.ndarray] = None,
    ) -> Dict[str, float]:
        """
        Compute evaluation metrics for a single model.

        Args:
            model_name: Name of the model (for reporting)
            y_true: Ground-truth labels
            y_pred: Predicted labels
            y_proba: Phishing class probabilities (optional, for AUC)

        Returns:
            Dict of metric name → value
        """
        metrics: Dict[str, float] = {
            "accuracy":  round(accuracy_score(y_true, y_pred), 4),
            "precision": round(precision_score(y_true, y_pred, zero_division=0), 4),
            "recall":    round(recall_score(y_true, y_pred, zero_division=0), 4),
            "f1":        round(f1_score(y_true, y_pred, zero_division=0), 4),
        }

        if y_proba is not None:
            try:
                metrics["roc_auc"] = round(roc_auc_score(y_true, y_proba), 4)
            except Exception:
                metrics["roc_auc"] = 0.0

        # Confusion matrix components
        tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
        metrics.update({
            "true_positives": int(tp),
            "true_negatives": int(tn),
            "false_positives": int(fp),
            "false_negatives": int(fn),
            "false_positive_rate": round(fp / max(fp + tn, 1), 4),
            "false_negative_rate": round(fn / max(fn + tp, 1), 4),
        })

        self._print_metrics(model_name, metrics)
        return metrics

    def compare_models(
        self,
        evaluations: Dict[str, Dict[str, float]],
    ) -> None:
        """Print a formatted comparison table for all models."""
        header = f"\n{'='*72}\n  Model Comparison Report\n{'='*72}"
        row_fmt = "  {:<24} {:>8} {:>8} {:>8} {:>8} {:>8}"
        separator = "─" * 72

        print(header)
        print(row_fmt.format("Model", "Accuracy", "Precision", "Recall", "F1", "AUC"))
        print(separator)

        for name, m in evaluations.items():
            print(row_fmt.format(
                name,
                f"{m.get('accuracy', 0):.4f}",
                f"{m.get('precision', 0):.4f}",
                f"{m.get('recall', 0):.4f}",
                f"{m.get('f1', 0):.4f}",
                f"{m.get('roc_auc', 0):.4f}",
            ))

        print("=" * 72 + "\n")

    def compute_roc_data(
        self,
        y_true: np.ndarray,
        model_probas: Dict[str, np.ndarray],
    ) -> Dict[str, Dict]:
        """
        Compute ROC curve data for multiple models.
        Returns dict of {model_name: {fpr, tpr, auc_score}}.
        """
        roc_data = {}
        for name, proba in model_probas.items():
            try:
                fpr, tpr, _ = roc_curve(y_true, proba)
                auc_score = auc(fpr, tpr)
                roc_data[name] = {
                    "fpr": fpr.tolist(),
                    "tpr": tpr.tolist(),
                    "auc": round(float(auc_score), 4),
                }
            except Exception as e:
                logger.warning(f"ROC computation failed for {name}: {e}")
        return roc_data

    def save_evaluation_report(
        self,
        evaluations: Dict[str, Dict],
        filename: str = "evaluation_report.json",
    ) -> Path:
        """Save evaluation metrics to a JSON report file."""
        path = self.report_dir / filename
        save_json(evaluations, path)
        logger.info(f"Evaluation report saved → {path}")
        return path

    def generate_text_report(
        self,
        y_true: np.ndarray,
        y_pred: np.ndarray,
        model_name: str = "PhisGuard",
    ) -> str:
        """Generate a full scikit-learn classification report as a string."""
        report = classification_report(
            y_true, y_pred,
            target_names=["Legitimate", "Phishing"],
            digits=4,
        )
        cm = confusion_matrix(y_true, y_pred)
        cm_str = (
            f"\nConfusion Matrix:\n"
            f"              Pred: Legit  Pred: Phish\n"
            f"  True: Legit  {cm[0,0]:>8}      {cm[0,1]:>8}\n"
            f"  True: Phish  {cm[1,0]:>8}      {cm[1,1]:>8}\n"
        )
        return f"\n{model_name} Evaluation\n{'='*50}\n{report}\n{cm_str}"

    def _print_metrics(self, name: str, metrics: Dict[str, float]) -> None:
        """Pretty-print metrics for a single model."""
        logger.info(
            f"{name}: Acc={metrics['accuracy']:.4f} | "
            f"P={metrics['precision']:.4f} | "
            f"R={metrics['recall']:.4f} | "
            f"F1={metrics['f1']:.4f} | "
            f"AUC={metrics.get('roc_auc', 0):.4f} | "
            f"FPR={metrics['false_positive_rate']:.4f}"
        )
