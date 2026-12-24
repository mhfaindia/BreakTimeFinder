
import streamlit as st
import pandas as pd
import sqlite3
import bcrypt
import hmac
import ast

from datetime import datetime
from zoneinfo import ZoneInfo

from database import get_connection, create_database


# ==================================================
# APPLICATION SETTINGS
# ==================================================

st.set_page_config(
    page_title="MHFA India | Break Time Finder",
    page_icon="🕒",
    layout="wide",
    initial_sidebar_state="expanded"
)

IST = ZoneInfo("Asia/Kolkata")
create_database()


# ==================================================
# PROFESSIONAL BLUE THEME
# ==================================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

.stApp { background-color: #EAF2F8; }

.block-container {
    padding-top: 2rem;
    padding-bottom: 2rem;
    max-width: 1450px;
}

section[data-testid="stSidebar"] {
    background-color: #102A43;
}

section[data-testid="stSidebar"] * {
    color: #FFFFFF !important;
}

section[data-testid="stSidebar"] .stRadio label {
    background-color: transparent;
    padding: 8px 10px;
    border-radius: 8px;
}

section[data-testid="stSidebar"] .stRadio label:hover {
    background-color: #23445F;
}

h1, h2, h3 {
    color: #16324F;
    font-weight: 700;
}

p, label { color: #526579; }

div[data-testid="stMetric"] {
    background-color: #FFFFFF;
    border: 1px solid #D6E2EF;
    border-radius: 14px;
    padding: 20px;
    box-shadow: 0 3px 12px rgba(16,42,67,0.04);
}

div[data-testid="stMetricLabel"] {
    color: #526579;
    font-size: 14px;
    font-weight: 600;
}

div[data-testid="stMetricValue"] {
    color: #16324F;
    font-size: 24px;
    font-weight: 800;
}

.stButton > button,
.stFormSubmitButton > button {
    border-radius: 9px;
    min-height: 43px;
    font-weight: 600;
    border: none;
    background-color: #2878B5;
    color: white;
}

.stButton > button:hover,
.stFormSubmitButton > button:hover {
    background-color: #1E6093;
    color: white;
}

.stTextInput input,
.stSelectbox div[data-baseweb="select"] {
    border-radius: 8px;
}

div[data-testid="stDataFrame"] {
    border-radius: 12px;
    overflow: hidden;
}

hr { border-color: #D6E2EF; }

.dashboard-banner {
    background: linear-gradient(110deg, #102A43, #2878B5);
    padding: 28px 30px;
    border-radius: 16px;
    margin-bottom: 25px;
    color: white;
}

.dashboard-banner h2 {
    color: white !important;
    margin-bottom: 5px;
}

.dashboard-banner p {
    color: #EAF2F8 !important;
    margin-bottom: 0;
}

.section-heading {
    color: #16324F;
    font-size: 19px;
    font-weight: 700;
    margin-top: 12px;
    margin-bottom: 14px;
}

.sidebar-brand {
    font-size: 23px;
    font-weight: 800;
    color: white;
}

.sidebar-subtitle {
    font-size: 12px;
    color: #C6D8E8;
}
</style>
""", unsafe_allow_html=True)


# ==================================================
# COMMON FUNCTIONS
# ==================================================

def current_time():
    return datetime.now(IST)


def current_date():
    return current_time().strftime("%Y-%m-%d")


def timestamp():
    return current_time().strftime("%Y-%m-%d %H:%M:%S")


def normalize_role(role):
    return str(role or "employee").strip().lower()


def parse_datetime(value, work_date=None):
    if not value:
        return None

    value = str(value).strip()

    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        parsed_time = datetime.strptime(value, "%H:%M:%S").time()
        parsed_date = datetime.strptime(
            str(work_date or current_date()), "%Y-%m-%d"
        ).date()
        return datetime.combine(parsed_date, parsed_time)


def format_time(value):
    if not value:
        return "-"
    return parse_datetime(value).strftime("%I:%M %p")


def duration_between(start, end, work_date=None):
    if not start:
        return 0

    start_dt = parse_datetime(start, work_date)

    end_dt = (
        parse_datetime(end, work_date)
        if end
        else current_time().replace(tzinfo=None)
    )

    return max(0, int((end_dt - start_dt).total_seconds()))


def format_duration(seconds):
    seconds = max(0, int(seconds))
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    return f"{hours:02d} hrs {minutes:02d} mins"


def get_user(employee_id):
    conn = get_connection()
    user = conn.execute(
        "SELECT * FROM employees WHERE id = ?",
        (employee_id,)
    ).fetchone()
    conn.close()
    return dict(user) if user else None


def get_today_attendance(employee_id):
    conn = get_connection()
    row = conn.execute("""
        SELECT *
        FROM attendance
        WHERE employee_id = ? AND work_date = ?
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


# ==================================================
# PASSWORD MANAGEMENT - UPDATED
# ==================================================

def normalize_stored_password(stored_password):
    """
    Supports:
    1. Normal bcrypt strings.
    2. Byte values returned by SQLite.
    3. Python byte-string representations such as b'...'.
    4. Legacy plain-text passwords.
    """

    if stored_password is None:
        return None

    if isinstance(stored_password, bytes):
        try:
            stored_password = stored_password.decode("utf-8")
        except UnicodeDecodeError:
            return None

    stored_password = str(stored_password).strip()

    # Handle values stored as the literal text b'...'
    if stored_password.startswith(("b'", 'b"')):
        try:
            parsed = ast.literal_eval(stored_password)
            if isinstance(parsed, bytes):
                stored_password = parsed.decode("utf-8")
        except (ValueError, SyntaxError, UnicodeDecodeError):
            pass

    return stored_password


def verify_password(entered_password, stored_password):
    """
    Verify bcrypt passwords and legacy plain-text passwords.
    Never silently accept an invalid bcrypt hash.
    """

    if not isinstance(entered_password, str):
        return False

    stored = normalize_stored_password(stored_password)

    if stored is None:
        return False

    # Standard bcrypt formats
    if stored.startswith(("$2a$", "$2b$", "$2y$")):

        if len(entered_password.encode("utf-8")) > 72:
            return False

        try:
            bcrypt_hash = stored.encode("utf-8")

            # Normalise older $2y$ prefix.
            if stored.startswith("$2y$"):
                bcrypt_hash = b"$2b$" + bcrypt_hash[4:]

            return bcrypt.checkpw(
                entered_password.encode("utf-8"),
                bcrypt_hash
            )

        except (ValueError, TypeError):
            return False

    # Legacy plain-text compatibility.
    # Successful password changes will replace this with bcrypt.
    try:
        return hmac.compare_digest(
            entered_password,
            stored
        )
    except TypeError:
        return False


def hash_password(password):
    password_bytes = password.encode("utf-8")

    if len(password_bytes) > 72:
        raise ValueError(
            "Password must not exceed 72 UTF-8 bytes."
        )

    return bcrypt.hashpw(
        password_bytes,
        bcrypt.gensalt()
    ).decode("utf-8")


# ==================================================
# WORKING HOURS CALCULATION
# ==================================================

def calculate_working_hours(
    employee_id,
    work_date,
    check_in,
    check_out
):
    if not check_in:
        return 0, 0, 0

    gross_seconds = duration_between(
        check_in, check_out, work_date
    )

    attendance_start = parse_datetime(check_in, work_date)

    attendance_end = (
        parse_datetime(check_out, work_date)
        if check_out
        else current_time().replace(tzinfo=None)
    )

    conn = get_connection()

    break_rows = conn.execute("""
        SELECT start_time, end_time
        FROM breaks
        WHERE employee_id = ? AND work_date = ?
    """, (employee_id, work_date)).fetchall()

    conn.close()

    break_seconds = 0

    for item in break_rows:

        if not item["start_time"]:
            continue

        break_start = parse_datetime(
            item["start_time"], work_date
        )

        break_end = (
            parse_datetime(item["end_time"], work_date)
            if item["end_time"]
            else current_time().replace(tzinfo=None)
        )

        effective_start = max(
            attendance_start, break_start
        )

        effective_end = min(
            attendance_end, break_end
        )

        if effective_end > effective_start:
            break_seconds += int(
                (effective_end - effective_start).total_seconds()
            )

    net_seconds = max(
        0, gross_seconds - break_seconds
    )

    return gross_seconds, break_seconds, net_seconds


# ==================================================
# PAGE HEADER
# ==================================================

def page_banner(title, subtitle):
    st.markdown(f"""
    <div class="dashboard-banner">
        <h2>{title}</h2>
        <p>{subtitle}</p>
    </div>
    """, unsafe_allow_html=True)


# ==================================================
# LOGIN
# ==================================================

def login_page():

    st.markdown(
        "<h1 style='text-align:center;'>MHFA India</h1>",
        unsafe_allow_html=True
    )

    st.markdown(
        "<h3 style='text-align:center;'>Break Time Finder</h3>",
        unsafe_allow_html=True
    )

    st.markdown(
        "<p style='text-align:center;'>Employee Attendance & Break Management</p>",
        unsafe_allow_html=True
    )

    left, center, right = st.columns([1, 1.1, 1])

    with center:

        with st.container(border=True):

            st.subheader("Welcome Back")
            st.caption("Sign in to access your account.")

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
                    "Sign In",
                    type="primary",
                    use_container_width=True
                )

                if submitted:

                    conn = get_connection()

                    user = conn.execute("""
                        SELECT *
                        FROM employees
                        WHERE UPPER(TRIM(employee_code)) = ?
                        AND active = 1
                    """, (
                        employee_code.strip().upper(),
                    )).fetchone()

                    conn.close()

                    if user and verify_password(
                        password, user["password"]
                    ):

                        user_data = dict(user)

                        st.session_state.user = user_data

                        if normalize_role(user_data["role"]) == "admin":
                            st.session_state.navigation = "Dashboard"
                        else:
                            st.session_state.navigation = "My Attendance"

                        st.rerun()

                    else:
                        st.error(
                            "Invalid Employee ID or Password."
                        )

    st.write("")
    st.divider()
    st.caption("MHFA India | Employee Attendance Management")


# ==================================================
# ATTENDANCE SUMMARY
# ==================================================

def attendance_summary(user):

    employee_id = user["id"]

    attendance = get_today_attendance(employee_id)
    active_break = get_active_break(employee_id)

    if attendance:

        gross, break_time, net = calculate_working_hours(
            employee_id,
            attendance["work_date"],
            attendance["check_in"],
            attendance["check_out"]
        )

    else:
        gross = break_time = net = 0

    st.markdown(
        '<div class="section-heading">Today at a Glance</div>',
        unsafe_allow_html=True
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Gross Working Hours",
        format_duration(gross)
    )

    col2.metric(
        "Total Break Time",
        format_duration(break_time)
    )

    col3.metric(
        "Net Working Hours",
        format_duration(net)
    )

    return attendance, active_break


# ==================================================
# EMPLOYEE ATTENDANCE DASHBOARD
# ==================================================

def attendance_dashboard(user):

    employee_id = user["id"]

    page_banner(
        "My Attendance",
        f"Welcome back, {user['name']}! Manage your daily attendance and breaks."
    )

    st.caption(
        current_time().strftime("%A, %d %B %Y")
    )

    attendance, active_break = attendance_summary(user)

    st.divider()

    col1, col2, col3 = st.columns(3)

    status = (
        "On Break" if active_break
        else "Completed" if attendance and attendance["check_out"]
        else "Working" if attendance
        else "Not Started"
    )

    col1.info(f"**Attendance Status**\n\n{status}")

    col2.write("**Check In**")
    col2.write(
        format_time(attendance["check_in"] if attendance else None)
    )

    col3.write("**Check Out**")
    col3.write(
        format_time(attendance["check_out"] if attendance else None)
    )

    st.divider()

    st.markdown(
        '<div class="section-heading">Attendance Controls</div>',
        unsafe_allow_html=True
    )

    col1, col2 = st.columns(2)

    with col1:

        if not attendance:

            if st.button(
                "▶ Start Attendance",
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
                    timestamp()
                ))

                conn.commit()
                conn.close()

                st.success("Attendance started successfully.")
                st.rerun()

        else:

            st.success(
                f"Checked in at {format_time(attendance['check_in'])}"
            )

    with col2:

        if attendance and not attendance["check_out"]:

            if active_break:

                st.warning(
                    "Please stop your break before checking out."
                )

            else:

                if st.button(
                    "■ Stop Attendance",
                    type="primary",
                    use_container_width=True
                ):

                    conn = get_connection()

                    conn.execute("""
                        UPDATE attendance
                        SET check_out = ?
                        WHERE id = ?
                    """, (
                        timestamp(),
                        attendance["id"]
                    ))

                    conn.commit()
                    conn.close()

                    st.success("Attendance completed successfully.")
                    st.rerun()

        elif attendance and attendance["check_out"]:

            st.success("Today's attendance is completed.")

    st.divider()

    st.markdown(
        '<div class="section-heading">Break Management</div>',
        unsafe_allow_html=True
    )

    if not attendance:

        st.info(
            "Start your attendance before recording a break."
        )

    elif attendance["check_out"]:

        st.info(
            "Attendance is completed. No further breaks can be recorded today."
        )

    elif active_break:

        st.warning(
            f"Currently on: {active_break['break_type']}"
        )

        st.metric(
            "Current Break Duration",
            format_duration(
                duration_between(
                    active_break["start_time"],
                    None,
                    current_date()
                )
            )
        )

        st.caption(
            f"Break started at {format_time(active_break['start_time'])}"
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
                timestamp(),
                active_break["id"]
            ))

            conn.commit()
            conn.close()

            st.success("Break completed successfully.")
            st.rerun()

    else:

        col1, col2 = st.columns([2, 1])

        with col1:

            break_type = st.selectbox(
                "Select Break Type",
                [
                    "Tea Break",
                    "Lunch Break",
                    "Short Break",
                    "Personal Break"
                ]
            )

        with col2:

            st.write("")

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
                    timestamp()
                ))

                conn.commit()
                conn.close()

                st.success(
                    f"{break_type} started successfully."
                )

                st.rerun()


