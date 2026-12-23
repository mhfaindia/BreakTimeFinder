
import os
import sqlite3
import bcrypt

# ==========================================
# DATABASE CONFIGURATION
# ==========================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.path.join(BASE_DIR, "breaktime.db")

# One-time reset marker
RESET_MARKER = os.path.join(BASE_DIR, ".breaktime_reset_done")


def get_connection():

    conn = sqlite3.connect(DB_NAME, timeout=30)

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")

    return conn


# ==========================================
# CREATE / RESET DATABASE
# ==========================================

def create_database():

    # Reset existing database only once
    if not os.path.exists(RESET_MARKER):

        if os.path.exists(DB_NAME):
            os.remove(DB_NAME)

    conn = get_connection()

    cursor = conn.cursor()

    try:

        # ==================================
        # EMPLOYEES
        # ==================================

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS employees (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                employee_code TEXT NOT NULL UNIQUE,

                name TEXT NOT NULL UNIQUE,

                password TEXT NOT NULL,

                email TEXT DEFAULT '',

                mobile TEXT DEFAULT '',

                designation TEXT DEFAULT '',

                department TEXT DEFAULT '',

                role TEXT NOT NULL DEFAULT 'employee',

                active INTEGER NOT NULL DEFAULT 1,

                created_at TEXT DEFAULT CURRENT_TIMESTAMP

            )
        """)

        # ==================================
        # ATTENDANCE
        # ==================================

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS attendance (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                employee_id INTEGER NOT NULL,

                work_date TEXT NOT NULL,

                check_in TEXT,

                check_out TEXT,

                FOREIGN KEY(employee_id)
                    REFERENCES employees(id)

                    ON DELETE CASCADE

            )
        """)

        # ==================================
        # BREAKS
        # ==================================

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS breaks (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                employee_id INTEGER NOT NULL,

                work_date TEXT NOT NULL,

                break_type TEXT,

                start_time TEXT,

                end_time TEXT,

                FOREIGN KEY(employee_id)
                    REFERENCES employees(id)

                    ON DELETE CASCADE

            )
        """)

        # ==================================
        # INDEXES
        # ==================================

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_attendance_employee_date

            ON attendance(employee_id, work_date)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_breaks_employee_date

            ON breaks(employee_id, work_date)
        """)

        # ==================================
        # DEFAULT ADMIN ACCOUNT
        # ==================================

        admin = cursor.execute("""
            SELECT id
            FROM employees
            WHERE employee_code = ?
        """, ("MHFA016",)).fetchone()

        if admin is None:

            password_hash = bcrypt.hashpw(
                "Admin@123".encode("utf-8"),
                bcrypt.gensalt()
            ).decode("utf-8")

            cursor.execute("""
                INSERT INTO employees (

                    employee_code,
                    name,
                    password,
                    email,
                    mobile,
                    designation,
                    department,
                    role,
                    active

                )

                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)

            """, (

                "MHFA016",
                "Admin",
                password_hash,
                "",
                "",
                "Administrator",
                "Administration",
                "admin",
                1

            ))

        conn.commit()

        # Mark database reset as completed
        with open(RESET_MARKER, "w", encoding="utf-8") as file:
            file.write("Database initialized successfully")

    except Exception:

        conn.rollback()
        raise

    finally:

        conn.close()
