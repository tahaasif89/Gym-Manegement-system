# Database Layer - SQLite (no server needed, the gym.db file is created automatically)
import os
import sqlite3
from datetime import date, timedelta
from flask import g
from werkzeug.security import generate_password_hash

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gym.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS admin (
    admin_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL,
    email TEXT,
    password_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trainers (
    trainer_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT,
    email TEXT,
    specialization TEXT,
    salary REAL,
    joining_date TEXT,
    status TEXT DEFAULT 'Active',
    category TEXT DEFAULT 'General',
    experience_years INTEGER DEFAULT 1,
    shift_time TEXT,
    shift_start TEXT,
    shift_end TEXT,
    monthly_fee REAL DEFAULT 0,
    gender_focus TEXT DEFAULT 'Male',
    photo TEXT
);

CREATE TABLE IF NOT EXISTS members (
    member_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    age INTEGER,
    gender TEXT DEFAULT 'Male',
    phone TEXT NOT NULL UNIQUE,
    cnic TEXT,
    email TEXT,
    address TEXT,
    weight REAL,
    height REAL,
    trainer_id INTEGER,
    joining_date TEXT NOT NULL,
    status TEXT DEFAULT 'Active',
    registration_type TEXT DEFAULT 'Admin',
    password_hash TEXT,
    created_at TEXT DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (trainer_id) REFERENCES trainers(trainer_id)
);

CREATE TABLE IF NOT EXISTS membership_plans (
    plan_id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_name TEXT NOT NULL,
    duration_days INTEGER NOT NULL,
    price REAL NOT NULL,
    description TEXT
);

CREATE TABLE IF NOT EXISTS subscriptions (
    subscription_id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL,
    plan_id INTEGER NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    status TEXT DEFAULT 'Active',
    FOREIGN KEY (member_id) REFERENCES members(member_id) ON DELETE CASCADE,
    FOREIGN KEY (plan_id) REFERENCES membership_plans(plan_id)
);

CREATE TABLE IF NOT EXISTS payments (
    payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL,
    subscription_id INTEGER,
    amount REAL NOT NULL,
    payment_date TEXT NOT NULL,
    payment_method TEXT DEFAULT 'Cash',
    transaction_id TEXT,
    status TEXT DEFAULT 'Paid',
    created_at TEXT DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (member_id) REFERENCES members(member_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS attendance (
    attendance_id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL,
    date TEXT NOT NULL,
    check_in_time TEXT,
    check_out_time TEXT,
    created_at TEXT DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (member_id) REFERENCES members(member_id) ON DELETE CASCADE,
    UNIQUE (member_id, date)
);

CREATE TABLE IF NOT EXISTS gym_timings (
    timing_id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_name TEXT NOT NULL,
    open_time TEXT NOT NULL,
    close_time TEXT NOT NULL,
    days TEXT DEFAULT 'Mon - Sat',
    timing_type TEXT DEFAULT 'Co-Gym',
    note TEXT
);

CREATE TABLE IF NOT EXISTS trainer_attendance (
    attendance_id INTEGER PRIMARY KEY AUTOINCREMENT,
    trainer_id INTEGER NOT NULL,
    date TEXT NOT NULL,
    check_in_time TEXT,
    check_out_time TEXT,
    status TEXT DEFAULT 'Present',
    created_at TEXT DEFAULT (datetime('now','localtime')),
    UNIQUE (trainer_id, date),
    FOREIGN KEY (trainer_id) REFERENCES trainers(trainer_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS trainer_subscriptions (
    subscription_id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL,
    trainer_id INTEGER NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    monthly_fee REAL NOT NULL,
    status TEXT DEFAULT 'Active',
    created_at TEXT DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (member_id) REFERENCES members(member_id) ON DELETE CASCADE,
    FOREIGN KEY (trainer_id) REFERENCES trainers(trainer_id) ON DELETE CASCADE
);
"""


def get_db():
    """Return the SQLite connection for this request."""
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def _insert_trainers(db):
    """Insert the 3 demo trainers (fee depends on experience + daily gym hours)."""
    trainers = [
        # Aesthetic trainer - lean, cuts, abs (Gen-Z style physique)
        ("Hamza Ali", "0300-7778888", "hamza@hexagym.com",
         "Aesthetic Physique & Lean Muscle Training (cuts, abs, proportions)",
         60000, "2022-03-01", "Aesthetic", 4,
         "Evening Shift (4:00 PM - 12:00 AM)", "16:00", "23:59",
         8000, "Male", "trainer_aesthetic.jpg"),
        # Bulk trainer - classic heavy bodybuilding (Ronnie Coleman style mass)
        ("Bilal Hussain", "0333-9876543", "bilal@hexagym.com",
         "Heavy Mass & Strength Training (Ronnie Coleman style, deadlift & power focus)",
         90000, "2019-01-15", "Bulk / Mass", 10,
         "Morning Shift (6:00 AM - 2:00 PM)", "06:00", "14:00",
         12000, "Male", "trainer_bulk.jpg"),
        # Girls trainer - female members, fee as per the girls timetable hours
        ("Fatima Khan", "0321-7654321", "fatima@hexagym.com",
         "Female Fitness, Weight Loss & Body Tone (Girls-Only Sessions)",
         55000, "2021-06-10", "Girls Fitness", 6,
         "Girls Hours (10:00 AM - 1:00 PM & 5:00 PM - 7:00 PM)", "10:00", "19:00",
         6000, "Female", "trainer_girls.jpg"),
    ]
    db.executemany(
        "INSERT INTO trainers (name, phone, email, specialization, salary, joining_date, status, category, "
        "experience_years, shift_time, shift_start, shift_end, monthly_fee, gender_focus, photo) "
        "VALUES (?,?,?,?,?,?,'Active',?,?,?,?,?,?,?,?)",
        trainers,
    )


def _insert_timings(db):
    """Insert the gym timings (Co-Gym + separate Girls timings)."""
    timings = [
        ("Co-Gym (Boys & Girls)", "06:00:00", "00:00:00", "Mon - Sat", "Co-Gym",
         "Main gym floor - open for all members from 6:00 AM to 12:00 AM (midnight)"),
        ("Girls Only (Morning)", "10:00:00", "13:00:00", "Mon - Sat", "Girls",
         "During this timing the gym is reserved for female members only (female staff available)"),
        ("Girls Only (Evening)", "17:00:00", "19:00:00", "Mon - Sat", "Girls",
         "During this timing the gym is reserved for female members only (female staff available)"),
    ]
    db.executemany(
        "INSERT INTO gym_timings (batch_name, open_time, close_time, days, timing_type, note) VALUES (?,?,?,?,?,?)",
        timings,
    )


def ensure_core_data(db):
    """Safety net: if the tables exist but trainers/timings rows are missing
    (e.g. an old partially-created gym.db), re-insert them so no page ever looks empty."""
    if db.execute("SELECT COUNT(*) FROM trainers").fetchone()[0] == 0:
        _insert_trainers(db)
    if db.execute("SELECT COUNT(*) FROM gym_timings").fetchone()[0] == 0:
        _insert_timings(db)


def seed(db):
    """Insert demo data (only runs when the database is empty)."""
    today = date.today()

    # Admin login: admin / admin123
    db.execute(
        "INSERT INTO admin (username, email, password_hash) VALUES (?,?,?)",
        ("admin", "admin@hexagym.com", generate_password_hash("admin123", method="pbkdf2:sha256")),
    )

    _insert_trainers(db)

    # Membership plans
    plans = [
        ("Monthly", 30, 3000, "1 Month complete gym access"),
        ("Quarterly", 90, 7500, "3 Months complete gym access"),
        ("Half Yearly", 180, 14000, "6 Months complete gym access"),
        ("Yearly", 365, 25000, "12 Months complete gym access"),
    ]
    db.executemany("INSERT INTO membership_plans (plan_name, duration_days, price, description) VALUES (?,?,?,?)", plans)

    # Members (password for every demo member: member123 - login with phone number)
    member_hash = generate_password_hash("member123", method="pbkdf2:sha256")
    members = [
        ("Ali Raza", 24, "Male", "0301-1111111", "35201-1111111-1", "ali@example.com", "Lahore", 75, 5.8, 1),
        ("Usman Tariq", 28, "Male", "0302-2222222", "35201-2222222-2", "usman@example.com", "Lahore", 82, 5.9, 1),
        ("Ayesha Malik", 22, "Female", "0303-3333333", "35201-3333333-3", "ayesha@example.com", "Lahore", 58, 5.4, 2),
        ("Hassan Ali", 26, "Male", "0304-4444444", "35201-4444444-4", "hassan@example.com", "Lahore", 70, 5.7, 3),
        ("Zainab Noor", 25, "Female", "0305-5555555", "35201-5555555-5", "zainab@example.com", "Lahore", 62, 5.5, 2),
    ]
    db.executemany(
        "INSERT INTO members (name, age, gender, phone, cnic, email, address, weight, height, trainer_id, joining_date, status, registration_type, password_hash) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,'Active','Admin',?)",
        [(n, a, g_, p, c, e, ad, w, h, t, today.isoformat(), member_hash) for (n, a, g_, p, c, e, ad, w, h, t) in members],
    )

    # Subscriptions (relative dates so the demo always looks correct)
    subs = [(1, 1, 30), (2, 2, 90), (3, 1, 5), (4, 4, 365), (5, 1, 3)]
    for member_id, plan_id, days in subs:
        db.execute(
            "INSERT INTO subscriptions (member_id, plan_id, start_date, end_date, status) VALUES (?,?,?,?,'Active')",
            (member_id, plan_id, today.isoformat(), (today + timedelta(days=days)).isoformat()),
        )

    # Payments (one example per method - shown with its method badge in the Admin Panel)
    payments = [
        (1, 1, 3000, "Cash", None),
        (2, 2, 7500, "Visa Card", "TXN-VISA-1001"),
        (3, 3, 3000, "Cash", None),
        (4, 4, 25000, "Mastercard", "TXN-MC-1002"),
        (5, 5, 3000, "Google Pay", "TXN-GPAY-1003"),
    ]
    for member_id, subscription_id, amount, method, txn in payments:
        db.execute(
            "INSERT INTO payments (member_id, subscription_id, amount, payment_date, payment_method, transaction_id, status) VALUES (?,?,?,?,?,?, 'Paid')",
            (member_id, subscription_id, amount, today.isoformat(), method, txn),
        )

    # Attendance (today's)
    attendance = [(1, "08:00:00"), (2, "09:30:00"), (3, "17:00:00"), (4, "18:00:00")]
    db.executemany(
        "INSERT INTO attendance (member_id, date, check_in_time) VALUES (?,?,?)",
        [(m, today.isoformat(), t) for (m, t) in attendance],
    )

    _insert_timings(db)

    # One demo trainer subscription: Ali Raza has Hamza Ali (Aesthetic) for 30 days
    db.execute(
        "INSERT INTO trainer_subscriptions (member_id, trainer_id, start_date, end_date, monthly_fee, status) VALUES (1, 1, ?, ?, 8000, 'Active')",
        (today.isoformat(), (today + timedelta(days=30)).isoformat()),
    )


def init_db():
    """Create tables + demo data if the database file does not exist yet.
    If an older/partial database is found, it is reset automatically with fresh demo data."""
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)

    # Decide whether the database needs a full reset with demo data:
    # - old schema (trainers missing new columns, trainer_subscriptions missing)
    # - admin or trainers data missing (partial/older database)
    cols = [r[1] for r in db.execute("PRAGMA table_info(trainers)")]
    tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    old_schema = ("category" not in cols or "monthly_fee" not in cols
                  or "trainer_subscriptions" not in tables)
    empty_data = (db.execute("SELECT COUNT(*) FROM admin").fetchone()[0] == 0
                  or db.execute("SELECT COUNT(*) FROM trainers").fetchone()[0] == 0)

    if old_schema or empty_data:
        db.executescript("PRAGMA foreign_keys = OFF;")
        db.executescript(
            "DROP TABLE IF EXISTS trainer_subscriptions;"
            "DROP TABLE IF EXISTS trainer_attendance;"
            "DROP TABLE IF EXISTS attendance;"
            "DROP TABLE IF EXISTS payments;"
            "DROP TABLE IF EXISTS subscriptions;"
            "DROP TABLE IF EXISTS members;"
            "DROP TABLE IF EXISTS membership_plans;"
            "DROP TABLE IF EXISTS trainers;"
            "DROP TABLE IF EXISTS admin;"
            "DROP TABLE IF EXISTS gym_timings;"
        )
        db.executescript(SCHEMA)
        db.executescript("PRAGMA foreign_keys = ON;")
        seed(db)
    else:
        # Tables already exist with data - still make sure trainers/timings are present
        ensure_core_data(db)

    db.commit()
    db.close()
