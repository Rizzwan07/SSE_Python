"""Phase 5 final QA checklist – verifies every required scenario end-to-end."""
import os
import sys
from datetime import date, timedelta

DB = os.path.join(os.path.dirname(__file__), "leave_manager.db")
if os.path.exists(DB):
    os.remove(DB)

from app import create_app
from db import get_db

app = create_app()
c = app.test_client()

results = []


def record(name, condition):
    """Record pass/fail for a QA checklist item."""
    status = "PASS" if condition else "FAIL"
    results.append((name, status, condition))
    print(f"  {status}  {name}")


def get_user(username):
    """Fetch a user row by username."""
    with app.app_context():
        return get_db().execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()


def get_leave_by_reason(reason):
    """Fetch a leave request row by reason."""
    with app.app_context():
        return get_db().execute(
            "SELECT * FROM leave_requests WHERE reason = ?", (reason,)
        ).fetchone()


print("\n=== Phase 5 Final QA Checklist ===\n")

# Pick deterministic future weekday dates relative to today
today = date.today()
# Find next Monday
days_to_mon = (7 - today.weekday()) % 7 or 7
mon = today + timedelta(days=days_to_mon)
tue = mon + timedelta(days=1)
wed = mon + timedelta(days=2)
thu = mon + timedelta(days=3)
sun = mon + timedelta(days=6)  # Sunday of that week
yesterday = today - timedelta(days=1)

# 1. Lockout
for _ in range(3):
    c.post("/login", data={"username": "alice", "password": "wrong"})
r_locked = c.post(
    "/login",
    data={"username": "alice", "password": "alice123"},
    follow_redirects=True,
)
alice_row = get_user("alice")
record(
    "1. Lockout (3 failed attempts locks & blocks correct password)",
    alice_row["is_locked"] == 1 and "Account locked" in r_locked.data.decode(),
)

# 2. Unlock
c.post("/login", data={"username": "manager", "password": "manager123"})
c.post(f"/manager/unlock/{alice_row['id']}", follow_redirects=True)
c.get("/logout")
r_unlocked = c.post(
    "/login",
    data={"username": "alice", "password": "alice123"},
    follow_redirects=True,
)
alice_after = get_user("alice")
record(
    "2. Unlock (resets lock & restores login)",
    alice_after["is_locked"] == 0
    and alice_after["failed_attempts"] == 0
    and "Employee Dashboard" in r_unlocked.data.decode(),
)

# 3. Past date
r_past = c.post(
    "/employee/apply",
    data={
        "from_date": yesterday.isoformat(),
        "to_date": today.isoformat(),
        "reason": "Past test",
    },
    follow_redirects=True,
)
record(
    "3. Past date rejected",
    "past" in r_past.data.decode().lower() and get_leave_by_reason("Past test") is None,
)

# 4. to < from
r_rev = c.post(
    "/employee/apply",
    data={
        "from_date": wed.isoformat(),
        "to_date": mon.isoformat(),
        "reason": "Reversed test",
    },
    follow_redirects=True,
)
record(
    "4. to < from rejected",
    "before" in r_rev.data.decode().lower() and get_leave_by_reason("Reversed test") is None,
)

# 5. Overlap (Pending, Approved, Rejected-allowed)
# Create a Pending request Mon-Tue
c.post(
    "/employee/apply",
    data={"from_date": mon.isoformat(), "to_date": tue.isoformat(), "reason": "Pending Base"},
)
r_ov_pend = c.post(
    "/employee/apply",
    data={"from_date": tue.isoformat(), "to_date": wed.isoformat(), "reason": "Overlap Pending"},
    follow_redirects=True,
)
overlap_pending_blocked = "overlap" in r_ov_pend.data.decode().lower()

# Approve Pending Base -> now Approved, then test overlap
pend_req = get_leave_by_reason("Pending Base")
c.get("/logout")
c.post("/login", data={"username": "manager", "password": "manager123"})
c.post(f"/manager/approve/{pend_req['id']}")
c.get("/logout")
c.post("/login", data={"username": "alice", "password": "alice123"})

r_ov_app = c.post(
    "/employee/apply",
    data={"from_date": mon.isoformat(), "to_date": mon.isoformat(), "reason": "Overlap Approved"},
    follow_redirects=True,
)
overlap_approved_blocked = "overlap" in r_ov_app.data.decode().lower()

# Create a request on Thu, reject it, then re-apply on Thu -> allowed
c.post(
    "/employee/apply",
    data={"from_date": thu.isoformat(), "to_date": thu.isoformat(), "reason": "To Be Rejected"},
)
rej_req = get_leave_by_reason("To Be Rejected")
c.get("/logout")
c.post("/login", data={"username": "manager", "password": "manager123"})
c.post(f"/manager/reject/{rej_req['id']}")
c.get("/logout")
c.post("/login", data={"username": "alice", "password": "alice123"})

