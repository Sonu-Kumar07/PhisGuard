"""
PhisGuard - AI-Powered Phishing Email Detection System
=======================================================
A professional-grade phishing detection engine combining traditional ML,
deep learning, and NLP techniques to protect against email-based threats.

Author: PhisGuard Team
Version: 1.0.0
License: MIT
"""

__version__ = "1.0.0"
__author__ = "PhisGuard Team"
__email__ = "security@phisguard.ai"
__description__ = "AI-Powered Phishing Email Detection System"

from phisguard.predictor import PhisGuardPredictor
from phisguard.trainer import PhisGuardTrainer
from phisguard.preprocessor import EmailPreprocessor
from phisguard.feature_extractor import FeatureExtractor
from phisguard.evaluator import ModelEvaluator

__all__ = [
    "PhisGuardPredictor",
    "PhisGuardTrainer",
    "EmailPreprocessor",
    "FeatureExtractor",
    "ModelEvaluator",
]
