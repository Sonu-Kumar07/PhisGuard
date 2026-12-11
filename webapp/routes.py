"""
PhisGuard Web Routes
=====================
Flask routes for the web dashboard and REST API.
"""

import io
import json
import time
from pathlib import Path

from flask import (
    Blueprint,
    jsonify,
    render_template,
    request,
    send_file,
)

from phisguard.config import CONFIG
from phisguard.predictor import PhisGuardPredictor
from phisguard.explainer import PhishingExplainer
from phisguard.live_monitor import LIVE_MONITOR, DEFAULT_PROVIDERS
from phisguard.utils import get_logger

logger = get_logger(__name__)

main_bp = Blueprint("main", __name__)

# Global predictor instance (lazy-loaded)
_predictor: PhisGuardPredictor = None
_explainer = PhishingExplainer()

# In-memory stats (replace with DB in production)
_stats = {
    "total_analyzed": 0,
    "phishing_detected": 0,
    "legitimate_detected": 0,
    "analysis_history": [],
}


def get_predictor() -> PhisGuardPredictor:
    """Return the lazy-loaded predictor instance."""
    global _predictor
    if _predictor is None:
        _predictor = PhisGuardPredictor()
        try:
            _predictor.load()
        except Exception as e:
            logger.warning(f"Models not fully loaded (run training first): {e}")
    return _predictor


# ── Page Routes ───────────────────────────────────────────────────────────────

@main_bp.route("/favicon.ico")
def favicon():
    """Silence browser favicon 404."""
    return ("", 204)

@main_bp.route("/")
def index():
    """Dashboard home page."""
    stats = {**_stats}
    stats.pop("analysis_history", None)
    detection_rate = (
        round(_stats["phishing_detected"] / max(_stats["total_analyzed"], 1) * 100, 1)
    )
    return render_template("index.html", stats=stats, detection_rate=detection_rate)


@main_bp.route("/analyze")
def analyze_page():
    """Email analysis input page."""
    return render_template("analyze.html")


@main_bp.route("/results")
def results_page():
    """Results display page (last analysis)."""
    history = _stats["analysis_history"]
    last = history[-1] if history else None
    return render_template("results.html", result=last)


@main_bp.route("/live")
def live_monitor_page():
    """Real-Time Live Inbox Guardian page."""
    status = LIVE_MONITOR.get_status()
    return render_template("live_monitor.html", status=status, providers=DEFAULT_PROVIDERS)


# ── API Routes ────────────────────────────────────────────────────────────────

