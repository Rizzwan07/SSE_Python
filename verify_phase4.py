"""Phase 4 verification – manager approve / reject / unlock flows."""
import os, sys

DB = os.path.join(os.path.dirname(__file__), "leave_manager.db")
if os.path.exists(DB):
    os.remove(DB)

from app import create_app
from db import get_db

app = create_app()
c = app.test_client()

passed = failed = 0
def check(label, cond):
    global passed, failed
    if cond:
        print(f"  PASS  {label}"); passed += 1
    else:
        print(f"  FAIL  {label}"); failed += 1

def get_balance(username):
    with app.app_context():
        db = get_db()
        return db.execute(
            "SELECT leave_balance FROM users WHERE username = ?", (username,)
        ).fetchone()["leave_balance"]

def get_leave_status(leave_id):
    with app.app_context():
        db = get_db()
        return db.execute(
            "SELECT status FROM leave_requests WHERE id = ?", (leave_id,)
        ).fetchone()["status"]

print("\n=== Phase 4 Verification ===\n")

# ── Setup: bob submits a 2-day leave ────────────────────────────────
c.post("/login", data={"username": "bob", "password": "bob123"})
c.post("/employee/apply", data={
    "from_date": "2027-02-01", "to_date": "2027-02-02", "reason": "Trip"
})
# bob submits another 1-day leave for reject test
c.post("/employee/apply", data={
    "from_date": "2027-03-01", "to_date": "2027-03-01", "reason": "Errand"
})
c.get("/logout")

initial_balance = get_balance("bob")
print(f"  Bob's initial balance: {initial_balance}")

# ── Login as manager ────────────────────────────────────────────────
c.post("/login", data={"username": "manager", "password": "manager123"})

# 1. Manager dashboard shows pending requests
print("\n[1] Manager dashboard shows pending requests")
r = c.get("/manager/dashboard")
html = r.data.decode()
check("Pending table visible", "Trip" in html and "Errand" in html)
check("Approve button present", "Approve" in html)
check("Reject button present", "Reject" in html)

# 2. Approve within balance (request id=1, 2 days, balance=12)
print("\n[2] Approve within balance")
r = c.post("/manager/approve/1", follow_redirects=True)
html = r.data.decode()
check("Flash: approved", "approved" in html.lower())
new_balance = get_balance("bob")
check(f"Balance reduced 12 → {new_balance}", new_balance == initial_balance - 2)
check("Request status = Approved", get_leave_status(1) == "Approved")

# 3. Double-approve same request – balance must NOT drop again
print("\n[3] Double-approve same request")
balance_before = get_balance("bob")
r = c.post("/manager/approve/1", follow_redirects=True)
html = r.data.decode()
check("Flash: already processed", "already been processed" in html.lower())
check("Balance unchanged", get_balance("bob") == balance_before)

# 4. Reject (request id=2) – balance unchanged
print("\n[4] Reject leaves balance unchanged")
balance_before = get_balance("bob")
r = c.post("/manager/reject/2", follow_redirects=True)
check("Flash: rejected", "rejected" in r.data.decode().lower())
check("Balance unchanged after reject", get_balance("bob") == balance_before)
check("Request status = Rejected", get_leave_status(2) == "Rejected")

# 5. Approve over balance – create a leave that exceeds remaining
c.get("/logout")
c.post("/login", data={"username": "bob", "password": "bob123"})
# Bob now has 10 days. Submit a 11-day leave (Mon 2027-04-07 to Fri 2027-04-18 excl Sundays)
c.post("/employee/apply", data={
    "from_date": "2027-04-05", "to_date": "2027-04-18", "reason": "Long holiday"
})
c.get("/logout")
c.post("/login", data={"username": "manager", "password": "manager123"})

print("\n[5] Approve over balance is blocked")
balance_before = get_balance("bob")
r = c.post("/manager/approve/3", follow_redirects=True)
html = r.data.decode()
check("Flash: cannot approve (insufficient balance)", "cannot approve" in html.lower())
check("Balance unchanged", get_balance("bob") == balance_before)
check("Request stays Pending", get_leave_status(3) == "Pending")

# 6. Unlock a locked account
print("\n[6] Unlock restores login")
c.get("/logout")
# Lock alice
for _ in range(3):
    c.post("/login", data={"username": "alice", "password": "wrong"})

# Verify alice is locked
r = c.post("/login", data={"username": "alice", "password": "alice123"},
           follow_redirects=True)
check("Alice locked before unlock", "Account locked" in r.data.decode())

# Manager unlocks
c.post("/login", data={"username": "manager", "password": "manager123"})
# Find alice's user id
with app.app_context():
    db = get_db()
    alice_id = db.execute("SELECT id FROM users WHERE username='alice'").fetchone()["id"]

r = c.post(f"/manager/unlock/{alice_id}", follow_redirects=True)
check("Flash: unlocked", "unlocked" in r.data.decode().lower())
c.get("/logout")

# Alice can now log in
r = c.post("/login", data={"username": "alice", "password": "alice123"},
           follow_redirects=True)
check("Alice can log in after unlock", "Employee Dashboard" in r.data.decode())

# 7. Manager cannot access apply route
c.get("/logout")
c.post("/login", data={"username": "manager", "password": "manager123"})
print("\n[7] Manager blocked from /employee/apply")
r = c.get("/employee/apply")
check("Manager cannot reach apply (302 redirect)", r.status_code == 302)

print(f"\n{'='*48}")
print(f"  Results: {passed} passed, {failed} failed")
print(f"{'='*48}\n")
sys.exit(0 if failed == 0 else 1)
