
import streamlit as st
import sqlite3
import pandas as pd
from io import BytesIO
from datetime import datetime, date, timedelta
from database import get_connection, create_database
from auth import hash_password, verify_password


st.set_page_config(
    page_title="Break Time Finder",
    page_icon="⏱️",
    layout="wide"
)

create_database()


# --------------------------------------------------
# DATABASE HELPERS
# --------------------------------------------------

def get_employee(employee_id):
    conn = get_connection()
    employee = conn.execute(
        """
        SELECT id, employee_code, name, role, active,
               email, mobile, designation, department
        FROM employees
        WHERE id = ?
        """,
        (employee_id,)
    ).fetchone()
    conn.close()
    return employee


def get_employee_by_login(login):
    conn = get_connection()
    employee = conn.execute(
        """
        SELECT id, employee_code, name, password, role, active
        FROM employees
        WHERE employee_code = ? OR name = ?
        """,
        (login, login)
    ).fetchone()
    conn.close()
    return employee


def get_today_attendance(employee_id):
    conn = get_connection()
    record = conn.execute(
        """
        SELECT id, employee_id, work_date, check_in, check_out
        FROM attendance
        WHERE employee_id = ? AND work_date = ?
        """,
        (employee_id, str(date.today()))
    ).fetchone()
    conn.close()
    return record


def get_active_break(employee_id):
    conn = get_connection()
    record = conn.execute(
        """
        SELECT id, break_type, start_time
        FROM breaks
        WHERE employee_id = ?
        AND work_date = ?
        AND end_time IS NULL
        ORDER BY id DESC
        LIMIT 1
        """,
        (employee_id, str(date.today()))
    ).fetchone()
    conn.close()
    return record


def get_today_breaks(employee_id):
    conn = get_connection()
    records = conn.execute(
        """
        SELECT id, break_type, start_time, end_time
        FROM breaks
        WHERE employee_id = ? AND work_date = ?
        ORDER BY id
        """,
        (employee_id, str(date.today()))
    ).fetchall()
    conn.close()
    return records


def calculate_duration(start_time, end_time):
    if not start_time or not end_time:
        return 0

    try:
        start = datetime.strptime(start_time, "%H:%M:%S")
        end = datetime.strptime(end_time, "%H:%M:%S")

        seconds = (end - start).total_seconds()

        return max(0, int(seconds))
    except (ValueError, TypeError):
        return 0


def format_duration(seconds):
    seconds = max(0, int(seconds))
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60

    if hours:
        return f"{hours} hrs {minutes} min"

    return f"{minutes} min"


def current_time():
    return datetime.now().strftime("%H:%M:%S")


def display_time(value):
    if not value:
        return "-"

    try:
        return datetime.strptime(
            value, "%H:%M:%S"
        ).strftime("%I:%M:%S %p")
    except (ValueError, TypeError):
        return value


# --------------------------------------------------
# LOGIN / SESSION
# --------------------------------------------------

if "user" not in st.session_state:
    st.session_state.user = None


def logout():
    st.session_state.user = None
    st.rerun()


