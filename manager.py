"""Manager blueprint – manager-facing views."""

from datetime import date

from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    url_for,
)

from auth import manager_required
from db import get_db
from leave_rules import can_approve_leave

manager_bp = Blueprint("manager", __name__, url_prefix="/manager")


@manager_bp.route("/dashboard")
@manager_required
def dashboard():
    """Show pending leave requests and locked user accounts."""
    db = get_db()

    pending = db.execute(
        "SELECT lr.*, u.full_name, u.leave_balance "
        "FROM leave_requests lr "
        "JOIN users u ON lr.user_id = u.id "
        "WHERE lr.status = 'Pending' "
        "ORDER BY lr.created_at ASC",
    ).fetchall()

    locked = db.execute(
        "SELECT id, username, full_name FROM users WHERE is_locked = 1",
    ).fetchall()

    today_str = date.today().isoformat()
    on_leave_today = db.execute(
        "SELECT COUNT(DISTINCT user_id) AS cnt FROM leave_requests "
        "WHERE status = 'Approved' AND from_date <= ? AND to_date >= ?",
        (today_str, today_str),
    ).fetchone()["cnt"]

    return render_template(
        "manager_dashboard.html",
        pending=pending,
        locked=locked,
        on_leave_today=on_leave_today,
    )


@manager_bp.route("/approve/<int:request_id>", methods=["POST"])
@manager_required
def approve(request_id):
    """Approve a pending request: deduct balance in one transaction."""
    db = get_db()

    leave = db.execute(
        "SELECT lr.*, u.leave_balance, u.full_name "
        "FROM leave_requests lr "
        "JOIN users u ON lr.user_id = u.id "
        "WHERE lr.id = ?",
        (request_id,),
    ).fetchone()

    if leave is None:
        flash("Leave request not found.", "danger")
        return redirect(url_for("manager.dashboard"))

    if leave["status"] != "Pending":
        flash("This request has already been processed.", "warning")
        return redirect(url_for("manager.dashboard"))

    if not can_approve_leave(leave["days"], leave["leave_balance"]):
        flash(
            f"Cannot approve: {leave['full_name']} has only "
            f"{leave['leave_balance']} day(s) remaining but requested "
            f"{leave['days']} day(s).",
            "danger",
        )
        return redirect(url_for("manager.dashboard"))

    # Atomic update – the WHERE clause guards against double-approve
    rows = db.execute(
        "UPDATE leave_requests SET status = 'Approved' "
        "WHERE id = ? AND status = 'Pending'",
        (request_id,),
    ).rowcount

    if rows:
        db.execute(
            "UPDATE users SET leave_balance = leave_balance - ? "
            "WHERE id = ?",
            (leave["days"], leave["user_id"]),
        )
    db.commit()

    flash(f"Leave request for {leave['full_name']} approved.", "success")
    return redirect(url_for("manager.dashboard"))


@manager_bp.route("/reject/<int:request_id>", methods=["POST"])
@manager_required
def reject(request_id):
    """Reject a pending request (no balance change)."""
    db = get_db()

    leave = db.execute(
        "SELECT id, status FROM leave_requests WHERE id = ?",
        (request_id,),
    ).fetchone()

    if leave is None:
        flash("Leave request not found.", "danger")
        return redirect(url_for("manager.dashboard"))

    if leave["status"] != "Pending":
        flash("This request has already been processed.", "warning")
        return redirect(url_for("manager.dashboard"))

    db.execute(
        "UPDATE leave_requests SET status = 'Rejected' WHERE id = ?",
        (request_id,),
    )
    db.commit()

    flash("Leave request rejected.", "info")
    return redirect(url_for("manager.dashboard"))


@manager_bp.route("/unlock/<int:user_id>", methods=["POST"])
@manager_required
def unlock(user_id):
    """Unlock a locked user account and reset failed attempts."""
    db = get_db()

    user = db.execute(
        "SELECT id, full_name, is_locked FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()

    if user is None:
        flash("User not found.", "danger")
        return redirect(url_for("manager.dashboard"))

    if not user["is_locked"]:
        flash("Account is not locked.", "warning")
        return redirect(url_for("manager.dashboard"))

    db.execute(
        "UPDATE users SET is_locked = 0, failed_attempts = 0 WHERE id = ?",
        (user_id,),
    )
    db.commit()

    flash(f"Account for {user['full_name']} has been unlocked.", "success")
    return redirect(url_for("manager.dashboard"))
