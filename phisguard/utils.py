"""
PhisGuard Utilities Module
===========================
Logging setup, file I/O helpers, progress bars, and common utilities.
"""

import json
import logging
import pickle
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional, Union

# ── Logging ───────────────────────────────────────────────────────────────────

class ColorFormatter(logging.Formatter):
    """Colored terminal logging formatter."""

    COLORS = {
        "DEBUG":    "\033[36m",   # Cyan
        "INFO":     "\033[32m",   # Green
        "WARNING":  "\033[33m",   # Yellow
        "ERROR":    "\033[31m",   # Red
        "CRITICAL": "\033[35m",   # Magenta
    }
    RESET = "\033[0m"
    BOLD  = "\033[1m"

    def format(self, record: logging.LogRecord) -> str:
        color = self.COLORS.get(record.levelname, "")
        record.levelname = f"{color}{self.BOLD}{record.levelname:<8}{self.RESET}"
        record.name = f"\033[34m{record.name}\033[0m"
        return super().format(record)


def get_logger(name: str, level: str = "INFO") -> logging.Logger:
    """Return a configured logger with colored console output."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(
        ColorFormatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s",
                       datefmt="%Y-%m-%d %H:%M:%S")
    )
    logger.addHandler(console_handler)
    return logger


# ── File I/O ──────────────────────────────────────────────────────────────────

def save_pickle(obj: Any, path: Union[str, Path]) -> None:
    """Serialize an object to disk using pickle."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        pickle.dump(obj, f, protocol=pickle.HIGHEST_PROTOCOL)


def load_pickle(path: Union[str, Path]) -> Any:
    """Load a pickled object from disk."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Model file not found: {path}")
    with open(path, "rb") as f:
        return pickle.load(f)


def save_json(data: Dict, path: Union[str, Path], indent: int = 2) -> None:
    """Save a dictionary to a JSON file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=indent, default=str)


def load_json(path: Union[str, Path]) -> Dict:
    """Load a dictionary from a JSON file."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"JSON file not found: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def read_text(path: Union[str, Path], encoding: str = "utf-8") -> str:
    """Read a text file and return its contents."""
    with open(path, "r", encoding=encoding, errors="replace") as f:
        return f.read()


# ── Progress Bar ──────────────────────────────────────────────────────────────

class ProgressBar:
    """Simple terminal progress bar without external dependencies."""

    def __init__(self, total: int, desc: str = "", width: int = 50):
        self.total = total
        self.desc = desc
        self.width = width
        self.current = 0
        self.start_time = time.time()

    def update(self, n: int = 1, postfix: str = "") -> None:
        self.current = min(self.current + n, self.total)
        filled = int(self.width * self.current / self.total) if self.total else 0
        bar = "█" * filled + "░" * (self.width - filled)
        pct = 100 * self.current / self.total if self.total else 0
        elapsed = time.time() - self.start_time
        eta = (elapsed / self.current * (self.total - self.current)) if self.current else 0
        status = f" ETA: {eta:.0f}s" if self.current < self.total else " Done!"
        line = f"\r\033[32m{self.desc}\033[0m |{bar}| {pct:5.1f}% {status} {postfix}"
        sys.stdout.write(line)
        sys.stdout.flush()
        if self.current >= self.total:
            sys.stdout.write("\n")


# ── Misc Helpers ──────────────────────────────────────────────────────────────

def format_size(num_bytes: int) -> str:
    """Human-readable file size."""
    for unit in ["B", "KB", "MB", "GB"]:
        if num_bytes < 1024:
            return f"{num_bytes:.1f} {unit}"
        num_bytes /= 1024
    return f"{num_bytes:.1f} TB"


def risk_label(probability: float) -> str:
    """Convert a probability score to a risk label."""
    if probability >= 0.80:
        return "CRITICAL"
    elif probability >= 0.60:
        return "HIGH"
    elif probability >= 0.40:
        return "MEDIUM"
    elif probability >= 0.20:
        return "LOW"
    else:
        return "SAFE"


def risk_color(label: str) -> str:
    """ANSI color for a risk label."""
    colors = {
        "CRITICAL": "\033[31m",
        "HIGH":     "\033[31m",
        "MEDIUM":   "\033[33m",
        "LOW":      "\033[32m",
        "SAFE":     "\033[32m",
    }
    return colors.get(label, "\033[0m")


RESET = "\033[0m"
