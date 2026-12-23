
import sqlite3

DB_NAME = "breaktime.db"


def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_database():
    conn = get_connection()
    cursor = conn.cursor()

    # EMPLOYEES TABLE
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_code TEXT UNIQUE,
            name TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'employee',
            active INTEGER DEFAULT 1,
            email TEXT,
            mobile TEXT,
            designation TEXT,
            department TEXT
        )
    """)

    # Check existing employee columns
    cursor.execute("PRAGMA table_info(employees)")
    columns = [column[1] for column in cursor.fetchall()]

    new_columns = {
        "employee_code": "TEXT",
        "email": "TEXT",
        "mobile": "TEXT",
        "designation": "TEXT",
        "department": "TEXT"
    }

    for column_name, column_type in new_columns.items():
        if column_name not in columns:
            cursor.execute(
                f"ALTER TABLE employees ADD COLUMN {column_name} {column_type}"
            )

    # Unique employee ID
    cursor.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS
        idx_employee_code
        ON employees(employee_code)
    """)

    # ATTENDANCE TABLE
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

    # BREAKS TABLE
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS breaks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            work_date TEXT NOT NULL,
            break_type TEXT NOT NULL,
            start_time TEXT,
            end_time TEXT,
            FOREIGN KEY(employee_id) REFERENCES employees(id)
        )
    """)

    # Index for faster employee break history
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_breaks_employee_date
        ON breaks(employee_id, work_date)
    """)

    # Index for faster break status monitoring
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_breaks_status
        ON breaks(employee_id, end_time)
    """)

    conn.commit()
    conn.close()
