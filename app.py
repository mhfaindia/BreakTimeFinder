
import streamlit as st
import pandas as pd
import sqlite3
import bcrypt

from datetime import datetime, date
from zoneinfo import ZoneInfo

from database import get_connection, create_database


# --------------------------------------------------
# APPLICATION SETTINGS
# --------------------------------------------------

st.set_page_config(
    page_title="MHFA India - Break Time Finder",
    page_icon="🕒",
    layout="wide"
)

IST = ZoneInfo("Asia/Kolkata")

create_database()


# --------------------------------------------------
# DATABASE SETUP AND MIGRATION
# --------------------------------------------------

def ensure_schema():
    conn = get_connection()
    cursor = conn.cursor()

    columns = [
        row[1]
        for row in cursor.execute(
            "PRAGMA table_info(employees)"
        ).fetchall()
    ]

    required_columns = {
        "email": "TEXT",
        "mobile": "TEXT",
        "designation": "TEXT",
        "department": "TEXT"
    }

    for column, data_type in required_columns.items():
        if column not in columns:
            cursor.execute(
                f"ALTER TABLE employees ADD COLUMN {column} {data_type}"
            )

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

    conn.commit()
    conn.close()


ensure_schema()


# --------------------------------------------------
# COMMON FUNCTIONS
# --------------------------------------------------

def current_time():
    return datetime.now(IST)


def current_date():
    return current_time().strftime("%Y-%m-%d")


def format_time(value):
    if not value:
        return "-"

    try:
        return datetime.strptime(
            value, "%Y-%m-%d %H:%M:%S"
        ).strftime("%I:%M:%S %p")
    except ValueError:
        return value


def duration_between(start, end):
    if not start:
        return 0

    start_dt = datetime.strptime(
        start, "%Y-%m-%d %H:%M:%S"
    )

    end_dt = (
        datetime.strptime(end, "%Y-%m-%d %H:%M:%S")
        if end else current_time().replace(tzinfo=None)
    )

    return max(0, int((end_dt - start_dt).total_seconds()))


def format_duration(seconds):
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60

    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def get_user(employee_id):
    conn = get_connection()

    user = conn.execute("""
        SELECT *
        FROM employees
        WHERE id = ?
    """, (employee_id,)).fetchone()

    conn.close()

    return dict(user) if user else None


def get_today_attendance(employee_id):
    conn = get_connection()

    row = conn.execute("""
        SELECT *
        FROM attendance
        WHERE employee_id = ?
        AND work_date = ?
        ORDER BY id DESC
        LIMIT 1
    """, (employee_id, current_date())).fetchone()

    conn.close()

    return dict(row) if row else None


def get_active_break(employee_id):
    conn = get_connection()

    row = conn.execute("""
        SELECT *
        FROM breaks
        WHERE employee_id = ?
        AND work_date = ?
        AND end_time IS NULL
        ORDER BY id DESC
        LIMIT 1
    """, (employee_id, current_date())).fetchone()

    conn.close()

    return dict(row) if row else None


def get_break_total(employee_id, work_date):
    conn = get_connection()

    rows = conn.execute("""
        SELECT start_time, end_time
        FROM breaks
        WHERE employee_id = ?
        AND work_date = ?
    """, (employee_id, work_date)).fetchall()

    conn.close()

    total = 0

    for row in rows:
        total += duration_between(
            row["start_time"],
            row["end_time"]
        )

    return total


# --------------------------------------------------
# LOGIN
# --------------------------------------------------

def login_page():

    st.title("MHFA India - Break Time Finder")
    st.subheader("Employee Attendance and Break Management")

    st.write("Please enter your Employee ID and password.")

    with st.form("login_form"):

        employee_code = st.text_input(
            "Employee ID",
            placeholder="Example: MHFA016"
        )

        password = st.text_input(
            "Password",
            type="password"
        )

        submitted = st.form_submit_button(
            "Login",
            use_container_width=True
        )

        if submitted:

            conn = get_connection()

            user = conn.execute("""
                SELECT *
                FROM employees
                WHERE employee_code = ?
                AND active = 1
            """, (employee_code.strip().upper(),)).fetchone()

            conn.close()

            if user:

                try:
                    valid = bcrypt.checkpw(
                        password.encode("utf-8"),
                        user["password"].encode("utf-8")
                    )
                except (ValueError, TypeError):
                    valid = False

                if valid:

                    st.session_state.user = dict(user)
                    st.rerun()

                else:
                    st.error("Invalid Employee ID or Password.")

            else:
                st.error("Invalid Employee ID or Password.")


