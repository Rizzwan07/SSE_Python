"""Pure business-logic helpers for leave management.

All functions in this module are framework-agnostic: no Flask, no DB imports.
They receive plain values and return plain values.
"""

from datetime import datetime, timedelta


def is_sunday(d):
    """Return True if the given date falls on a Sunday."""
    return d.weekday() == 6


def count_leave_days(from_date, to_date):
    """Return the number of leave days (inclusive), excluding Sundays.

    Both *from_date* and *to_date* are ``datetime.date`` objects.
    """
    if to_date < from_date:
        return 0
    days = 0
    current = from_date
    while current <= to_date:
        if not is_sunday(current):
            days += 1
        current += timedelta(days=1)
    return days


def has_overlapping_leave(existing_leaves, from_date, to_date):
    """Return True if the requested range overlaps any Pending or Approved leave.

    *existing_leaves* is a list of dicts / Row objects with keys
    ``from_date``, ``to_date`` (ISO strings), and ``status``.
    Overlap is inclusive on both ends.
    """
    for leave in existing_leaves:
        if leave["status"] not in ("Pending", "Approved"):
            continue
        ex_from = _parse(leave["from_date"])
        ex_to = _parse(leave["to_date"])
        if from_date <= ex_to and ex_from <= to_date:
            return True
    return False


def validate_leave_request(from_str, to_str, reason, existing_leaves, today):
    """Validate a leave-request and return a list of error strings (empty = valid).

    Parameters are raw strings exactly as the form sends them.
    """
    errors = []
    from_date = _try_parse(from_str)
    to_date = _try_parse(to_str)

    if from_date is None:
        errors.append("Invalid 'From' date format. Use YYYY-MM-DD.")
    if to_date is None:
        errors.append("Invalid 'To' date format. Use YYYY-MM-DD.")

    if not reason or not reason.strip():
        errors.append("Reason cannot be empty.")

    if from_date is None or to_date is None:
        return errors

    if from_date < today:
        errors.append("'From' date cannot be in the past.")

    if to_date < from_date:
        errors.append("'To' date cannot be before 'From' date.")
        return errors

    if count_leave_days(from_date, to_date) == 0:
        errors.append("The selected range contains only Sundays.")
        return errors

    if has_overlapping_leave(existing_leaves, from_date, to_date):
        errors.append(
            "This leave request overlaps with an existing Pending or Approved leave."
        )

    return errors


def can_approve_leave(requested_days, current_balance):
    """Return True if the employee's balance covers the requested days."""
    return current_balance >= requested_days


# ── internal helpers ─────────────────────────────────────────────────


def _parse(value):
    """Convert an ISO date string or ``datetime.date`` to a date object."""
    if isinstance(value, datetime):
        return value.date()
    if hasattr(value, "year"):          # already a date
        return value
    return datetime.strptime(value, "%Y-%m-%d").date()


def _try_parse(value):
    """Try to parse *value* as YYYY-MM-DD; return None on failure."""
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None
