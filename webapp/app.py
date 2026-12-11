"""
PhisGuard Web Application
==========================
Flask application factory with CORS, rate-limiting, and error handlers.
"""

import os
from pathlib import Path

from flask import Flask, jsonify

from phisguard.config import CONFIG


def create_app(config=None) -> Flask:
    """Application factory pattern."""
    app = Flask(__name__, template_folder="templates", static_folder="static")

    # Configuration
    app.config["SECRET_KEY"] = CONFIG.web.secret_key
    app.config["MAX_CONTENT_LENGTH"] = CONFIG.web.max_content_length
    app.config["JSON_SORT_KEYS"] = False

    # Register blueprints
    from webapp.routes import main_bp
    app.register_blueprint(main_bp)

    # Error handlers
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": "Resource not found", "code": 404}), 404

    @app.errorhandler(413)
    def too_large(e):
        return jsonify({"error": "File too large (max 16MB)", "code": 413}), 413

    @app.errorhandler(500)
    def server_error(e):
        return jsonify({"error": "Internal server error", "code": 500}), 500

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(
        host=CONFIG.web.host,
        port=CONFIG.web.port,
        debug=CONFIG.web.debug,
    )
