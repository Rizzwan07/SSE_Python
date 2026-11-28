"""Database helpers: connection management, schema creation, and seed data."""

import sqlite3
from flask import g
from werkzeug.security import generate_password_hash

DATABASE = "leave_manager.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    username        TEXT    NOT NULL UNIQUE,
    password_hash   TEXT    NOT NULL,
    full_name       TEXT    NOT NULL,
    role            TEXT    NOT NULL CHECK (role IN ('employee', 'manager')),
    leave_balance   INTEGER NOT NULL DEFAULT 12,
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    is_locked       INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS leave_requests (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    from_date   TEXT    NOT NULL,
    to_date     TEXT    NOT NULL,
    reason      TEXT    NOT NULL,
    days        INTEGER NOT NULL,
    status      TEXT    NOT NULL DEFAULT 'Pending'
                        CHECK (status IN ('Pending', 'Approved', 'Rejected')),
    created_at  TEXT    NOT NULL
);
"""

SEED_USERS = [
    ("manager", "manager123", "Morgan Manager", "manager"),
    ("alice",   "alice123",   "Alice Adams",    "employee"),
    ("bob",     "bob123",     "Bob Brown",      "employee"),
    ("carol",   "carol123",   "Carol Clark",    "employee"),
]


def get_db():
    """Return the per-request database connection, creating it if needed."""
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(exc=None):
    """Close the database connection at the end of the request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create tables and seed demo users if the users table is empty."""
    db = get_db()
    db.executescript(SCHEMA)

    row = db.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()
    if row["cnt"] == 0:
        for username, password, full_name, role in SEED_USERS:
            db.execute(
                "INSERT INTO users (username, password_hash, full_name, role) "
                "VALUES (?, ?, ?, ?)",
                (username, generate_password_hash(password), full_name, role),
            )
        db.commit()
        print("\n── Demo credentials seeded ─────────────────────")
        print("  Role      │ Username │ Password")
        print("  ──────────┼──────────┼──────────")
        for username, password, _, role in SEED_USERS:
            print(f"  {role:<9} │ {username:<8} │ {password}")
        print("────────────────────────────────────────────────\n")
