
import bcrypt
from database import get_connection


def hash_password(password):
    return bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")


def verify_password(password, hashed_password):
    return bcrypt.checkpw(
        password.encode("utf-8"),
        hashed_password.encode("utf-8")
    )


def create_user(
    employee_code,
    name,
    password,
    role="employee",
    email="",
    mobile="",
    designation="",
    department=""
):
    conn = get_connection()

    try:
        hashed = hash_password(password)

        conn.execute("""
            INSERT INTO employees (
                employee_code,
                name,
                password,
                role,
                email,
                mobile,
                designation,
                department
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            employee_code,
            name,
            hashed,
            role,
            email,
            mobile,
            designation,
            department
        ))

        conn.commit()
        return True

    except Exception as e:
        print("Employee creation error:", e)
        return False

    finally:
        conn.close()


def login_user(name, password):
    conn = get_connection()

    try:
        user = conn.execute("""
            SELECT
                id,
                employee_code,
                name,
                password,
                role,
                email,
                mobile,
                designation,
                department
            FROM employees
            WHERE name = ? AND active = 1
        """, (name,)).fetchone()

    finally:
        conn.close()

    if user and verify_password(password, user[3]):
        return {
            "id": user[0],
            "employee_code": user[1],
            "name": user[2],
            "role": user[4],
            "email": user[5],
            "mobile": user[6],
            "designation": user[7],
            "department": user[8]
        }

    return None