# --------------------------------------------------
# ATTENDANCE AND BREAK TIMER
# --------------------------------------------------

def attendance_dashboard(user):

    employee_id = user["id"]

    st.title("My Attendance & Break Management")

    st.write(f"Welcome, {user['name']}")

    st.write(
        f"Employee ID: {user['employee_code']}"
    )

    st.write(
        f"Date: {current_time().strftime('%d-%m-%Y')}"
    )

    attendance = get_today_attendance(employee_id)
    active_break = get_active_break(employee_id)

    st.divider()

    st.subheader("Today's Attendance")

    col1, col2, col3 = st.columns(3)

    with col1:

        st.metric(
            "Check In",
            format_time(
                attendance["check_in"]
                if attendance else None
            )
        )

    with col2:

        st.metric(
            "Check Out",
            format_time(
                attendance["check_out"]
                if attendance else None
            )
        )

    with col3:

        total_break = get_break_total(
            employee_id,
            current_date()
        )

        st.metric(
            "Total Break Time",
            format_duration(total_break)
        )

    st.divider()

    st.subheader("Attendance Timer")

    col1, col2 = st.columns(2)

    with col1:

        if not attendance:

            if st.button(
                "▶ Start Attendance / Check In",
                type="primary",
                use_container_width=True
            ):

                conn = get_connection()

                conn.execute("""
                    INSERT INTO attendance
                    (employee_id, work_date, check_in)
                    VALUES (?, ?, ?)
                """, (
                    employee_id,
                    current_date(),
                    current_time().strftime(
                        "%Y-%m-%d %H:%M:%S"
                    )
                ))

                conn.commit()
                conn.close()

                st.success("Attendance started successfully.")
                st.rerun()

        else:

            st.success(
                f"Attendance started at {format_time(attendance['check_in'])}"
            )

    with col2:

        if attendance and not attendance["check_out"]:

            if active_break:

                st.warning(
                    "Please stop your active break before checking out."
                )

            else:

                if st.button(
                    "■ Stop Attendance / Check Out",
                    type="primary",
                    use_container_width=True
                ):

                    conn = get_connection()

                    conn.execute("""
                        UPDATE attendance
                        SET check_out = ?
                        WHERE id = ?
                    """, (
                        current_time().strftime(
                            "%Y-%m-%d %H:%M:%S"
                        ),
                        attendance["id"]
                    ))

                    conn.commit()
                    conn.close()

                    st.success("Attendance stopped successfully.")
                    st.rerun()

        elif attendance and attendance["check_out"]:

            st.info("Today's attendance is completed.")

    st.divider()

    st.subheader("Break Management")

    if attendance and attendance["check_out"]:

        st.info(
            "Attendance is completed. No further breaks can be recorded today."
        )

    elif not attendance:

        st.info(
            "Please start your attendance before starting a break."
        )

    elif active_break:

        st.warning(
            f"Active Break: {active_break['break_type']}"
        )

        st.write(
            f"Break started at: {format_time(active_break['start_time'])}"
        )

        elapsed = duration_between(
            active_break["start_time"],
            None
        )

        st.metric(
            "Current Break Duration",
            format_duration(elapsed)
        )

        if st.button(
            "■ Stop Break",
            type="primary",
            use_container_width=True
        ):

            conn = get_connection()

            conn.execute("""
                UPDATE breaks
                SET end_time = ?
                WHERE id = ?
            """, (
                current_time().strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),
                active_break["id"]
            ))

            conn.commit()
            conn.close()

            st.success("Break completed successfully.")
            st.rerun()

    else:

        break_type = st.selectbox(
            "Select Break Type",
            [
                "Tea Break",
                "Lunch Break",
                "Short Break",
                "Personal Break"
            ]
        )

        if st.button(
            "▶ Start Break",
            type="primary",
            use_container_width=True
        ):

            conn = get_connection()

            conn.execute("""
                INSERT INTO breaks
                (employee_id, work_date, break_type, start_time)
                VALUES (?, ?, ?, ?)
            """, (
                employee_id,
                current_date(),
                break_type,
                current_time().strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
            ))

            conn.commit()
            conn.close()

            st.success(f"{break_type} started.")
            st.rerun()

    st.divider()

    st.subheader("Today's Break History")

    conn = get_connection()

    breaks = conn.execute("""
        SELECT
            break_type,
            start_time,
            end_time
        FROM breaks
        WHERE employee_id = ?
        AND work_date = ?
        ORDER BY id
    """, (employee_id, current_date())).fetchall()

    conn.close()

    if breaks:

        break_data = []

        for item in breaks:

            seconds = duration_between(
                item["start_time"],
                item["end_time"]
            )

            break_data.append({
                "Break Type": item["break_type"],
                "Start Time": format_time(item["start_time"]),
                "End Time": format_time(item["end_time"]),
                "Duration": format_duration(seconds),
                "Status": (
                    "In Progress"
                    if not item["end_time"]
                    else "Completed"
                )
            })

        st.dataframe(
            pd.DataFrame(break_data),
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("No breaks recorded today.")


# --------------------------------------------------
# ADMIN - REGISTER EMPLOYEE
# --------------------------------------------------

def register_employee():

    st.subheader("Register New Employee")

    with st.form("register_employee_form"):

        emp_code = st.text_input(
            "Employee ID",
            placeholder="Example: MHFA017"
        )

        emp_name = st.text_input("Employee Name")

        emp_email = st.text_input("Email Address")

        emp_mobile = st.text_input("Mobile Number")

        emp_designation = st.text_input("Designation")

        emp_department = st.text_input("Department")

        emp_role = st.selectbox(
            "Role",
            ["employee", "admin"]
        )

        emp_password = st.text_input(
            "Temporary Password",
            type="password"
        )

        submitted = st.form_submit_button(
            "Register Employee"
        )

        if submitted:

            emp_code = emp_code.strip().upper()
            emp_name = emp_name.strip()

            if not emp_code or not emp_name or not emp_password:

                st.error(
                    "Employee ID, Name and Password are required."
                )

            elif not emp_code.startswith("MHFA"):

                st.error(
                    "Employee ID must start with MHFA."
                )

            else:

                password_hash = bcrypt.hashpw(
                    emp_password.encode("utf-8"),
                    bcrypt.gensalt()
                ).decode("utf-8")

                conn = get_connection()

                try:

                    conn.execute("""
                        INSERT INTO employees
                        (
                            employee_code,
                            name,
                            password,
                            role,
                            active,
                            email,
                            mobile,
                            designation,
                            department
                        )
                        VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?)
                    """, (
                        emp_code,
                        emp_name,
                        password_hash,
                        emp_role,
                        emp_email.strip(),
                        emp_mobile.strip(),
                        emp_designation.strip(),
                        emp_department.strip()
                    ))

                    conn.commit()

                    st.success(
                        f"Employee {emp_name} registered successfully."
                    )

                except sqlite3.IntegrityError:

                    st.error(
                        "Employee ID or Employee Name already exists."
                    )

                finally:

                    conn.close()


# --------------------------------------------------
# ADMIN - EMPLOYEE LIST
# --------------------------------------------------

def employee_list():

    st.subheader("Employee and Admin List")

    conn = get_connection()

    df = pd.read_sql_query("""
        SELECT
            employee_code AS 'Employee ID',
            name AS 'Employee Name',
            email AS 'Email',
            mobile AS 'Mobile',
            designation AS 'Designation',
            department AS 'Department',
            role AS 'Role',
            active AS 'Active'
        FROM employees
        ORDER BY employee_code
    """, conn)

    conn.close()

    if not df.empty:

        df.insert(
            0,
            "S.No",
            range(1, len(df) + 1)
        )

        df["Role"] = df["Role"].str.title()

        df["Active"] = df["Active"].map({
            1: "Active",
            0: "Inactive"
        })

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("No employees registered.")


# --------------------------------------------------
# ADMIN - EDIT EMPLOYEE PROFILE
# --------------------------------------------------

def edit_employee_profile():

    st.subheader("Edit Employee Profile")

    conn = get_connection()

    employees = conn.execute("""
        SELECT id, employee_code, name, role, active,
               email, mobile, designation, department
        FROM employees
        ORDER BY employee_code
    """).fetchall()

    conn.close()

    if not employees:

        st.info("No employee records found.")
        return

    employee_options = {
        f"{emp['employee_code']} - {emp['name']} ({emp['role'].title()})":
        emp["id"]
        for emp in employees
    }

    selected = st.selectbox(
        "Select Employee",
        list(employee_options.keys())
    )

    selected_id = employee_options[selected]

    emp = next(
        item for item in employees
        if item["id"] == selected_id
    )

    with st.form("edit_employee_form"):

        new_code = st.text_input(
            "Employee ID",
            value=emp["employee_code"] or ""
        )

        new_name = st.text_input(
            "Employee Name",
            value=emp["name"] or ""
        )

        new_email = st.text_input(
            "Email Address",
            value=emp["email"] or ""
        )

        new_mobile = st.text_input(
            "Mobile Number",
            value=emp["mobile"] or ""
        )

        new_designation = st.text_input(
            "Designation",
            value=emp["designation"] or ""
        )

        new_department = st.text_input(
            "Department",
            value=emp["department"] or ""
        )

        new_role = st.selectbox(
            "Role",
            ["employee", "admin"],
            index=0 if emp["role"] == "employee" else 1
        )

        new_status = st.selectbox(
            "Account Status",
            ["Active", "Inactive"],
            index=0 if emp["active"] == 1 else 1
        )

        submitted = st.form_submit_button(
            "Save Changes"
        )

        if submitted:

            new_code = new_code.strip().upper()
            new_name = new_name.strip()

            if not new_code or not new_name:

                st.error(
                    "Employee ID and Employee Name are required."
                )

            elif not new_code.startswith("MHFA"):

                st.error(
                    "Employee ID must start with MHFA."
                )

            elif (
                selected_id == st.session_state.user["id"]
                and new_status == "Inactive"
            ):

                st.error(
                    "You cannot deactivate your own account while logged in."
                )

            else:

                conn = get_connection()

                try:

                    conn.execute("""
                        UPDATE employees
                        SET
                            employee_code = ?,
                            name = ?,
                            email = ?,
                            mobile = ?,
                            designation = ?,
                            department = ?,
                            role = ?,
                            active = ?
                        WHERE id = ?
                    """, (
                        new_code,
                        new_name,
                        new_email.strip(),
                        new_mobile.strip(),
                        new_designation.strip(),
                        new_department.strip(),
                        new_role,
                        1 if new_status == "Active" else 0,
                        selected_id
                    ))

                    conn.commit()

                    st.success(
                        f"Profile updated successfully for {new_name}."
                    )

                    if selected_id == st.session_state.user["id"]:

                        st.session_state.user = get_user(selected_id)

                    st.rerun()

                except sqlite3.IntegrityError:

                    st.error(
                        "Employee ID or Employee Name already exists."
                    )

                finally:

                    conn.close()


# --------------------------------------------------
# ADMIN - ATTENDANCE REPORT
# --------------------------------------------------

def attendance_report():

    st.subheader("Employee Attendance Report")

    col1, col2 = st.columns(2)

    with col1:

        from_date = st.date_input(
            "From Date",
            value=date.today()
        )

    with col2:

        to_date = st.date_input(
            "To Date",
            value=date.today()
        )

    if from_date > to_date:

        st.error("From Date cannot be after To Date.")
        return

    conn = get_connection()

    records = conn.execute("""
        SELECT
            e.employee_code,
            e.name,
            a.work_date,
            a.check_in,
            a.check_out
        FROM employees e
        LEFT JOIN attendance a
            ON e.id = a.employee_id
        WHERE a.work_date BETWEEN ? AND ?
        ORDER BY a.work_date DESC, e.employee_code
    """, (
        from_date.strftime("%Y-%m-%d"),
        to_date.strftime("%Y-%m-%d")
    )).fetchall()

    report_data = []

    for record in records:

        break_rows = conn.execute("""
            SELECT break_type, start_time, end_time
            FROM breaks
            WHERE employee_id = (
                SELECT id FROM employees
                WHERE employee_code = ?
            )
            AND work_date = ?
        """, (
            record["employee_code"],
            record["work_date"]
        )).fetchall()

        break_seconds = 0

        break_details = []

        for item in break_rows:

            seconds = duration_between(
                item["start_time"],
                item["end_time"]
            )

            break_seconds += seconds

            break_details.append(
                f"{item['break_type']}: "
                f"{format_duration(seconds)}"
            )

        if record["check_out"]:

            gross_seconds = duration_between(
                record["check_in"],
                record["check_out"]
            )

        else:

            gross_seconds = duration_between(
                record["check_in"],
                None
            )

        net_seconds = max(
            0,
            gross_seconds - break_seconds
        )

        report_data.append({
            "Employee ID": record["employee_code"],
            "Employee Name": record["name"],
            "Date": record["work_date"],
            "Check In": format_time(record["check_in"]),
            "Check Out": format_time(record["check_out"]),
            "Break Details": " | ".join(break_details),
            "Total Break Time": format_duration(break_seconds),
            "Gross Hours": format_duration(gross_seconds),
            "Net Working Hours": format_duration(net_seconds)
        })

    conn.close()

    if report_data:

        df = pd.DataFrame(report_data)

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

        csv = df.to_csv(index=False).encode("utf-8-sig")

        st.download_button(
            "Download Attendance Report (CSV)",
            data=csv,
            file_name="MHFA_Attendance_Report.csv",
            mime="text/csv"
        )

    else:

        st.info("No attendance records found for the selected dates.")


# --------------------------------------------------
# ADMIN DASHBOARD
# --------------------------------------------------

def admin_dashboard():

    st.title("Admin Dashboard")

    st.write(
        f"Welcome, {st.session_state.user['name']}"
    )

    tab1, tab2, tab3, tab4 = st.tabs([
        "My Attendance",
        "Register Employee",
        "Employee List",
        "Edit Employee Profile"
    ])

    with tab1:

        attendance_dashboard(
            st.session_state.user
        )

    with tab2:

        register_employee()

    with tab3:

        employee_list()

    with tab4:

        edit_employee_profile()

    st.divider()

    attendance_report()


# --------------------------------------------------
# EMPLOYEE DASHBOARD
# --------------------------------------------------

def employee_dashboard():

    attendance_dashboard(
        st.session_state.user
    )

    st.divider()

    st.subheader("My Profile")

    user = get_user(
        st.session_state.user["id"]
    )

    with st.form("employee_profile_form"):

        new_name = st.text_input(
            "Employee Name",
            value=user["name"] or ""
        )

        new_email = st.text_input(
            "Email Address",
            value=user["email"] or ""
        )

        new_mobile = st.text_input(
            "Mobile Number",
            value=user["mobile"] or ""
        )

        new_designation = st.text_input(
            "Designation",
            value=user["designation"] or ""
        )

        new_department = st.text_input(
            "Department",
            value=user["department"] or ""
        )

        submitted = st.form_submit_button(
            "Save Profile Changes"
        )

        if submitted:

            if not new_name.strip():

                st.error("Employee Name is required.")

            else:

                conn = get_connection()

                try:

                    conn.execute("""
                        UPDATE employees
                        SET
                            name = ?,
                            email = ?,
                            mobile = ?,
                            designation = ?,
                            department = ?
                        WHERE id = ?
                    """, (
                        new_name.strip(),
                        new_email.strip(),
                        new_mobile.strip(),
                        new_designation.strip(),
                        new_department.strip(),
                        user["id"]
                    ))

                    conn.commit()

                    st.session_state.user = get_user(
                        user["id"]
                    )

                    st.success(
                        "Your profile has been updated successfully."
                    )

                    st.rerun()

                except sqlite3.IntegrityError:

                    st.error(
                        "Unable to update the profile. Employee Name may already exist."
                    )

                finally:

                    conn.close()


# --------------------------------------------------
# LOGOUT
# --------------------------------------------------

def logout():

    st.session_state.user = None
    st.rerun()


# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

if "user" not in st.session_state:

    st.session_state.user = None


if st.session_state.user is None:

    login_page()

else:

    st.session_state.user = get_user(
        st.session_state.user["id"]
    )

    if not st.session_state.user:

        st.session_state.user = None
        st.rerun()

    with st.sidebar:

        st.title("MHFA India")

        st.write(
            f"Employee: {st.session_state.user['name']}"
        )

        st.write(
            f"ID: {st.session_state.user['employee_code']}"
        )

        st.write(
            f"Role: {st.session_state.user['role'].title()}"
        )

        st.divider()

        if st.button(
            "Logout",
            use_container_width=True
        ):

            logout()

    if st.session_state.user["role"] == "admin":

        admin_dashboard()

    else:

        employee_dashboard()
