"""Authentication blueprint – login, logout, session handling."""

import functools

from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from db import get_db

auth_bp = Blueprint("auth", __name__)

MAX_FAILED_ATTEMPTS = 3


# ── decorators ───────────────────────────────────────────────────────


def login_required(view):
    """Redirect unauthenticated users to the login page."""

    @functools.wraps(view)
    def wrapped_view(**kwargs):
        if session.get("user_id") is None:
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("auth.login"))
        return view(**kwargs)

    return wrapped_view


def manager_required(view):
    """Restrict access to users with the manager role."""

    @functools.wraps(view)
    @login_required
    def wrapped_view(**kwargs):
        if session.get("role") != "manager":
            flash("Access denied. Manager privileges required.", "danger")
            return redirect(url_for("employee.dashboard"))
        return view(**kwargs)

    return wrapped_view


def employee_required(view):
    """Restrict access to users with the employee role."""

    @functools.wraps(view)
    @login_required
    def wrapped_view(**kwargs):
        if session.get("role") != "employee":
            flash("Access denied.", "danger")
            return redirect(url_for("manager.dashboard"))
        return view(**kwargs)

    return wrapped_view


# ── routes ───────────────────────────────────────────────────────────


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Render the login form on GET; authenticate the user on POST."""
    # Already logged-in users go straight to their dashboard
    if session.get("user_id"):
        if session.get("role") == "manager":
            return redirect(url_for("manager.dashboard"))
        return redirect(url_for("employee.dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        db = get_db()

        user = db.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()

        # Unknown username – generic message, no attempt info
        if user is None:
            flash("Invalid username or password.", "danger")
            return render_template("login.html")

        # Locked account
        if user["is_locked"]:
            flash("Account locked. Contact your manager.", "danger")
            return render_template("login.html")

        # Wrong password on a known, unlocked account
        if not check_password_hash(user["password_hash"], password):
            new_attempts = user["failed_attempts"] + 1

            if new_attempts >= MAX_FAILED_ATTEMPTS:
                db.execute(
                    "UPDATE users SET failed_attempts = ?, is_locked = 1 "
                    "WHERE id = ?",
                    (new_attempts, user["id"]),
                )
                db.commit()
                flash("Account locked. Contact your manager.", "danger")
            else:
                db.execute(
                    "UPDATE users SET failed_attempts = ? WHERE id = ?",
                    (new_attempts, user["id"]),
                )
                db.commit()
                remaining = MAX_FAILED_ATTEMPTS - new_attempts
                flash(
                    f"Invalid username or password. "
                    f"{remaining} attempt(s) remaining.",
                    "danger",
                )
            return render_template("login.html")

        # ── success ──────────────────────────────────────────────────
        db.execute(
            "UPDATE users SET failed_attempts = 0 WHERE id = ?",
            (user["id"],),
        )
        db.commit()

        session.clear()
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        session["full_name"] = user["full_name"]
        session["role"] = user["role"]

        if user["role"] == "manager":
            return redirect(url_for("manager.dashboard"))
        return redirect(url_for("employee.dashboard"))

    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    """Clear the session and redirect to the login page."""
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))
