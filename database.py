import os
import sqlite3
import bcrypt

# Always use the database file located beside database.py
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.path.join(BASE_DIR, "breaktime.db")


def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_database():

    conn = get_connection()
    cursor = conn.cursor()

    try:
        # ======================================
        # CREATE EMPLOYEES TABLE
        # ======================================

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

        # ======================================
        # AUTOMATIC COLUMN MIGRATION
        # ======================================

        required_columns = {
            "employee_code": "TEXT",
            "name": "TEXT",
            "password": "TEXT",
            "email": "TEXT",
            "mobile": "TEXT",
            "designation": "TEXT",
            "department": "TEXT",
            "role": "TEXT DEFAULT 'employee'",
            "active": "INTEGER DEFAULT 1"
        }

        existing_columns = {
            row["name"]
            for row in cursor.execute(
                "PRAGMA table_info(employees)"
            ).fetchall()
        }

        for column, datatype in required_columns.items():

            if column not in existing_columns:

                cursor.execute(
                    f"ALTER TABLE employees "
                    f"ADD COLUMN {column} {datatype}"
                )

        # ======================================
        # CREATE ATTENDANCE TABLE
        # ======================================

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee_id INTEGER NOT NULL,
                work_date TEXT NOT NULL,
                check_in TEXT,
                check_out TEXT,
                FOREIGN KEY(employee_id)
                    REFERENCES employees(id)
            )
        """)

        # ======================================
        # CREATE BREAKS TABLE
        # ======================================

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
            )
        """)

        # ======================================
        # CREATE EMPLOYEE ID INDEX
        # Only create if existing IDs are unique
        # ======================================

        duplicate_codes = cursor.execute("""
            SELECT employee_code
            FROM employees
            WHERE employee_code IS NOT NULL
            GROUP BY employee_code
            HAVING COUNT(*) > 1
            LIMIT 1
        """).fetchone()

        if duplicate_codes is None:

            cursor.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS
                idx_employee_code
                ON employees(employee_code)
                WHERE employee_code IS NOT NULL
            """)

        # ======================================
        # CREATE ATTENDANCE AND BREAK INDEXES
        # ======================================

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_attendance_employee
            ON attendance(employee_id, work_date)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_breaks_employee
            ON breaks(employee_id, work_date)
        """)

        # ======================================
        # CREATE DEFAULT ADMIN IF NOT PRESENT
        # ======================================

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

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()
