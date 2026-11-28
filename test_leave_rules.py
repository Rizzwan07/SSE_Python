"""Unit tests for leave_rules.py – pure-function business logic."""

from datetime import date
from leave_rules import (
    is_sunday,
    count_leave_days,
    has_overlapping_leave,
    validate_leave_request,
)


# ── is_sunday ────────────────────────────────────────────────────────

def test_is_sunday_true():
    """2024-01-07 is a Sunday."""
    assert is_sunday(date(2024, 1, 7)) is True

def test_is_sunday_false():
    """2024-01-08 is a Monday."""
    assert is_sunday(date(2024, 1, 8)) is False


# ── count_leave_days ─────────────────────────────────────────────────

def test_count_single_weekday():
    """Monday to Monday = 1 day."""
    assert count_leave_days(date(2024, 1, 8), date(2024, 1, 8)) == 1

def test_count_single_sunday():
    """Sunday-only range = 0 days."""
    assert count_leave_days(date(2024, 1, 7), date(2024, 1, 7)) == 0

def test_count_full_week():
    """Mon 8 Jan – Sun 14 Jan = 6 working days (Sunday excluded)."""
    assert count_leave_days(date(2024, 1, 8), date(2024, 1, 14)) == 6

def test_count_two_weeks():
    """Mon 8 Jan – Sun 21 Jan = 12 working days."""
    assert count_leave_days(date(2024, 1, 8), date(2024, 1, 21)) == 12

def test_count_sunday_to_sunday():
    """Sun 7 Jan to Sun 14 Jan = 8 calendar days, 2 Sundays excluded → 6."""
    assert count_leave_days(date(2024, 1, 7), date(2024, 1, 14)) == 6

def test_count_pure_sunday():
    """Single Sunday → 0 leave days."""
    assert count_leave_days(date(2024, 1, 7), date(2024, 1, 7)) == 0

def test_count_to_before_from():
    """Reversed range returns 0."""
    assert count_leave_days(date(2024, 1, 10), date(2024, 1, 8)) == 0


# ── has_overlapping_leave ────────────────────────────────────────────

def test_overlap_exact_match():
    """Same range overlaps."""
    existing = [{"from_date": "2024-03-04", "to_date": "2024-03-06", "status": "Approved"}]
    assert has_overlapping_leave(existing, date(2024, 3, 4), date(2024, 3, 6)) is True

def test_overlap_partial():
    """Partial overlap at the tail."""
    existing = [{"from_date": "2024-03-04", "to_date": "2024-03-06", "status": "Pending"}]
    assert has_overlapping_leave(existing, date(2024, 3, 5), date(2024, 3, 8)) is True

def test_overlap_one_day_boundary():
    """Overlap on exactly one boundary day (inclusive)."""
    existing = [{"from_date": "2024-03-04", "to_date": "2024-03-06", "status": "Approved"}]
    assert has_overlapping_leave(existing, date(2024, 3, 6), date(2024, 3, 8)) is True

def test_no_overlap_adjacent():
    """Adjacent but not overlapping – existing ends 6th, new starts 7th."""
    existing = [{"from_date": "2024-03-04", "to_date": "2024-03-06", "status": "Approved"}]
    assert has_overlapping_leave(existing, date(2024, 3, 7), date(2024, 3, 8)) is False

def test_rejected_ignored():
    """Rejected leaves do not count as overlapping."""
    existing = [{"from_date": "2024-03-04", "to_date": "2024-03-06", "status": "Rejected"}]
    assert has_overlapping_leave(existing, date(2024, 3, 4), date(2024, 3, 6)) is False

def test_overlap_pending_counts():
    """Pending leaves count as overlapping."""
    existing = [{"from_date": "2024-03-04", "to_date": "2024-03-06", "status": "Pending"}]
    assert has_overlapping_leave(existing, date(2024, 3, 5), date(2024, 3, 5)) is True

def test_no_overlap_no_existing():
    """No existing leaves = no overlap."""
    assert has_overlapping_leave([], date(2024, 3, 4), date(2024, 3, 6)) is False


# ── validate_leave_request ───────────────────────────────────────────

TODAY = date(2024, 6, 10)   # a Monday

def test_validate_valid_request():
    """A perfectly valid request returns no errors."""
    errs = validate_leave_request("2024-06-11", "2024-06-12", "Vacation", [], TODAY)
    assert errs == []

def test_validate_today_allowed():
    """From date = today is accepted."""
    errs = validate_leave_request("2024-06-10", "2024-06-10", "Errand", [], TODAY)
    assert errs == []

def test_validate_bad_from_format():
    """Invalid from-date format."""
    errs = validate_leave_request("not-a-date", "2024-06-12", "Reason", [], TODAY)
    assert any("'From' date format" in e for e in errs)

def test_validate_bad_to_format():
    """Invalid to-date format."""
    errs = validate_leave_request("2024-06-10", "nope", "Reason", [], TODAY)
    assert any("'To' date format" in e for e in errs)

def test_validate_past_from():
    """From date in the past is rejected."""
    errs = validate_leave_request("2024-06-01", "2024-06-05", "Trip", [], TODAY)
    assert any("past" in e.lower() for e in errs)

def test_validate_to_before_from():
    """To date before from date is rejected."""
    errs = validate_leave_request("2024-06-12", "2024-06-10", "Oops", [], TODAY)
    assert any("before" in e.lower() for e in errs)

def test_validate_empty_reason():
    """Blank reason is rejected."""
    errs = validate_leave_request("2024-06-11", "2024-06-12", "   ", [], TODAY)
    assert any("empty" in e.lower() for e in errs)

def test_validate_sunday_only():
    """A range that is only Sundays is rejected (2024-06-16 is a Sunday)."""
    errs = validate_leave_request("2024-06-16", "2024-06-16", "Rest", [], TODAY)
    assert any("sunday" in e.lower() for e in errs)

def test_validate_overlap():
    """Overlapping with an existing Approved leave."""
    existing = [{"from_date": "2024-06-11", "to_date": "2024-06-13", "status": "Approved"}]
    errs = validate_leave_request("2024-06-12", "2024-06-14", "Trip", existing, TODAY)
    assert any("overlap" in e.lower() for e in errs)

def test_validate_no_overlap_with_rejected():
    """Rejected leave doesn't block a new request on the same dates."""
    existing = [{"from_date": "2024-06-11", "to_date": "2024-06-13", "status": "Rejected"}]
    errs = validate_leave_request("2024-06-11", "2024-06-13", "Retry", existing, TODAY)
    assert errs == []


# ── run all tests ────────────────────────────────────────────────────

if __name__ == "__main__":
    import inspect, sys

    tests = [
        (name, obj)
        for name, obj in inspect.getmembers(sys.modules[__name__])
        if name.startswith("test_") and callable(obj)
    ]
    passed = failed = 0
    for name, fn in sorted(tests):
        try:
            fn()
            print(f"  PASS  {name}")
            passed += 1
        except AssertionError as exc:
            print(f"  FAIL  {name}: {exc}")
            failed += 1
    print(f"\n  {passed} passed, {failed} failed")
    sys.exit(0 if failed == 0 else 1)
