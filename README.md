# Leave Manager

A lightweight employee leave management web application built with **Python 3**, **Flask**, **Jinja2**, **SQLite** (`sqlite3`), **Werkzeug** password hashing, and **Bootstrap 5** (CDN).

---

## Setup & Run

1. **Create and activate a virtual environment** (Windows PowerShell):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
   *(On macOS/Linux: `python3 -m venv .venv && source .venv/bin/activate`)*

2. **Install dependencies** (Flask only):
   ```powershell
   pip install -r requirements.txt
   ```

3. **Run the application**:
   ```powershell
   python app.py
   ```
   Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.

4. **Run unit tests**:
   ```powershell
   python test_leave_rules.py
   ```

---

## Demo Credentials

On first startup (when the `users` table is empty), the app automatically creates the database (`leave_manager.db`) and seeds these demo accounts (printed to console once):

| Role | Username | Password | Initial Balance |
| :--- | :--- | :--- | :--- |
| Manager | `manager` | `manager123` | 12 days |
| Employee | `alice` | `alice123` | 12 days |
| Employee | `bob` | `bob123` | 12 days |
| Employee | `carol` | `carol123` | 12 days |

---

## Project Structure

```text
Leave Manager/
├── app.py                   # App factory, blueprint registration, no-cache headers
├── db.py                    # SQLite connection management, schema, seed data
├── auth.py                  # Auth blueprint: login, logout, role decorators
├── employee.py              # Employee blueprint: dashboard and leave application
├── manager.py               # Manager blueprint: approve, reject, unlock accounts
├── leave_rules.py           # Pure business-logic functions (no Flask/DB)
├── test_leave_rules.py      # Assert-based unit tests for leave_rules.py
├── requirements.txt         # Flask dependency
├── static/
│   └── style.css            # Custom CSS overrides
└── templates/
    ├── base.html            # Base layout with Bootstrap 5 CDN, navbar, flash alerts
    ├── login.html           # Centered sign-in card
    ├── employee_dashboard.html
    ├── apply_leave.html
    └── manager_dashboard.html
```

---

## Business Rules Implemented

- **Authentication & Lockout**:
  - Passwords are stored as Werkzeug salted hashes.
  - 3 consecutive failed login attempts on a valid username permanently lock the account (`is_locked = 1`) until a manager unlocks it.
  - Unknown usernames show a generic error without revealing whether the account exists; valid unlocked accounts show remaining attempts.
  - Successful login resets `failed_attempts` to `0`.
  - Protected HTML responses include `Cache-Control: no-cache, no-store, must-revalidate` headers so browser Back after logout cannot display protected pages.
- **Role-Based Access Control**:
  - Employees can only access `/employee/*` routes; managers can only access `/manager/*` routes.
- **Leave Validation (`leave_rules.py`)**:
  - Valid `YYYY-MM-DD` date formats required.
  - `from_date` cannot be in the past (`today` is allowed).
  - `to_date` cannot be before `from_date`.
  - `reason` cannot be empty after stripping whitespace.
  - **Sunday Exclusion**: Leave day counts are inclusive of start and end dates, excluding Sundays. A Sunday-only range (0 working days) is rejected.
  - **Overlap Check**: Requests overlapping (inclusive) with any existing `Pending` or `Approved` request are rejected. `Rejected` requests do not block new requests.
- **Manager Approval & Balance**:
  - Approving a `Pending` request checks that `days <= leave_balance`; insufficient balance blocks approval and leaves the request `Pending`.
  - Approval updates the request status to `Approved` and deducts `days` from `leave_balance` atomically in a single transaction, preventing double deduction.
  - Rejecting a request sets status to `Rejected` with no balance change.
  - Unlocking a locked account resets `is_locked = 0` and `failed_attempts = 0`.