r_ov_rej = c.post(
    "/employee/apply",
    data={"from_date": thu.isoformat(), "to_date": thu.isoformat(), "reason": "Reapply After Reject"},
    follow_redirects=True,
)
rejected_allowed = get_leave_by_reason("Reapply After Reject") is not None

record(
    "5. Overlap (Pending blocked, Approved blocked, Rejected allowed)",
    overlap_pending_blocked and overlap_approved_blocked and rejected_allowed,
)

# 6. Sunday handling (Sunday-only rejected; Mon-Sun counts 6 days)
r_sun_only = c.post(
    "/employee/apply",
    data={"from_date": sun.isoformat(), "to_date": sun.isoformat(), "reason": "Sunday Only"},
    follow_redirects=True,
)
sunday_only_rejected = "sunday" in r_sun_only.data.decode().lower()

next_mon = mon + timedelta(days=7)
next_sun = next_mon + timedelta(days=6)
c.post(
    "/employee/apply",
    data={"from_date": next_mon.isoformat(), "to_date": next_sun.isoformat(), "reason": "Full Week Excl Sun"},
)
full_week_req = get_leave_by_reason("Full Week Excl Sun")
record(
    "6. Sunday handling (Sunday-only rejected, week excludes Sunday)",
    sunday_only_rejected and full_week_req is not None and full_week_req["days"] == 6,
)

# 7. Balance block (Alice has 10 days left after 2-day approval; request 12 days)
far_mon = mon + timedelta(days=21)
far_sat2 = far_mon + timedelta(days=12)  # 13 calendar days - 1 Sunday = 12 days
c.post(
    "/employee/apply",
    data={"from_date": far_mon.isoformat(), "to_date": far_sat2.isoformat(), "reason": "Over Balance"},
)
over_req = get_leave_by_reason("Over Balance")
c.get("/logout")
c.post("/login", data={"username": "manager", "password": "manager123"})
bal_before_over = get_user("alice")["leave_balance"]
r_over = c.post(f"/manager/approve/{over_req['id']}", follow_redirects=True)
over_after = get_leave_by_reason("Over Balance")
record(
    "7. Balance block (over-balance blocked, stays Pending, balance unchanged)",
    "cannot approve" in r_over.data.decode().lower()
    and over_after["status"] == "Pending"
    and get_user("alice")["leave_balance"] == bal_before_over,
)

# 8. No double-deduct
bal_before_dbl = get_user("alice")["leave_balance"]
c.post(f"/manager/approve/{full_week_req['id']}", follow_redirects=True)
bal_after_first = get_user("alice")["leave_balance"]
r_dbl = c.post(f"/manager/approve/{full_week_req['id']}", follow_redirects=True)
bal_after_second = get_user("alice")["leave_balance"]
record(
    "8. No double-deduct (second approve blocked, balance deducted once)",
    bal_after_first == bal_before_dbl - 6
    and bal_after_second == bal_after_first
    and "already been processed" in r_dbl.data.decode().lower(),
)

# 9. Role access control both ways
r_mgr_emp_dash = c.get("/employee/dashboard")
r_mgr_emp_apply = c.get("/employee/apply")
c.get("/logout")
c.post("/login", data={"username": "bob", "password": "bob123"})
r_emp_mgr_dash = c.get("/manager/dashboard")
r_emp_mgr_app = c.post(f"/manager/approve/{over_req['id']}")
record(
    "9. Role access control both ways (employee<->manager blocked)",
    r_mgr_emp_dash.status_code == 302
    and r_mgr_emp_apply.status_code == 302
    and r_emp_mgr_dash.status_code == 302
    and r_emp_mgr_app.status_code == 302,
)

# 10. Logout (clears session, protected routes redirect, no-cache headers)
r_protected_headers = c.get("/employee/dashboard").headers.get("Cache-Control", "")
c.get("/logout", follow_redirects=True)
r_after_logout = c.get("/employee/dashboard")
record(
    "10. Logout (clears session, redirects to login, no-cache headers)",
    "no-store" in r_protected_headers
    and r_after_logout.status_code == 302
    and "/login" in r_after_logout.headers.get("Location", ""),
)

passed = sum(1 for _, _, ok in results if ok)
failed = len(results) - passed
print(f"\n  QA Summary: {passed}/{len(results)} passed, {failed} failed\n")
sys.exit(0 if failed == 0 else 1)
