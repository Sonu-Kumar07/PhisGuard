#!/usr/bin/env python3
"""
PhisGuard CLI
==============
Command-line interface for PhisGuard phishing detection.

Usage:
  python cli.py analyze "Dear customer, your account..."
  python cli.py analyze --file suspicious_email.eml
  python cli.py train --data data/raw/emails.csv
  python cli.py train --demo
  python cli.py serve --port 5000
  python cli.py batch --dir data/raw/emails/
  python cli.py batch --file emails.txt
"""

import argparse
import json
import sys
import time
from pathlib import Path

# Project root on path
sys.path.insert(0, str(Path(__file__).parent))

from phisguard.utils import get_logger, risk_color, RESET

logger = get_logger("PhisGuard-CLI")


BANNER = """
\033[36m  ██████╗ ██╗  ██╗██╗███████╗ ██████╗ ██╗   ██╗ █████╗ ██████╗ ██████╗
  ██╔══██╗██║  ██║██║██╔════╝██╔════╝ ██║   ██║██╔══██╗██╔══██╗██╔══██╗
  ██████╔╝███████║██║███████╗██║  ███╗██║   ██║███████║██████╔╝██║  ██║
  ██╔═══╝ ██╔══██║██║╚════██║██║   ██║██║   ██║██╔══██║██╔══██╗██║  ██║
  ██║     ██║  ██║██║███████║╚██████╔╝╚██████╔╝██║  ██║██║  ██║██████╔╝
  ╚═╝     ╚═╝  ╚═╝╚═╝╚══════╝ ╚═════╝  ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═════╝\033[0m

  \033[36mAI-Powered Phishing Email Detection\033[0m  |  \033[32mv1.0.0\033[0m
"""


def cmd_analyze(args):
    """Analyze a single email from text or file."""
    from phisguard.predictor import PhisGuardPredictor
    from phisguard.explainer import PhishingExplainer

    predictor = PhisGuardPredictor()
    predictor.load()
    explainer = PhishingExplainer()

    # Get email text
    if args.file:
        path = Path(args.file)
        if not path.exists():
            print(f"\033[31m✗ File not found: {args.file}\033[0m")
            sys.exit(1)
        email_text = path.read_text(encoding="utf-8", errors="replace")
        print(f"\n📎 Analyzing file: {path.name}")
    elif args.email:
        email_text = args.email
    else:
        print("Reading email from stdin (Ctrl+D when done):")
        email_text = sys.stdin.read()

    if not email_text.strip():
        print("\033[31m✗ No email content provided\033[0m")
        sys.exit(1)

    print("\n\033[36m⚡ Running PhisGuard analysis...\033[0m")
    t0 = time.perf_counter()
    result = predictor.predict_text(email_text)
    elapsed = (time.perf_counter() - t0) * 1000

    # Generate and print explanation
    explanation = explainer.explain(result.to_dict(), email_text)
    print(explainer.format_terminal_report(explanation))

    # JSON output
    if args.json:
        output = result.to_dict()
        output.pop("explanation_detail", None)
        print(json.dumps(output, indent=2, default=str))

    # Save output
    if args.output:
        out_path = Path(args.output)
        with open(out_path, "w") as f:
            json.dump(result.to_dict(), f, indent=2, default=str)
        print(f"\n💾 Results saved to: {out_path}")

    return 0 if not result.is_phishing else 1


def cmd_train(args):
    """Train PhisGuard models."""
    from phisguard.trainer import PhisGuardTrainer

    print(BANNER)
    trainer = PhisGuardTrainer()

    source = args.data if args.data else None
    use_demo = args.demo or not source

    models = None
    if args.models:
        models = [m.strip() for m in args.models.split(",")]

    results = trainer.run(source=source, use_demo=use_demo, models=models)

    print("\n\033[32m✓ Training complete!\033[0m")
    print(f"  Models saved to: {trainer.model_dir}")
    return 0


def cmd_serve(args):
    """Start the PhisGuard web dashboard."""
    import logging
    # Silence continuous HTTP polling logs in terminal
    logging.getLogger("werkzeug").setLevel(logging.ERROR)

    from webapp.app import create_app
    from phisguard.config import CONFIG

    print(BANNER)
    app = create_app()
    host = args.host or CONFIG.web.host
    port = args.port or CONFIG.web.port
    debug = args.debug

    print(f"\n\033[36m🌐 Starting PhisGuard Web Dashboard\033[0m")
    print(f"   URL: \033[32mhttp://localhost:{port}\033[0m")
    print(f"   API: \033[32mhttp://localhost:{port}/api\033[0m")
    print(f"   Press CTRL+C to stop\n")

    try:
        app.run(host=host, port=port, debug=debug, use_reloader=debug)
    except KeyboardInterrupt:
        print("\n\033[33m⚡ PhisGuard server stopped\033[0m")

    return 0


