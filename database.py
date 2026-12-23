
import sqlite3
import bcrypt

DB_NAME = "breaktime.db"


def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_database():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_code TEXT,
            name TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'employee',
            active INTEGER DEFAULT 1
        )
    """)

    columns = [
        row["name"]
        for row in cursor.execute(
            "PRAGMA table_info(employees)"
        ).fetchall()
    ]

    if "employee_code" not in columns:
        cursor.execute(
            "ALTER TABLE employees ADD COLUMN employee_code TEXT"
        )

    cursor.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS
        idx_employee_code
        ON employees(employee_code)
        WHERE employee_code IS NOT NULL
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            work_date TEXT NOT NULL,
            check_in TEXT,
            check_out TEXT,
            FOREIGN KEY(employee_id) REFERENCES employees(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS breaks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            work_date TEXT NOT NULL,
            break_type TEXT,
            start_time TEXT,
            end_time TEXT,
            FOREIGN KEY(employee_id) REFERENCES employees(id)
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_attendance_employee
        ON attendance(employee_id, work_date)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_breaks_employee
        ON breaks(employee_id, work_date)
    """)

    # Create default Admin account if it does not exist

    admin = cursor.execute("""
        SELECT id FROM employees
        WHERE employee_code = ?
    """, ("MHFA016",)).fetchone()

    if admin is None:
        password_hash = bcrypt.hashpw(
            "Admin@123".encode("utf-8"),
            bcrypt.gensalt()
        ).decode("utf-8")

        cursor.execute("""
            INSERT INTO employees
            (employee_code, name, password, role, active)
            VALUES (?, ?, ?, ?, ?)
        """, (
            "MHFA016",
            "Admin",
            password_hash,
            "admin",
            1
        ))

    conn.commit()
    conn.close()
