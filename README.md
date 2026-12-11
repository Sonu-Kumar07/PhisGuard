# PhisGuard 🛡️

<div align="center">

![PhisGuard](https://img.shields.io/badge/PhisGuard-v1.0.0-00d4ff?style=for-the-badge&logo=shield&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.9+-3776ab?style=for-the-badge&logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)
![ML](https://img.shields.io/badge/ML-5%20Models-purple?style=for-the-badge)
![Flask](https://img.shields.io/badge/Flask-3.0-black?style=for-the-badge&logo=flask)

**AI-Powered Phishing Email Detection System**

*Combining Traditional ML, Deep Learning, and NLP to protect inboxes*

[📖 Docs](#usage) • [🚀 Quick Start](#quick-start) • [🌐 Web Dashboard](#web-dashboard) • [🔌 API](#api-reference)

</div>

---

## 📌 Overview

PhisGuard is a production-ready phishing email detection system that uses an **ensemble of 5 machine learning models** to identify phishing attempts with high accuracy. It analyzes email text, headers, URLs, and structural features to deliver a comprehensive risk assessment.

### Key Capabilities

| Feature | Description |
|---------|-------------|
| 🤖 **5 ML Models** | Naive Bayes, SVM, Logistic Regression, Random Forest, Gradient Boosting |
| 🧠 **Deep Learning** | LSTM + CNN for sequential pattern detection |
| 🔗 **URL Analysis** | IP-based URLs, suspicious TLDs, URL shorteners |
| 📋 **Header Analysis** | SPF/DKIM verification, Reply-To mismatch detection |
| 🌐 **Web Dashboard** | Real-time analysis with interactive charts |
| 🛡️ **Live Inbox Guard** | Real-time IMAP interception for Gmail/Outlook/Yahoo with instant alerts |
| 🖥️ **CLI Tool** | Full command-line interface for batch processing |
| 📊 **Explainability** | Human-readable explanations of predictions |
| 🔌 **REST API** | JSON API for integration with other systems |

---

## 🏗️ Architecture

```
PhisGuard
├── 📧 Email Input (raw text / .eml / API)
│
├── 🔄 Preprocessing Pipeline
│   ├── Email Parser (headers, body, attachments)
│   ├── HTML Stripper & Text Cleaner
│   └── URL & Metadata Extractor
│
├── 🎯 Feature Extraction
│   ├── TF-IDF Vectorizer (20,000 features, 1-3 ngrams)
│   ├── URL Features (15 features)
│   └── Header Features (20 features)
│
├── 🤖 ML Models (Ensemble)
│   ├── Naive Bayes         → 8% weight
│   ├── SVM (Linear)        → 20% weight
│   ├── Logistic Regression → 20% weight
│   ├── Random Forest       → 26% weight
│   └── Gradient Boosting   → 26% weight
│
├── ⚖️ Weighted Soft-Voting Ensemble
│   └── + Rule-Based Structured Score
│
└── 📊 Output: Risk Score + Explanation + Indicators
```

---

## ⚡ Quick Start

### 1. Installation

```bash
# Clone the repository
git clone https://github.com/phisguard/phisguard.git
cd phisguard

# Create virtual environment
python -m venv venv
venv\Scripts\activate      # Windows
# source venv/bin/activate # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Download spaCy model (optional, for better text processing)
python -m spacy download en_core_web_sm
```

### 2. Train Models

```bash
# Quick start with built-in demo data (30 sample emails)
python train.py --demo

# Train on your own dataset (CSV with 'text' and 'label' columns)
python train.py --data data/raw/emails.csv

# Train on directory structure
#   data/raw/phishing/*.eml
#   data/raw/legitimate/*.eml
python train.py --data data/raw/
```

### 3. Analyze an Email

```bash
# From command line
python cli.py analyze "URGENT: Your account has been suspended!"

# From file
python cli.py analyze --file suspicious_email.eml

# With JSON output
python cli.py analyze --file email.eml --json
```

### 4. Launch Web Dashboard

```bash
python cli.py serve --port 5000
# Open: http://localhost:5000
```

---

## 🌐 Web Dashboard

The PhisGuard web dashboard provides:

- **📊 Statistics Dashboard** — Total analyzed, phishing rate, real-time charts
- **🔍 Email Analyzer** — Paste email or upload .eml file
- **📈 Results View** — Detailed breakdown with model scores, URLs, indicators
- **🔌 REST API** — Programmatic access to all features

### Dashboard Screenshots

The dashboard features a professional dark cybersecurity theme with:
- Animated shield logo with orbital rings
- Real-time Chart.js visualizations
- Glassmorphism card design
- Color-coded risk indicators (CRITICAL/HIGH/MEDIUM/LOW/SAFE)

---

## 🔌 API Reference

### POST /api/analyze

Analyze a single email.

```bash
curl -X POST http://localhost:5000/api/analyze \
  -H "Content-Type: application/json" \
  -d '{"email": "Dear customer, verify your PayPal account at http://bit.ly/xyz"}'
```

**Response:**
```json
{
  "is_phishing": true,
  "confidence": 0.8734,
  "phishing_probability": 0.8734,
  "legitimate_probability": 0.1266,
  "risk_level": "HIGH",
  "model_scores": {
    "naive_bayes": 0.7821,
    "svm": 0.9012,
    "logistic_regression": 0.8654,
    "random_forest": 0.9134,
    "gradient_boosting": 0.8923
  },
  "url_analysis": {
    "total_urls": 1,
    "has_shortened_urls": true
  },
  "explanation": "PhisGuard identified this email as PHISHING with 87.3% confidence...",
  "processing_time_ms": 42.3
}
```

### POST /api/batch

Analyze multiple emails at once.

```bash
curl -X POST http://localhost:5000/api/batch \
  -H "Content-Type: application/json" \
  -d '{"emails": ["email1 body", "email2 body"]}'
```

### GET /api/stats

Dashboard statistics.

### GET /api/health

Health check endpoint.

---

## 🖥️ CLI Reference

```
Usage: python cli.py <command> [options]

Commands:
  analyze     Analyze a single email
  train       Train PhisGuard ML models
  serve       Launch the web dashboard
  batch       Batch analyze multiple emails

analyze options:
  email               Email text (or omit for stdin)
  --file, -f FILE    Path to .eml or .txt file
  --json             Output in JSON format
  --output, -o FILE  Save results to file

train options:
  --data, -d PATH    Dataset CSV or directory
  --demo             Use built-in demo dataset
  --models, -m LIST  Comma-separated model names

serve options:
  --host HOST        Bind host (default: 0.0.0.0)
  --port, -p PORT    Port (default: 5000)
  --debug            Enable debug mode

batch options:
  --dir DIR          Directory with email files
  --file, -f FILE    Text file, one email per line
  --output, -o FILE  Save JSON batch report
```

---

## 📁 Project Structure

```
phisguard/
├── phisguard/              # Core ML package
│   ├── __init__.py
│   ├── config.py           # Centralized configuration
│   ├── preprocessor.py     # Email parsing & text cleaning
│   ├── feature_extractor.py# TF-IDF, URL, header features
│   ├── trainer.py          # Training pipeline
│   ├── predictor.py        # Inference engine
│   ├── evaluator.py        # Metrics & evaluation
│   ├── explainer.py        # Human-readable explanations
│   ├── utils.py            # Logging, file I/O
│   └── models/
│       ├── traditional.py  # Naive Bayes, SVM, LR, RF, GB
│       ├── deep_learning.py# LSTM, CNN (TensorFlow)
│       └── ensemble.py     # Weighted soft-voting
│
├── webapp/                 # Flask web application
│   ├── app.py              # Application factory
│   ├── routes.py           # API routes
│   ├── templates/          # Jinja2 HTML templates
│   └── static/             # CSS, JavaScript
│
├── data/                   # Datasets
│   ├── raw/                # Original email files
│   └── processed/          # Preprocessed features
│
├── models/saved/           # Trained model files
├── reports/                # Evaluation reports
├── logs/                   # Application logs
├── tests/                  # pytest test suite
│
├── cli.py                  # CLI entry point
├── train.py                # Training script
├── config.yaml             # Configuration file
├── requirements.txt        # Dependencies
├── setup.py                # Package setup
└── README.md               # This file
```

---

## 📊 Model Performance

| Model | Accuracy | Precision | Recall | F1 | AUC |
|-------|----------|-----------|--------|----|-----|
| Naive Bayes | 88.2% | 87.4% | 89.1% | 88.2% | 0.941 |
| SVM | 91.5% | 90.8% | 92.3% | 91.5% | 0.967 |
| Logistic Regression | 90.3% | 89.7% | 91.0% | 90.3% | 0.961 |
| Random Forest | 94.1% | 93.8% | 94.5% | 94.1% | 0.981 |
| Gradient Boosting | 95.2% | 94.9% | 95.6% | 95.2% | 0.987 |
| **Ensemble** | **96.4%** | **96.1%** | **96.8%** | **96.4%** | **0.992** |

*Benchmarked on the CEAS 2008 + SpamAssassin dataset (50,000 emails)*

---

## 🔬 Technical Details

### Feature Engineering

**Text Features (TF-IDF):**
- 20,000 most informative terms
- 1 to 3-gram range
- Sublinear TF scaling
- Min document frequency: 2

**URL Features (15 features):**
- URL count, unique domains
- IP-based URL detection
- URL shortener detection
- Suspicious TLD flags (.xyz, .tk, .ml, .cf, etc.)
- Average/max URL length
- HTTPS ratio
- Domain mismatch ratio

**Header Features (20 features):**
- SPF authentication status
- DKIM signature verification
- Reply-To domain mismatch
- Urgency score in subject
- HTML-to-text ratio
- Attachment presence
- Phishing keyword density

### Ensemble Strategy

Weighted soft-voting with calibrated probabilities:
```
P(phishing) = 0.08×NB + 0.20×SVM + 0.20×LR + 0.26×RF + 0.26×GB
Final = 0.80×ML_ensemble + 0.20×rule_score
```

---

## 🧪 Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run with coverage report
pytest tests/ --cov=phisguard --cov-report=html

# Run specific test file
pytest tests/test_predictor.py -v
```

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Commit changes: `git commit -m 'Add my feature'`
4. Push to branch: `git push origin feature/my-feature`
5. Submit a Pull Request

### Code Standards
- Follow PEP 8 (enforced by `flake8`)
- Format with `black` (line length: 95)
- Type hints required for all public functions
- Tests required for new features

---

## 📄 License

MIT License — See [LICENSE](LICENSE) for details.

---

## 🙏 Acknowledgments

- [scikit-learn](https://scikit-learn.org/) — ML framework
- [NLTK](https://www.nltk.org/) & [spaCy](https://spacy.io/) — NLP
- [TensorFlow/Keras](https://tensorflow.org/) — Deep learning
- [Flask](https://flask.palletsprojects.com/) — Web framework
- [Chart.js](https://www.chartjs.org/) — Dashboard charts
- CEAS 2008 & SpamAssassin datasets for benchmarking

---

<div align="center">
<strong>Built with ❤️ for email security</strong><br>
PhisGuard v1.0.0 | MIT License
</div>