# ==================================================
# ADMIN DASHBOARD
# ==================================================

def admin_overview():

    page_banner(
        "Admin Dashboard",
        "Employee attendance overview and workforce management."
    )

    st.caption(
        current_time().strftime("%A, %d %B %Y")
    )

    conn = get_connection()

    total_employees = conn.execute("""
        SELECT COUNT(*)
        FROM employees
        WHERE active = 1
    """).fetchone()[0]

    present = conn.execute("""
        SELECT COUNT(DISTINCT employee_id)
        FROM attendance
        WHERE work_date = ?
    """, (current_date(),)).fetchone()[0]

    working = conn.execute("""
        SELECT COUNT(*)
        FROM attendance a
        WHERE a.work_date = ?
        AND a.check_out IS NULL
        AND NOT EXISTS (
            SELECT 1 FROM breaks b
            WHERE b.employee_id = a.employee_id
            AND b.work_date = a.work_date
            AND b.end_time IS NULL
        )
    """, (current_date(),)).fetchone()[0]

    on_break = conn.execute("""
        SELECT COUNT(*)
        FROM breaks
        WHERE work_date = ?
        AND end_time IS NULL
    """, (current_date(),)).fetchone()[0]

    completed = conn.execute("""
        SELECT COUNT(*)
        FROM attendance
        WHERE work_date = ?
        AND check_out IS NOT NULL
    """, (current_date(),)).fetchone()[0]

    conn.close()

    st.markdown(
        '<div class="section-heading">Workforce Overview</div>',
        unsafe_allow_html=True
    )

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Employees", total_employees)
    col2.metric("Present Today", present)
    col3.metric("Currently Working", working)

    col1, col2 = st.columns(2)

    col1.metric("Currently on Break", on_break)
    col2.metric("Attendance Completed", completed)

    st.divider()

    st.markdown(
        '<div class="section-heading">Quick Navigation</div>',
        unsafe_allow_html=True
    )

    col1, col2, col3 = st.columns(3)

    col1.info(
        "**Employee Management**\n\nRegister and update employee profiles."
    )

    col2.info(
        "**Attendance Reports**\n\nReview employee working hours and breaks."
    )

    col3.info(
        "**My Attendance**\n\nManage your own attendance and breaks."
    )


