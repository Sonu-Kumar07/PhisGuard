#!/usr/bin/env python3
"""
PhisGuard Training Script
==========================
Standalone script to train all PhisGuard ML models.
Run this once before using the predictor or web dashboard.

Usage:
  python train.py                        # Train on demo data
  python train.py --data data/emails.csv # Train on your dataset
  python train.py --data data/emails/    # Train from directory
  python train.py --models svm,rf        # Train specific models
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def main():
    parser = argparse.ArgumentParser(
        description="Train PhisGuard phishing detection models",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--data", "-d",
        default=None,
        help="Path to training data (CSV file or directory with phishing/ and legitimate/ subdirs)",
    )
    parser.add_argument(
        "--demo", action="store_true",
        help="Train on built-in demo dataset (30 sample emails)",
    )
    parser.add_argument(
        "--models", "-m",
        default=None,
        help="Comma-separated list of models to train. "
             "Options: naive_bayes, svm, logistic_regression, random_forest, gradient_boosting",
    )
    parser.add_argument(
        "--output", "-o",
        default=None,
        help="Custom directory to save trained models",
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true",
        help="Enable verbose logging",
    )
    args = parser.parse_args()

    if args.verbose:
        import logging
        logging.getLogger().setLevel(logging.DEBUG)

    from phisguard.trainer import PhisGuardTrainer
    from phisguard.config import CONFIG

    model_dir = Path(args.output) if args.output else CONFIG.models_dir

    trainer = PhisGuardTrainer(model_dir=model_dir)

    source = args.data
    use_demo = args.demo or not source

    models = None
    if args.models:
        models = [m.strip() for m in args.models.split(",")]

    print("\n" + "=" * 60)
    print("  🛡️  PhisGuard Training")
    print("=" * 60)

    if use_demo:
        print("  Mode: Demo dataset (30 built-in emails)")
    else:
        print(f"  Data: {source}")

    if models:
        print(f"  Models: {', '.join(models)}")
    else:
        print("  Models: All (naive_bayes, svm, logistic_regression, random_forest, gradient_boosting)")

    print(f"  Output: {model_dir}")
    print("=" * 60 + "\n")

    results = trainer.run(source=source, use_demo=use_demo, models=models)

    print("\n✅ Training complete!")
    print(f"   Models saved to: {model_dir}")
    print(f"   Report:          {CONFIG.reports_dir / 'training_report.json'}")
    print("\n   Run 'python cli.py serve' to start the web dashboard")
    print("   Run 'python cli.py analyze --demo' to test a prediction\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())
