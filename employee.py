"""Employee blueprint – employee-facing views."""

from datetime import date, datetime

from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from auth import employee_required
from db import get_db
from leave_rules import count_leave_days, validate_leave_request

employee_bp = Blueprint("employee", __name__, url_prefix="/employee")


@employee_bp.route("/dashboard")
@employee_required
def dashboard():
    """Show leave balance, apply button, and full request history."""
    db = get_db()
    user = db.execute(
        "SELECT leave_balance FROM users WHERE id = ?",
        (session["user_id"],),
    ).fetchone()

    leaves = db.execute(
        "SELECT * FROM leave_requests WHERE user_id = ? "
        "ORDER BY created_at DESC",
        (session["user_id"],),
    ).fetchall()

    pending_count = sum(1 for row in leaves if row["status"] == "Pending")
    approved_count = sum(1 for row in leaves if row["status"] == "Approved")
    leaves_data = [
        {
            "id": row["id"],
            "from_date": row["from_date"],
            "to_date": row["to_date"],
            "days": row["days"],
            "reason": row["reason"],
            "status": row["status"],
        }
        for row in leaves
    ]

    return render_template(
        "employee_dashboard.html",
        balance=user["leave_balance"],
        leaves=leaves,
        pending_count=pending_count,
        approved_count=approved_count,
        leaves_data=leaves_data,
    )


@employee_bp.route("/apply", methods=["GET", "POST"])
@employee_required
def apply_leave():
    """Handle the leave-application form (GET = show, POST = validate & save)."""
    db = get_db()
    user = db.execute(
        "SELECT leave_balance FROM users WHERE id = ?",
        (session["user_id"],),
    ).fetchone()
    balance = user["leave_balance"]

    if request.method == "POST":
        from_str = request.form.get("from_date", "").strip()
        to_str = request.form.get("to_date", "").strip()
        reason = request.form.get("reason", "")

        existing = db.execute(
            "SELECT from_date, to_date, status FROM leave_requests "
            "WHERE user_id = ?",
            (session["user_id"],),
        ).fetchall()
        existing_leaves = [dict(row) for row in existing]

        errors = validate_leave_request(
            from_str, to_str, reason, existing_leaves, date.today()
        )

        if errors:
            field_errors = {"from_date": [], "to_date": [], "reason": [], "range": []}
            for err in errors:
                low = err.lower()
                if "'from'" in low or "past" in low:
                    field_errors["from_date"].append(err)
                elif "'to'" in low or "before" in low:
                    field_errors["to_date"].append(err)
                elif "reason" in low:
                    field_errors["reason"].append(err)
                else:
                    field_errors["range"].append(err)
                    flash(err, "danger")
            return render_template(
                "apply_leave.html",
                from_date=from_str,
                to_date=to_str,
                reason=reason,
                balance=balance,
                field_errors=field_errors,
            )

        from_date = datetime.strptime(from_str, "%Y-%m-%d").date()
        to_date = datetime.strptime(to_str, "%Y-%m-%d").date()
        days = count_leave_days(from_date, to_date)

        db.execute(
            "INSERT INTO leave_requests "
            "(user_id, from_date, to_date, reason, days, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                session["user_id"],
                from_str,
                to_str,
                reason.strip(),
                days,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        db.commit()

        flash("Leave request submitted successfully.", "success")
        return redirect(url_for("employee.dashboard"))

    return render_template(
        "apply_leave.html",
        from_date="",
        to_date="",
        reason="",
        balance=balance,
        field_errors={"from_date": [], "to_date": [], "reason": [], "range": []},
    )


@employee_bp.route("/leave/<int:request_id>/cancel", methods=["POST"])
@employee_required
def cancel_leave(request_id):
    """Cancel (delete) the current employee's own Pending leave request."""
    db = get_db()
    cursor = db.execute(
        "DELETE FROM leave_requests "
        "WHERE id = ? AND user_id = ? AND status = 'Pending'",
        (request_id, session["user_id"]),
    )
    db.commit()

    if cursor.rowcount == 1:
        flash("Leave request cancelled.", "info")
    else:
        flash(
            "This request cannot be cancelled because it was already approved, "
            "rejected, or no longer exists.",
            "warning",
        )

    return redirect(url_for("employee.dashboard"))