def cmd_batch(args):
    """Batch analyze multiple emails."""
    from phisguard.predictor import PhisGuardPredictor

    predictor = PhisGuardPredictor()
    predictor.load()

    emails = []

    if args.dir:
        email_dir = Path(args.dir)
        if not email_dir.exists():
            print(f"\033[31m✗ Directory not found: {args.dir}\033[0m")
            sys.exit(1)
        for ext in ("*.eml", "*.txt"):
            for f in email_dir.glob(ext):
                emails.append(f.read_text(encoding="utf-8", errors="replace"))
        print(f"\n📁 Found {len(emails)} email files in {args.dir}")

    elif args.file:
        file_path = Path(args.file)
        if not file_path.exists():
            print(f"\033[31m✗ File not found: {args.file}\033[0m")
            sys.exit(1)
        with open(file_path) as f:
            emails = [line.strip() for line in f if line.strip()]
        print(f"\n📄 Loaded {len(emails)} emails from {args.file}")

    if not emails:
        print("\033[31m✗ No emails found\033[0m")
        sys.exit(1)

    print(f"\033[36m⚡ Analyzing {len(emails)} emails...\033[0m\n")
    results = predictor.predict_batch(emails, show_progress=True)

    # Summary
    phishing_count = sum(1 for r in results if r.is_phishing)
    print(f"\n{'='*55}")
    print(f"  Batch Analysis Summary")
    print(f"{'='*55}")
    print(f"  Total analyzed:   {len(results)}")
    print(f"  \033[31mPhishing detected: {phishing_count}\033[0m")
    print(f"  \033[32mLegitimate:        {len(results) - phishing_count}\033[0m")
    print(f"  Detection rate:    {phishing_count/len(results)*100:.1f}%")
    print(f"{'='*55}")

    # Save JSON report
    if args.output:
        out = {
            "summary": {
                "total": len(results),
                "phishing": phishing_count,
                "legitimate": len(results) - phishing_count,
            },
            "results": [r.to_dict() for r in results],
        }
        with open(args.output, "w") as f:
            json.dump(out, f, indent=2, default=str)
        print(f"\n💾 Batch report saved to: {args.output}")

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="phisguard",
        description="PhisGuard — AI-Powered Phishing Email Detection",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python cli.py analyze --file suspicious.eml
  python cli.py analyze "URGENT: Your account is suspended!"
  python cli.py train --demo
  python cli.py train --data data/raw/emails.csv
  python cli.py serve --port 5000
  python cli.py batch --dir data/raw/emails/
        """,
    )
    parser.add_argument("--version", action="version", version="PhisGuard v1.0.0")

    subparsers = parser.add_subparsers(dest="command", required=True)

    # analyze
    analyze_p = subparsers.add_parser("analyze", help="Analyze a single email")
    analyze_p.add_argument("email", nargs="?", help="Email text to analyze")
    analyze_p.add_argument("--file", "-f", help="Path to .eml or .txt file")
    analyze_p.add_argument("--json", action="store_true", help="Output JSON format")
    analyze_p.add_argument("--output", "-o", help="Save results to file")

    # train
    train_p = subparsers.add_parser("train", help="Train PhisGuard models")
    train_p.add_argument("--data", "-d", help="Path to CSV or directory with email data")
    train_p.add_argument("--demo", action="store_true", help="Train on built-in demo data")
    train_p.add_argument("--models", "-m", help="Comma-separated model names to train")

    # serve
    serve_p = subparsers.add_parser("serve", help="Start the web dashboard")
    serve_p.add_argument("--host", default="0.0.0.0", help="Host to bind (default: 0.0.0.0)")
    serve_p.add_argument("--port", "-p", type=int, default=5000, help="Port (default: 5000)")
    serve_p.add_argument("--debug", action="store_true", help="Enable Flask debug mode")

    # batch
    batch_p = subparsers.add_parser("batch", help="Batch analyze multiple emails")
    batch_p.add_argument("--dir", help="Directory containing email files")
    batch_p.add_argument("--file", "-f", help="Text file with one email per line")
    batch_p.add_argument("--output", "-o", help="Save batch report JSON")

    return parser


def main():
    print(BANNER)
    parser = build_parser()
    args = parser.parse_args()

    command_map = {
        "analyze": cmd_analyze,
        "train":   cmd_train,
        "serve":   cmd_serve,
        "batch":   cmd_batch,
    }

    handler = command_map.get(args.command)
    if handler:
        try:
            sys.exit(handler(args))
        except KeyboardInterrupt:
            print("\n\n\033[33m⚡ Interrupted by user\033[0m")
            sys.exit(130)
        except Exception as e:
            logger.error(f"Command failed: {e}", exc_info=True)
            sys.exit(1)


if __name__ == "__main__":
    main()
