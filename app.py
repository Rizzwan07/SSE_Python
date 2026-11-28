"""Application factory and entry point for the Leave Manager app."""

import os
from datetime import datetime
from flask import Flask, redirect, session, url_for

from db import close_db, init_db
from auth import auth_bp
from employee import employee_bp
from manager import manager_bp


def _greeting_for_hour(hour):
    """Return a time-of-day greeting for the given 24-hour clock hour."""
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


def _initials_from_name(full_name):
    """Return up to two uppercase initials from a full name."""
    parts = (full_name or "").strip().split()
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][0].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def create_app():
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-in-prod")

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(employee_bp)
    app.register_blueprint(manager_bp)

    # Database teardown
    app.teardown_appcontext(close_db)

    # Initialise DB on first request
    with app.app_context():
        init_db()

    # No-cache headers on HTML responses so Back after logout can't
    # show protected pages.
    @app.after_request
    def add_no_cache_headers(response):
        """Add no-cache headers to HTML responses."""
        if "text/html" in response.content_type:
            response.headers["Cache-Control"] = (
                "no-cache, no-store, must-revalidate"
            )
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

    # Template helpers for greeting, formatted date, and user initials
    @app.template_filter("initials")
    def initials_filter(name):
        """Format a full name as uppercase initials."""
        return _initials_from_name(name)

    @app.context_processor
    def inject_ui_context():
        """Provide greeting, today's date, and current user initials to templates."""
        now = datetime.now()
        return {
            "greeting": _greeting_for_hour(now.hour),
            "today_label": now.strftime("%a, %d %b %Y"),
            "today_iso": now.strftime("%Y-%m-%d"),
            "user_initials": _initials_from_name(session.get("full_name", "")),
        }

    # Root route redirects to login page
    @app.route("/")
    def index():
        """Redirect root URL to the login page."""
        return redirect(url_for("auth.login"))

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(debug=False)