def login_page():
    st.title("⏱️ Break Time Finder")
    st.subheader("Employee Attendance & Break Management")

    with st.form("login_form"):
        login = st.text_input(
            "Employee ID or Employee Name"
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
            employee = get_employee_by_login(
                login.strip()
            )

            if employee is None:
                st.error("Invalid Employee ID or Password.")

            elif not employee[5]:
                st.error(
                    "Your account is inactive. "
                    "Please contact Admin."
                )

            elif verify_password(password, employee[3]):
                st.session_state.user = {
                    "id": employee[0],
                    "employee_code": employee[1],
                    "name": employee[2],
                    "role": employee[4]
                }

                st.success("Login successful!")
                st.rerun()

            else:
                st.error("Invalid Employee ID or Password.")


# --------------------------------------------------
# EMPLOYEE PROFILE
# --------------------------------------------------

def employee_profile():
    user = st.session_state.user

    st.header("My Profile")

    employee = get_employee(user["id"])

    if employee is None:
        st.error("Employee profile not found.")
        return

    st.write("Employee ID:", employee[1])

    with st.form("profile_form"):
        name = st.text_input(
            "Employee Name",
            value=employee[2] or ""
        )

        email = st.text_input(
            "Email",
            value=employee[5] or ""
        )

        mobile = st.text_input(
            "Mobile",
            value=employee[6] or ""
        )

        designation = st.text_input(
            "Designation",
            value=employee[7] or ""
        )

        department = st.text_input(
            "Department",
            value=employee[8] or ""
        )

        submitted = st.form_submit_button(
            "Save Profile"
        )

        if submitted:
            if not name.strip():
                st.error("Employee name is required.")
            else:
                conn = get_connection()

                try:
                    conn.execute(
                        """
                        UPDATE employees
                        SET name = ?, email = ?, mobile = ?,
                            designation = ?, department = ?
                        WHERE id = ?
                        """,
                        (
                            name.strip(),
                            email.strip(),
                            mobile.strip(),
                            designation.strip(),
                            department.strip(),
                            user["id"]
                        )
                    )

                    conn.commit()

                    st.session_state.user["name"] = name.strip()

                    st.success(
                        "Profile updated successfully!"
                    )

                except sqlite3.IntegrityError:
                    st.error(
                        "This employee name already exists."
                    )

                finally:
                    conn.close()


# --------------------------------------------------
# EMPLOYEE ATTENDANCE AND BREAK MANAGEMENT
# --------------------------------------------------

def employee_dashboard():
    user = st.session_state.user

    st.title("Employee Dashboard")

    st.write(
        f"Welcome, **{user['name']}** "
        f"({user['employee_code']})"
    )

    st.caption(
        f"Date: {date.today().strftime('%d-%m-%Y')}"
    )

    attendance = get_today_attendance(user["id"])

    active_break = get_active_break(user["id"])

    st.divider()

    st.subheader("Today's Attendance")

    if attendance is None:

        st.info("You have not checked in today.")

        if st.button(
            "Check In",
            type="primary",
            use_container_width=True
        ):
            conn = get_connection()

            try:
                conn.execute(
                    """
                    INSERT INTO attendance
                    (employee_id, work_date, check_in, check_out)
                    VALUES (?, ?, ?, NULL)
                    """,
                    (
                        user["id"],
                        str(date.today()),
                        current_time()
                    )
                )

                conn.commit()

                st.success("Check-in recorded successfully!")

                st.rerun()

            except sqlite3.IntegrityError:
                st.error(
                    "Attendance already exists for today."
                )

            finally:
                conn.close()

    else:

        st.metric(
            "Check-in Time",
            display_time(attendance[3])
        )

        if attendance[4]:
            st.metric(
                "Check-out Time",
                display_time(attendance[4])
            )

            st.success("Today's attendance completed.")

        else:

            if active_break:

                st.warning(
                    f"You are currently on "
                    f"{active_break[1]}."
                )

                st.metric(
                    "Break Started",
                    display_time(active_break[2])
                )

                if st.button(
                    "End Break",
                    type="primary",
                    use_container_width=True
                ):
                    conn = get_connection()

                    conn.execute(
                        """
                        UPDATE breaks
                        SET end_time = ?
                        WHERE id = ? AND end_time IS NULL
                        """,
                        (
                            current_time(),
                            active_break[0]
                        )
                    )

                    conn.commit()
                    conn.close()

                    st.success(
                        "Break ended successfully!"
                    )

                    st.rerun()

            else:

                st.subheader("Start a Break")

                break_types = [
                    "Tea Break",
                    "Lunch Break",
                    "Short Break"
                ]

                selected_break = st.selectbox(
                    "Select Break Type",
                    break_types
                )

                if st.button(
                    "Start Break",
                    use_container_width=True
                ):

                    conn = get_connection()

                    conn.execute(
                        """
                        INSERT INTO breaks
                        (employee_id, work_date, break_type,
                         start_time, end_time)
                        VALUES (?, ?, ?, ?, NULL)
                        """,
                        (
                            user["id"],
                            str(date.today()),
                            selected_break,
                            current_time()
                        )
                    )

                    conn.commit()
                    conn.close()

                    st.success(
                        f"{selected_break} started successfully!"
                    )

                    st.rerun()

                st.divider()

                if st.button(
                    "Check Out",
                    use_container_width=True
                ):

                    conn = get_connection()

                    conn.execute(
                        """
                        UPDATE attendance
                        SET check_out = ?
                        WHERE id = ? AND check_out IS NULL
                        """,
                        (
                            current_time(),
                            attendance[0]
                        )
                    )

                    conn.commit()
                    conn.close()

                    st.success(
                        "Check-out recorded successfully!"
                    )

                    st.rerun()

    # ----------------------------------------------
    # TODAY'S BREAK DETAILS
    # ----------------------------------------------

    st.divider()

    st.subheader("My Break History")

    breaks = get_today_breaks(user["id"])

    if breaks:

        break_data = []
        total_break_seconds = 0

        for index, record in enumerate(breaks, start=1):

            duration = calculate_duration(
                record[2],
                record[3]
            )

            total_break_seconds += duration

            break_data.append({
                "S.No": index,
                "Break Type": record[1],
                "Start Time": display_time(record[2]),
                "End Time": display_time(record[3]),
                "Duration": (
                    format_duration(duration)
                    if record[3]
                    else "In Progress"
                )
            })

        st.dataframe(
            pd.DataFrame(break_data),
            use_container_width=True,
            hide_index=True
        )

        st.metric(
            "Total Break Time",
            format_duration(total_break_seconds)
        )

    else:
        st.info("No breaks recorded today.")

    employee_profile()


# --------------------------------------------------
# ADMIN EMPLOYEE MANAGEMENT
# --------------------------------------------------

def admin_employee_management():

    st.header("Employee Management")

    tab1, tab2 = st.tabs([
        "Register Employee",
        "Employee List & Edit"
    ])

    with tab1:

        st.subheader("Register New Employee")

        with st.form("register_employee"):

            employee_code = st.text_input(
                "Employee ID",
                placeholder="MHFA001"
            )

            name = st.text_input("Employee Name")

            email = st.text_input("Email")

            mobile = st.text_input("Mobile")

            designation = st.text_input("Designation")

            department = st.text_input("Department")

            password = st.text_input(
                "Temporary Password",
                type="password"
            )

            role = st.selectbox(
                "Role",
                ["employee", "admin"]
            )

            submitted = st.form_submit_button(
                "Register Employee"
            )

            if submitted:

                if not all([
                    employee_code.strip(),
                    name.strip(),
                    password
                ]):
                    st.error(
                        "Employee ID, name and password "
                        "are required."
                    )

                else:

                    conn = get_connection()

                    try:
                        conn.execute(
                            """
                            INSERT INTO employees
                            (
                                employee_code, name, password,
                                role, active, email, mobile,
                                designation, department
                            )
                            VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?)
                            """,
                            (
                                employee_code.strip(),
                                name.strip(),
                                hash_password(password),
                                role,
                                email.strip(),
                                mobile.strip(),
                                designation.strip(),
                                department.strip()
                            )
                        )

                        conn.commit()

                        st.success(
                            f"Employee {employee_code} "
                            "registered successfully!"
                        )

                    except sqlite3.IntegrityError:
                        st.error(
                            "Employee ID or Employee Name "
                            "already exists."
                        )

                    finally:
                        conn.close()

    with tab2:

        st.subheader("Employee List")

        conn = get_connection()

        employees = conn.execute(
            """
            SELECT id, employee_code, name, role,
                   active, email, mobile, designation,
                   department
            FROM employees
            ORDER BY employee_code
            """
        ).fetchall()

        conn.close()

        if employees:

            employee_data = []

            for emp in employees:
                employee_data.append({
                    "Employee ID": emp[1],
                    "Name": emp[2],
                    "Role": emp[3].title(),
                    "Status": (
                        "Active" if emp[4] else "Inactive"
                    ),
                    "Email": emp[5],
                    "Mobile": emp[6],
                    "Designation": emp[7],
                    "Department": emp[8]
                })

            st.dataframe(
                pd.DataFrame(employee_data),
                use_container_width=True,
                hide_index=True
            )

            st.divider()

            employee_options = {
                f"{emp[1]} - {emp[2]}": emp
                for emp in employees
            }

            selected_label = st.selectbox(
                "Select Employee to Edit",
                list(employee_options.keys())
            )

            selected = employee_options[selected_label]

            with st.form("edit_employee"):

                edit_code = st.text_input(
                    "Employee ID",
                    value=selected[1] or ""
                )

                edit_name = st.text_input(
                    "Employee Name",
                    value=selected[2] or ""
                )

                edit_email = st.text_input(
                    "Email",
                    value=selected[5] or ""
                )

                edit_mobile = st.text_input(
                    "Mobile",
                    value=selected[6] or ""
                )

                edit_designation = st.text_input(
                    "Designation",
                    value=selected[7] or ""
                )

                edit_department = st.text_input(
                    "Department",
                    value=selected[8] or ""
                )

                edit_role = st.selectbox(
                    "Role",
                    ["employee", "admin"],
                    index=(
                        1 if selected[3] == "admin" else 0
                    )
                )

                edit_active = st.selectbox(
                    "Account Status",
                    ["Active", "Inactive"],
                    index=(
                        0 if selected[4] else 1
                    )
                )

                new_password = st.text_input(
                    "New Password (leave blank to retain current password)",
                    type="password"
                )

                save = st.form_submit_button(
                    "Save Employee Changes"
                )

                if save:

                    if not edit_code.strip() or not edit_name.strip():
                        st.error(
                            "Employee ID and Name are required."
                        )

                    else:

                        conn = get_connection()

                        try:

                            if selected[0] == st.session_state.user["id"]:
                                if edit_active == "Inactive":
                                    raise ValueError(
                                        "You cannot deactivate "
                                        "your own account."
                                    )

                                if edit_role != "admin":
                                    raise ValueError(
                                        "You cannot remove your "
                                        "own Admin role."
                                    )

                            if (
                                selected[3] == "admin"
                                and selected[4] == 1
                                and (
                                    edit_role != "admin"
                                    or edit_active != "Active"
                                )
                            ):

                                admin_count = conn.execute(
                                    """
                                    SELECT COUNT(*)
                                    FROM employees
                                    WHERE role = 'admin'
                                    AND active = 1
                                    """
                                ).fetchone()[0]

                                if admin_count <= 1:
                                    raise ValueError(
                                        "At least one active "
                                        "Admin account must remain."
                                    )

                            conn.execute(
                                """
                                UPDATE employees
                                SET employee_code = ?,
                                    name = ?,
                                    email = ?,
                                    mobile = ?,
                                    designation = ?,
                                    department = ?,
                                    role = ?,
                                    active = ?
                                WHERE id = ?
                                """,
                                (
                                    edit_code.strip(),
                                    edit_name.strip(),
                                    edit_email.strip(),
                                    edit_mobile.strip(),
                                    edit_designation.strip(),
                                    edit_department.strip(),
                                    edit_role,
                                    1 if edit_active == "Active" else 0,
                                    selected[0]
                                )
                            )

                            if new_password:
                                conn.execute(
                                    """
                                    UPDATE employees
                                    SET password = ?
                                    WHERE id = ?
                                    """,
                                    (
                                        hash_password(new_password),
                                        selected[0]
                                    )
                                )

                            conn.commit()

                            st.success(
                                "Employee profile updated successfully!"
                            )

                            if selected[0] == st.session_state.user["id"]:
                                st.session_state.user["employee_code"] = edit_code.strip()
                                st.session_state.user["name"] = edit_name.strip()
                                st.session_state.user["role"] = edit_role

                            st.rerun()

                        except (sqlite3.IntegrityError, ValueError) as error:
                            st.error(
                                f"Unable to save changes: {error}"
                            )

                        finally:
                            conn.close()


# --------------------------------------------------
# ADMIN ATTENDANCE REPORT
# --------------------------------------------------

def get_report_data(start_date, end_date):

    conn = get_connection()

    attendance_records = conn.execute(
        """
        SELECT
            a.id,
            e.employee_code,
            e.name,
            a.work_date,
            a.check_in,
            a.check_out,
            e.id
        FROM attendance a
        JOIN employees e ON a.employee_id = e.id
        WHERE a.work_date BETWEEN ? AND ?
        ORDER BY a.work_date, e.employee_code
        """,
        (str(start_date), str(end_date))
    ).fetchall()

    break_records = conn.execute(
        """
        SELECT
            b.employee_id,
            b.work_date,
            b.break_type,
            b.start_time,
            b.end_time
        FROM breaks b
        JOIN attendance a
            ON a.employee_id = b.employee_id
            AND a.work_date = b.work_date
        WHERE b.work_date BETWEEN ? AND ?
        ORDER BY b.work_date, b.employee_id, b.id
        """,
        (str(start_date), str(end_date))
    ).fetchall()

    conn.close()

    break_lookup = {}

    for record in break_records:

        key = (record[0], record[1])

        if key not in break_lookup:
            break_lookup[key] = []

        break_lookup[key].append(record[2:])

    report_rows = []

    maximum_breaks = max(
        [len(items) for items in break_lookup.values()],
        default=0
    )

    for attendance in attendance_records:

        employee_id = attendance[6]
        work_date = attendance[3]
        check_in = attendance[4]
        check_out = attendance[5]

        employee_breaks = break_lookup.get(
            (employee_id, work_date),
            []
        )

        total_break_seconds = 0

        row = {
            "Employee ID": attendance[1],
            "Employee Name": attendance[2],
            "Date": work_date,
            "Check-in": display_time(check_in),
        }

        for index in range(maximum_breaks):

            if index < len(employee_breaks):

                break_type, start, end = employee_breaks[index]

                duration = calculate_duration(start, end)

                total_break_seconds += duration

                row[f"Break {index + 1} Type"] = break_type
                row[f"Break {index + 1} Start"] = display_time(start)
                row[f"Break {index + 1} End"] = display_time(end)

                row[f"Break {index + 1} Duration"] = (
                    format_duration(duration)
                    if end
                    else "In Progress"
                )

            else:

                row[f"Break {index + 1} Type"] = ""
                row[f"Break {index + 1} Start"] = ""
                row[f"Break {index + 1} End"] = ""
                row[f"Break {index + 1} Duration"] = ""

        row["Total Break Time"] = format_duration(
            total_break_seconds
        )

        row["Check-out"] = display_time(check_out)

        if check_in and check_out:

            total_work_seconds = calculate_duration(
                check_in,
                check_out
            )

            net_seconds = max(
                0,
                total_work_seconds - total_break_seconds
            )

            row["Net Working Hours"] = format_duration(
                net_seconds
            )

        else:
            row["Net Working Hours"] = "Incomplete"

        report_rows.append(row)

    return report_rows, maximum_breaks


def create_excel_report(report_rows):

    df = pd.DataFrame(report_rows)

    output = BytesIO()

    with pd.ExcelWriter(
        output,
        engine="openpyxl"
    ) as writer:

        df.to_excel(
            writer,
            sheet_name="Attendance & Breaks",
            index=False
        )

        worksheet = writer.sheets["Attendance & Breaks"]

        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions

        for column_cells in worksheet.columns:

            max_length = max(
                len(str(cell.value or ""))
                for cell in column_cells
            )

            column_letter = column_cells[0].column_letter

            worksheet.column_dimensions[
                column_letter
            ].width = min(max_length + 3, 30)

    output.seek(0)

    return output.getvalue()


def admin_attendance_report():

    st.header("Attendance & Break Reports")

    col1, col2 = st.columns(2)

    with col1:
        start_date = st.date_input(
            "From Date",
            value=date.today()
        )

    with col2:
        end_date = st.date_input(
            "To Date",
            value=date.today()
        )

    if start_date > end_date:
        st.error("From Date cannot be after To Date.")
        return

    report_rows, maximum_breaks = get_report_data(
        start_date,
        end_date
    )

    st.divider()

    if report_rows:

        st.success(
            f"{len(report_rows)} attendance records found."
        )

        st.caption(
            f"Individual break columns available: {maximum_breaks}"
        )

        report_df = pd.DataFrame(report_rows)

        st.dataframe(
            report_df,
            use_container_width=True,
            hide_index=True
        )

        excel_data = create_excel_report(report_rows)

        st.download_button(
            label="Download Attendance & Break Report (Excel)",
            data=excel_data,
            file_name=(
                f"MHFA_Attendance_Break_Report_"
                f"{start_date}_{end_date}.xlsx"
            ),
            mime=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
            use_container_width=True
        )

    else:
        st.info(
            "No attendance records found for the selected dates."
        )


# --------------------------------------------------
# ADMIN LIVE DASHBOARD
# --------------------------------------------------

def admin_live_dashboard():

    st.header("Admin Dashboard")

    today = str(date.today())

    conn = get_connection()

    total_employees = conn.execute(
        """
        SELECT COUNT(*)
        FROM employees
        WHERE active = 1
        """
    ).fetchone()[0]

    attendance_count = conn.execute(
        """
        SELECT COUNT(*)
        FROM attendance
        WHERE work_date = ?
        """,
        (today,)
    ).fetchone()[0]

    checked_out = conn.execute(
        """
        SELECT COUNT(*)
        FROM attendance
        WHERE work_date = ?
        AND check_out IS NOT NULL
        """,
        (today,)
    ).fetchone()[0]

    on_break = conn.execute(
        """
        SELECT COUNT(DISTINCT employee_id)
        FROM breaks
        WHERE work_date = ?
        AND end_time IS NULL
        """,
        (today,)
    ).fetchone()[0]

    conn.close()

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Active Employees", total_employees)
    col2.metric("Checked In", attendance_count)
    col3.metric("Checked Out", checked_out)
    col4.metric("Currently on Break", on_break)

    st.divider()

    st.subheader("Today's Employee Status")

    conn = get_connection()

    records = conn.execute(
        """
        SELECT
            e.employee_code,
            e.name,
            a.check_in,
            a.check_out,
            b.break_type,
            b.start_time,
            b.end_time
        FROM employees e
        LEFT JOIN attendance a
            ON e.id = a.employee_id
            AND a.work_date = ?
        LEFT JOIN breaks b
            ON e.id = b.employee_id
            AND b.work_date = ?
            AND b.end_time IS NULL
        WHERE e.active = 1
        ORDER BY e.employee_code
        """,
        (today, today)
    ).fetchall()

    conn.close()

    dashboard_data = []

    for record in records:

        if record[3]:
            status = "Checked Out"
        elif record[4]:
            status = "On Break"
        elif record[2]:
            status = "Working"
        else:
            status = "Not Checked In"

        dashboard_data.append({
            "Employee ID": record[0],
            "Employee Name": record[1],
            "Check-in": display_time(record[2]),
            "Current Status": status,
            "Break Type": record[4] or "-",
            "Break Started": display_time(record[5]),
            "Check-out": display_time(record[3])
        })

    st.dataframe(
        pd.DataFrame(dashboard_data),
        use_container_width=True,
        hide_index=True
    )


# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

def main():

    if st.session_state.user is None:
        login_page()
        return

    user = st.session_state.user

    employee = get_employee(user["id"])

    if employee is None or not employee[4]:
        st.error(
            "Your account is inactive or unavailable."
        )
        logout()
        return

    st.sidebar.title("Break Time Finder")

    st.sidebar.write(
        f"**{user['name']}**"
    )

    st.sidebar.write(
        f"Employee ID: {user['employee_code']}"
    )

    if user["role"] == "admin":

        page = st.sidebar.radio(
            "Navigation",
            [
                "Admin Dashboard",
                "Employee Management",
                "Attendance & Break Reports",
                "My Profile"
            ]
        )

        if page == "Admin Dashboard":
            admin_live_dashboard()

        elif page == "Employee Management":
            admin_employee_management()

        elif page == "Attendance & Break Reports":
            admin_attendance_report()

        elif page == "My Profile":
            employee_profile()

    else:

        page = st.sidebar.radio(
            "Navigation",
            [
                "My Attendance & Breaks",
                "My Profile"
            ]
        )

        if page == "My Attendance & Breaks":
            employee_dashboard()

        elif page == "My Profile":
            employee_profile()

    st.sidebar.divider()

    if st.sidebar.button(
        "Logout",
        use_container_width=True
    ):
        logout()


if __name__ == "__main__":
    main()