@main_bp.route("/api/analyze", methods=["POST"])
def api_analyze():
    """
    POST /api/analyze
    Body: { "email": "<raw email text>" }
          or multipart form with 'email_file' field
    Returns: JSON analysis result
    """
    predictor = get_predictor()
    email_text = ""

    # Handle file upload
    if "email_file" in request.files:
        file = request.files["email_file"]
        if file.filename:
            try:
                email_text = file.read().decode("utf-8", errors="replace")
            except Exception as e:
                return jsonify({"error": f"File read failed: {e}"}), 400

    # Handle JSON body
    if not email_text:
        data = request.get_json(silent=True) or {}
        email_text = data.get("email", "").strip()

    # Handle form data
    if not email_text:
        email_text = request.form.get("email", "").strip()

    if not email_text:
        return jsonify({"error": "No email content provided"}), 400

    if len(email_text) > CONFIG.web.max_content_length:
        return jsonify({"error": "Email text too large"}), 413

    try:
        result = predictor.predict_text(email_text)
        result_dict = result.to_dict()

        # Generate explanation using decoded subject + body (not raw SMTP headers)
        readable_text = result_dict.get("email_metadata", {}).get("readable_text", email_text)
        explanation = _explainer.explain(result_dict, readable_text)
        result_dict["explanation_detail"] = explanation

        # Update stats
        _stats["total_analyzed"] += 1
        if result.is_phishing:
            _stats["phishing_detected"] += 1
        else:
            _stats["legitimate_detected"] += 1

        # Save to history (keep last 100)
        _stats["analysis_history"].append({
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "is_phishing": result.is_phishing,
            "confidence": result.confidence,
            "risk_level": result.risk_level,
            "preview": email_text[:100] + "..." if len(email_text) > 100 else email_text,
        })
        if len(_stats["analysis_history"]) > 100:
            _stats["analysis_history"] = _stats["analysis_history"][-100:]

        return jsonify(result_dict), 200

    except Exception as e:
        logger.error(f"Analysis error: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@main_bp.route("/api/batch", methods=["POST"])
def api_batch():
    """
    POST /api/batch
    Body: { "emails": ["email1", "email2", ...] }
    Returns: { "results": [...], "summary": {...} }
    """
    predictor = get_predictor()
    data = request.get_json(silent=True) or {}
    emails = data.get("emails", [])

    if not emails:
        return jsonify({"error": "No emails provided"}), 400
    if len(emails) > 100:
        return jsonify({"error": "Max 100 emails per batch"}), 400

    try:
        results = predictor.predict_batch(emails, show_progress=False)
        result_dicts = [r.to_dict() for r in results]

        phishing_count = sum(1 for r in results if r.is_phishing)
        summary = {
            "total": len(results),
            "phishing": phishing_count,
            "legitimate": len(results) - phishing_count,
            "phishing_rate": round(phishing_count / len(results) * 100, 1),
        }

        return jsonify({"results": result_dicts, "summary": summary}), 200

    except Exception as e:
        logger.error(f"Batch analysis error: {e}")
        return jsonify({"error": str(e)}), 500


@main_bp.route("/api/stats")
def api_stats():
    """GET /api/stats — Return dashboard statistics."""
    phishing_count = _stats["phishing_detected"]
    total = _stats["total_analyzed"]
    history = _stats["analysis_history"][-20:]  # Last 20 for chart

    # Build time-series data for chart
    chart_data = {
        "labels": [h["timestamp"].split()[1] for h in history],
        "phishing": [1 if h["is_phishing"] else 0 for h in history],
        "confidence": [h["confidence"] for h in history],
    }

    return jsonify({
        "total_analyzed": total,
        "phishing_detected": phishing_count,
        "legitimate_detected": _stats["legitimate_detected"],
        "detection_rate": round(phishing_count / max(total, 1) * 100, 1),
        "chart_data": chart_data,
    })


@main_bp.route("/api/health")
def health():
    """GET /api/health — Health check endpoint."""
    return jsonify({
        "status": "healthy",
        "version": "1.0.0",
        "models_loaded": _predictor is not None and _predictor._loaded,
    })


@main_bp.route("/api/history")
def api_history():
    """GET /api/history — Return analysis history."""
    limit = int(request.args.get("limit", 20))
    history = _stats["analysis_history"][-limit:]
    return jsonify({"history": history, "total": _stats["total_analyzed"]})


# ── Live Inbox Guardian API ───────────────────────────────────────────────────

@main_bp.route("/api/live/providers")
def api_live_providers():
    """GET /api/live/providers — Return list of supported email providers."""
    return jsonify(DEFAULT_PROVIDERS)


@main_bp.route("/api/live/test", methods=["POST"])
def api_live_test():
    """
    POST /api/live/test
    Body: { "email": str, "password": str, "host": str, "port": int }
    """
    data = request.get_json(silent=True) or {}
    email_addr = data.get("email", "").strip()
    password = data.get("password", "").strip()
    host = data.get("host", "").strip()
    port = int(data.get("port", 993))

    if not email_addr or not password or not host:
        return jsonify({"success": False, "message": "Email, password/token, and host are required."}), 400

    result = LIVE_MONITOR.test_connection(host, port, email_addr, password)
    status_code = 200 if result["success"] else 400
    return jsonify(result), status_code


@main_bp.route("/api/live/connect", methods=["POST"])
def api_live_connect():
    """
    POST /api/live/connect
    Grant permission and start the live inbox scanner daemon.
    Body: { "email": str, "password": str, "host": str, "port": int, "provider": str }
    """
    data = request.get_json(silent=True) or {}
    email_addr = data.get("email", "").strip()
    password = data.get("password", "").strip()
    provider = data.get("provider", "gmail").lower()
    host = data.get("host", "").strip()
    port = int(data.get("port", 993))
    poll_interval = int(data.get("poll_interval", 15))

    # Resolve default host if omitted
    if not host and provider in DEFAULT_PROVIDERS:
        host = DEFAULT_PROVIDERS[provider]["host"]
        port = DEFAULT_PROVIDERS[provider]["port"]

    if not email_addr or not password or not host:
        return jsonify({"success": False, "message": "Email, App Password, and IMAP host are required."}), 400

    # Ensure predictor is wired to monitor
    LIVE_MONITOR.predictor = get_predictor()

    result = LIVE_MONITOR.start_monitoring(
        host=host,
        port=port,
        email_address=email_addr,
        password=password,
        provider=provider,
        poll_interval_seconds=poll_interval,
        scan_unread_on_start=False,
    )
    status_code = 200 if result["success"] else 400
    return jsonify(result), status_code


@main_bp.route("/api/live/disconnect", methods=["POST"])
def api_live_disconnect():
    """POST /api/live/disconnect — Revoke live monitoring and stop daemon."""
    result = LIVE_MONITOR.stop_monitoring()
    return jsonify(result), 200


@main_bp.route("/api/live/status")
def api_live_status():
    """GET /api/live/status — Live telemetry, stats, and recent scanned events."""
    status = LIVE_MONITOR.get_status()
    return jsonify(status)


@main_bp.route("/api/live/scan-now", methods=["POST"])
def api_live_scan_now():
    """
    POST /api/live/scan-now
    Trigger an immediate scan of the latest emails from inbox.
    """
    if not LIVE_MONITOR.is_connected:
        return jsonify({"success": False, "message": "Live monitor is not connected"}), 400

    data = request.get_json(silent=True) or {}
    limit = min(int(data.get("limit", 5)), 20)

    try:
        scanned = LIVE_MONITOR.scan_inbox_now(limit=limit)
        return jsonify({
            "success": True,
            "scanned_count": len(scanned),
            "events": scanned,
        })
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
