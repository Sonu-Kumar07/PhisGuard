"""
PhisGuard Package Setup
"""

from setuptools import setup, find_packages
from pathlib import Path

README = (Path(__file__).parent / "README.md").read_text(encoding="utf-8")

setup(
    name="phisguard",
    version="1.0.0",
    description="AI-Powered Phishing Email Detection System",
    long_description=README,
    long_description_content_type="text/markdown",
    author="PhisGuard Team",
    author_email="security@phisguard.ai",
    url="https://github.com/phisguard/phisguard",
    license="MIT",
    packages=find_packages(exclude=["tests*", "data*"]),
    python_requires=">=3.9",
    install_requires=[
        "flask>=3.0.0",
        "scikit-learn>=1.4.0",
        "numpy>=1.26.0",
        "scipy>=1.12.0",
        "nltk>=3.8.1",
        "pyyaml>=6.0.1",
        "python-dotenv>=1.0.0",
        "tqdm>=4.66.0",
        "joblib>=1.3.0",
    ],
    extras_require={
        "deep_learning": ["tensorflow>=2.15.0"],
        "nlp": ["spacy>=3.7.0"],
        "dev": ["pytest>=7.4.0", "black>=24.0.0", "flake8>=7.0.0"],
    },
    entry_points={
        "console_scripts": [
            "phisguard=cli:main",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "Intended Audience :: Information Technology",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Topic :: Security",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
    ],
    keywords=["phishing", "email security", "machine learning", "NLP", "cybersecurity"],
)