# ==================================================
# REGISTER EMPLOYEE
# ==================================================

def register_employee():

    page_banner(
        "Register New Employee",
        "Create a new employee or administrator account."
    )

    with st.form("register_employee_form"):

        col1, col2 = st.columns(2)

        with col1:

            emp_code = st.text_input("Employee ID")
            emp_name = st.text_input("Employee Name")
            emp_email = st.text_input("Email Address")
            emp_mobile = st.text_input("Mobile Number")

        with col2:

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
            "Register Employee",
            type="primary",
            use_container_width=True
        )

        if submitted:

            emp_code = emp_code.strip().upper()
            emp_name = emp_name.strip()

            if not emp_code or not emp_name or not emp_password:

                st.error(
                    "Employee ID, Name and Password are required."
                )

            elif not emp_code.startswith("MHFA"):

                st.error("Employee ID must start with MHFA.")

            elif len(emp_password) < 8:

                st.error(
                    "Password must contain at least 8 characters."
                )

            elif len(emp_password.encode("utf-8")) > 72:

                st.error(
                    "Password must not exceed 72 UTF-8 bytes."
                )

            else:

                password_hash = hash_password(emp_password)

                conn = get_connection()

                try:

                    conn.execute("""
                        INSERT INTO employees
                        (
                            employee_code, name, password, role,
                            active, email, mobile, designation, department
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


# ==================================================
# EMPLOYEE LIST
# ==================================================

def employee_list():

    page_banner(
        "Employee Management",
        "View and search registered employees."
    )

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

    if df.empty:
        st.info("No employees registered.")
        return

    search = st.text_input(
        "Search Employee",
        placeholder="Search by Employee ID or Name"
    )

    if search:

        df = df[
            df["Employee ID"].str.contains(
                search, case=False, na=False
            )
            |
            df["Employee Name"].str.contains(
                search, case=False, na=False
            )
        ]

    df.insert(0, "S.No", range(1, len(df) + 1))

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


# ==================================================
# ADMIN EDIT EMPLOYEE PROFILE
# ==================================================

def edit_employee_profile():

    page_banner(
        "Edit Employee Profile",
        "Update employee information, password and account settings."
    )

    conn = get_connection()

    employees = conn.execute("""
        SELECT *
        FROM employees
        ORDER BY employee_code
    """).fetchall()

    conn.close()

    if not employees:
        st.info("No employee records found.")
        return

    employee_options = {
        f"{emp['employee_code']} - {emp['name']} ({normalize_role(emp['role']).title()})":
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

        col1, col2 = st.columns(2)

        with col1:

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

        with col2:

            new_designation = st.text_input(
                "Designation",
                value=emp["designation"] or ""
            )

            new_department = st.text_input(
                "Department",
                value=emp["department"] or ""
            )

            current_role = normalize_role(emp["role"])

            new_role = st.selectbox(
                "Role",
                ["employee", "admin"],
                index=0 if current_role == "employee" else 1
            )

            new_status = st.selectbox(
                "Account Status",
                ["Active", "Inactive"],
                index=0 if emp["active"] == 1 else 1
            )

        st.divider()

        st.markdown("**Change Employee Password**")

        st.caption(
            "Admin can reset the employee password without knowing "
            "the employee's current password. Leave both fields blank "
            "to keep the existing password."
        )

        new_password = st.text_input(
            "New Password",
            type="password",
            placeholder="Enter new password"
        )

        confirm_password = st.text_input(
            "Confirm New Password",
            type="password",
            placeholder="Re-enter new password"
        )

        submitted = st.form_submit_button(
            "Save Changes",
            type="primary",
            use_container_width=True
        )

        if submitted:

            new_code = new_code.strip().upper()
            new_name = new_name.strip()

            if not new_code or not new_name:

                st.error("Employee ID and Name are required.")

            elif not new_code.startswith("MHFA"):

                st.error("Employee ID must start with MHFA.")

            elif (
                selected_id == st.session_state.user["id"]
                and new_status == "Inactive"
            ):

                st.error("You cannot deactivate your own account.")

            elif bool(new_password) != bool(confirm_password):

                st.error(
                    "Please enter and confirm the new password."
                )

            elif new_password != confirm_password:

                st.error("The passwords do not match.")

            elif new_password and len(new_password) < 8:

                st.error(
                    "New password must contain at least 8 characters."
                )

            elif new_password and len(
                new_password.encode("utf-8")
            ) > 72:

                st.error(
                    "Password must not exceed 72 UTF-8 bytes."
                )

            else:

                conn = get_connection()

                try:

                    if new_password:

                        password_hash = hash_password(new_password)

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
                                active = ?,
                                password = ?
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
                            password_hash,
                            selected_id
                        ))

                    else:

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

                        updated_user = get_user(selected_id)

                        if updated_user:

                            st.session_state.user = updated_user

                            if normalize_role(updated_user["role"]) == "admin":
                                st.session_state.pending_navigation = "Dashboard"
                            else:
                                st.session_state.pending_navigation = "My Attendance"

                    st.rerun()

                except sqlite3.IntegrityError:

                    st.error(
                        "Employee ID or Employee Name already exists."
                    )

                finally:
                    conn.close()


# ==================================================
# ATTENDANCE REPORT
# ==================================================

def attendance_report():

    page_banner(
        "Attendance Reports",
        "View employee attendance, gross hours, break time and net working hours."
    )

    col1, col2 = st.columns(2)

    with col1:
        from_date = st.date_input(
            "From Date",
            value=current_time().date()
        )

    with col2:
        to_date = st.date_input(
            "To Date",
            value=current_time().date()
        )

    if from_date > to_date:
        st.error("From Date cannot be after To Date.")
        return

    conn = get_connection()

    records = conn.execute("""
        SELECT
            e.id AS employee_id,
            e.employee_code,
            e.name,
            a.work_date,
            a.check_in,
            a.check_out
        FROM employees e
        INNER JOIN attendance a
            ON e.id = a.employee_id
        WHERE a.work_date BETWEEN ? AND ?
        ORDER BY a.work_date DESC, e.employee_code
    """, (
        from_date.strftime("%Y-%m-%d"),
        to_date.strftime("%Y-%m-%d")
    )).fetchall()

    report_data = []

    for record in records:

        gross, break_time, net = calculate_working_hours(
            record["employee_id"],
            record["work_date"],
            record["check_in"],
            record["check_out"]
        )

        report_data.append({
            "Employee ID": record["employee_code"],
            "Employee Name": record["name"],
            "Date": record["work_date"],
            "Check In": format_time(record["check_in"]),
            "Check Out": format_time(record["check_out"]),
            "Gross Working Hours": format_duration(gross),
            "Total Break Time": format_duration(break_time),
            "Net Working Hours": format_duration(net)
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
        st.info(
            "No attendance records found for the selected dates."
        )


# ==================================================
# EMPLOYEE PROFILE + OWN PASSWORD CHANGE
# ==================================================

def employee_profile():

    page_banner(
        "My Profile",
        "View your employee information and manage your account."
    )

    user = get_user(st.session_state.user["id"])

    if not user:
        st.error("Employee profile not found.")
        return

    st.info(f"Employee ID: {user['employee_code']}")

    # PERSONAL PROFILE

    st.markdown("### Personal Information")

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
            "Save Profile Changes",
            type="primary",
            use_container_width=True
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

                    st.session_state.user = get_user(user["id"])

                    st.success(
                        "Your profile has been updated successfully."
                    )

                    st.rerun()

                except sqlite3.IntegrityError:

                    st.error(
                        "Unable to update your profile."
                    )

                finally:
                    conn.close()

    # CHANGE OWN PASSWORD

    st.divider()

    st.markdown("### Change Password")

    st.caption(
        "Enter your current password before setting a new password."
    )

    with st.form("change_own_password_form"):

        current_password = st.text_input(
            "Current Password",
            type="password",
            placeholder="Enter your current password"
        )

        new_password = st.text_input(
            "New Password",
            type="password",
            placeholder="Enter your new password"
        )

        confirm_password = st.text_input(
            "Confirm New Password",
            type="password",
            placeholder="Re-enter your new password"
        )

        password_submitted = st.form_submit_button(
            "Change Password",
            type="primary",
            use_container_width=True
        )

        if password_submitted:

            if not current_password or not new_password or not confirm_password:

                st.error(
                    "Please complete all three password fields."
                )

            elif not verify_password(
                current_password,
                user["password"]
            ):

                st.error(
                    "Your current password is incorrect. "
                    "Please check your existing password."
                )

            elif new_password != confirm_password:

                st.error("The new passwords do not match.")

            elif len(new_password) < 8:

                st.error(
                    "New password must contain at least 8 characters."
                )

            elif len(new_password.encode("utf-8")) > 72:

                st.error(
                    "Password must not exceed 72 UTF-8 bytes."
                )

            elif current_password == new_password:

                st.error(
                    "Your new password must be different from your current password."
                )

            else:

                try:

                    password_hash = hash_password(new_password)

                    conn = get_connection()

                    conn.execute("""
                        UPDATE employees
                        SET password = ?
                        WHERE id = ?
                    """, (
                        password_hash,
                        user["id"]
                    ))

                    conn.commit()
                    conn.close()

                    st.session_state.user = get_user(user["id"])

                    st.success(
                        "Your password has been changed successfully."
                    )

                    st.rerun()

                except Exception as error:

                    st.error(
                        f"Unable to update password: {error}"
                    )


# ==================================================
# LOGOUT
# ==================================================

def logout():

    st.session_state.user = None

    if "navigation" in st.session_state:
        del st.session_state["navigation"]

    st.rerun()


# ==================================================
# MAIN APPLICATION
# ==================================================

if "user" not in st.session_state:
    st.session_state.user = None


if st.session_state.user is None:

    login_page()

else:

    user = get_user(st.session_state.user["id"])

    if not user or not user["active"]:

        st.session_state.user = None
        st.rerun()

    st.session_state.user = user

    role = normalize_role(user.get("role"))

    with st.sidebar:

        st.markdown(
            '<div class="sidebar-brand">MHFA INDIA</div>',
            unsafe_allow_html=True
        )

        st.markdown(
            '<div class="sidebar-subtitle">BREAK TIME FINDER</div>',
            unsafe_allow_html=True
        )

        st.divider()

        st.markdown("**SIGNED IN AS**")
        st.markdown(f"### {user['name']}")

        st.caption(
            f"{user['employee_code']} | {role.title()}"
        )

        st.divider()

        if role == "admin":

            menu_options = [
                "Dashboard",
                "My Attendance",
                "Register Employee",
                "Employee List",
                "Edit Employee Profile",
                "Attendance Reports",
                "My Profile"
            ]

            default_menu = "Dashboard"

        else:

            menu_options = [
                "My Attendance",
                "My Profile"
            ]

            default_menu = "My Attendance"

        # Apply pending navigation before creating the radio widget
        if "pending_navigation" in st.session_state:

            requested_navigation = st.session_state.pending_navigation

            del st.session_state["pending_navigation"]

            if requested_navigation in menu_options:
                st.session_state.navigation = requested_navigation

        # Set default navigation if required
        if st.session_state.get("navigation") not in menu_options:
            st.session_state.navigation = default_menu

        menu = st.radio(
            "NAVIGATION",
            menu_options,
            key="navigation",
            label_visibility="visible"
        )

        st.divider()

        if st.button(
            "Logout",
            use_container_width=True
        ):
            logout()

        st.divider()

        st.caption("MHFA India")
        st.caption("Employee Attendance Management")

    # ROLE-BASED DASHBOARD ROUTING

    if role == "admin":

        if menu == "Dashboard":
            admin_overview()

        elif menu == "My Attendance":
            attendance_dashboard(user)

        elif menu == "Register Employee":
            register_employee()

        elif menu == "Employee List":
            employee_list()

        elif menu == "Edit Employee Profile":
            edit_employee_profile()

        elif menu == "Attendance Reports":
            attendance_report()

        elif menu == "My Profile":
            employee_profile()

    else:

        if menu == "My Attendance":
            attendance_dashboard(user)

        elif menu == "My Profile":
            employee_profile()
