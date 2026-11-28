"""Quick integration smoke-test for Phase 3 employee features."""
import os, sys

DB = os.path.join(os.path.dirname(__file__), "leave_manager.db")
if os.path.exists(DB):
    os.remove(DB)

from app import create_app

app = create_app()
c = app.test_client()

passed = failed = 0
def check(label, cond):
    global passed, failed
    if cond:
        print(f"  PASS  {label}"); passed += 1
    else:
        print(f"  FAIL  {label}"); failed += 1

print("\n=== Phase 3 Integration ===\n")

# Login as bob (employee)
c.post("/login", data={"username": "bob", "password": "bob123"})

# 1. Dashboard shows balance and Apply button
r = c.get("/employee/dashboard")
html = r.data.decode()
check("Dashboard shows balance card", "Leave Balance" in html)
check("Dashboard has Apply button", "Apply for Leave" in html)
check("No requests yet message", "No leave requests yet" in html)

# 2. Apply form renders
r = c.get("/employee/apply")
check("Apply form renders (200)", r.status_code == 200)
check("Apply form has date fields", "from_date" in r.data.decode())

# 3. Submit valid leave
r = c.post("/employee/apply", data={
    "from_date": "2027-01-04",   # Mon
    "to_date":   "2027-01-06",   # Wed
    "reason":    "Family trip",
}, follow_redirects=True)
html = r.data.decode()
check("Redirect to dashboard after submit", "Employee Dashboard" in html)
check("Success flash", "submitted successfully" in html)
check("Leave appears in table", "Family trip" in html)
check("Badge shows Pending", "Pending" in html)

# 4. Submit overlapping leave
r = c.post("/employee/apply", data={
    "from_date": "2027-01-05",
    "to_date":   "2027-01-07",
    "reason":    "Another trip",
}, follow_redirects=True)
check("Overlap rejected", "overlap" in r.data.decode().lower())

# 5. Submit Sunday-only leave (2027-01-10 is a Sunday)
r = c.post("/employee/apply", data={
    "from_date": "2027-01-10",   # Sunday
    "to_date":   "2027-01-10",
    "reason":    "Rest day",
}, follow_redirects=True)
check("Sunday-only rejected", "sunday" in r.data.decode().lower())

# 6. Manager cannot access /employee/apply
c.get("/logout")
c.post("/login", data={"username": "manager", "password": "manager123"})
r = c.get("/employee/apply")
check("Manager blocked from /employee/apply (redirect)", r.status_code == 302)

print(f"\n  {passed} passed, {failed} failed\n")
sys.exit(0 if failed == 0 else 1)
