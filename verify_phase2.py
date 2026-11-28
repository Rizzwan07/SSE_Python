"""Phase 2 verification – run against a fresh DB."""
import os, sys, sqlite3

# Ensure fresh DB
DB_PATH = os.path.join(os.path.dirname(__file__), "leave_manager.db")
if os.path.exists(DB_PATH):
    os.remove(DB_PATH)

from app import create_app

app = create_app()
client = app.test_client()

passed = 0
failed = 0

def check(label, condition):
    global passed, failed
    if condition:
        print(f"  PASS  {label}")
        passed += 1
    else:
        print(f"  FAIL  {label}")
        failed += 1

print("\n=== Phase 2 Verification ===\n")

# ── 1. Wrong password x3 locks account ────────────────────────────
print("[1] Wrong password x3 locks account (alice)")
for i in range(1, 4):
    r = client.post("/login", data={"username": "alice", "password": "wrong"},
                     follow_redirects=True)
    html = r.data.decode()
    if i < 3:
        check(f"  Attempt {i}: shows remaining attempts",
              "attempt(s) remaining" in html)
    else:
        check(f"  Attempt {i}: account locked message",
              "Account locked" in html)

# Verify DB flag
with app.app_context():
    from db import get_db
    db = get_db()
    row = db.execute("SELECT is_locked, failed_attempts FROM users WHERE username='alice'").fetchone()
    check("  DB: is_locked=1", row["is_locked"] == 1)
    check("  DB: failed_attempts=3", row["failed_attempts"] == 3)

# ── 2. Correct password fails when locked ─────────────────────────
print("\n[2] Correct password still fails when locked")
r = client.post("/login", data={"username": "alice", "password": "alice123"},
                 follow_redirects=True)
check("  Locked account rejected with correct password",
      "Account locked" in r.data.decode())

# ── 3. Successful login for unlocked user (bob) ──────────────────
print("\n[3] Successful login (bob)")
r = client.post("/login", data={"username": "bob", "password": "bob123"},
                 follow_redirects=True)
html = r.data.decode()
check("  Redirected to employee dashboard",
      "Employee Dashboard" in html)
check("  Shows full name",
      "Bob Brown" in html)

# ── 4. Logged-in user hitting /login redirects to dashboard ──────
print("\n[4] Logged-in user hitting /login redirects")
r = client.get("/login")
check("  /login returns 302 redirect", r.status_code == 302)
check("  Redirect target contains /employee/dashboard",
      "/employee/dashboard" in r.headers.get("Location", ""))

# ── 5. Employee cannot access manager URL ─────────────────────────
print("\n[5] Employee cannot access /manager/dashboard")
r = client.get("/manager/dashboard", follow_redirects=True)
html = r.data.decode()
check("  Denied with flash message",
      "Manager privileges required" in html or "Access denied" in html)

# ── 6. Logout clears session ─────────────────────────────────────
print("\n[6] Logout clears session")
r = client.get("/logout", follow_redirects=True)
html = r.data.decode()
check("  Logout message shown", "logged out" in html.lower())

# ── 7. After logout, protected page redirects to login ───────────
print("\n[7] After logout, protected page redirects to login")
r = client.get("/employee/dashboard")
check("  /employee/dashboard returns 302", r.status_code == 302)
check("  Redirects to /login", "/login" in r.headers.get("Location", ""))

# ── 8. No-cache headers on protected pages ───────────────────────
print("\n[8] No-cache headers on protected HTML responses")
client.post("/login", data={"username": "bob", "password": "bob123"})
r = client.get("/employee/dashboard", follow_redirects=True)
cc = r.headers.get("Cache-Control", "")
check("  Cache-Control = no-store", "no-store" in cc)
check("  Pragma = no-cache", r.headers.get("Pragma") == "no-cache")
client.get("/logout")

# ── 9. Manager can log in and see manager dashboard ──────────────
print("\n[9] Manager login and dashboard")
r = client.post("/login", data={"username": "manager", "password": "manager123"},
                 follow_redirects=True)
html = r.data.decode()
check("  Manager sees Manager Dashboard", "Manager Dashboard" in html)

# ── 10. Manager cannot access employee URL ────────────────────────
print("\n[10] Manager cannot access /employee/dashboard")
r = client.get("/employee/dashboard", follow_redirects=True)
html = r.data.decode()
check("  Denied / redirected", "Access denied" in html or "Manager Dashboard" in html)

# ── 11. Unknown username – generic message, no attempt info ──────
client.get("/logout")
print("\n[11] Unknown username gives generic error (no attempt count)")
r = client.post("/login", data={"username": "nobody", "password": "x"},
                 follow_redirects=True)
html = r.data.decode()
check("  Shows generic error", "Invalid username or password" in html)
check("  Does NOT show attempt count", "attempt(s) remaining" not in html)

# ── Summary ──────────────────────────────────────────────────────
print(f"\n{'='*48}")
print(f"  Results: {passed} passed, {failed} failed")
print(f"{'='*48}\n")
sys.exit(0 if failed == 0 else 1)
