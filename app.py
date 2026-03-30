import streamlit as st
import sqlite3
import hashlib
from datetime import date, datetime
import pandas as pd

# --------------------------
# PAGE CONFIG
# --------------------------
st.set_page_config(
    page_title="SAWARIYA INSTITUTE - Attendance Portal",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --------------------------
# CUSTOM CSS
# --------------------------
st.markdown(
    """
    <style>
    .stApp {
        background: linear-gradient(135deg, #f8fbff 0%, #eef4ff 35%, #fff6fb 100%);
    }
    .main-title {
        font-size: 40px;
        font-weight: 800;
        background: linear-gradient(90deg, #5b4bff, #d946ef, #ff7a59);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 6px;
    }
    .sub-title {
        color: #475569;
        font-size: 16px;
        margin-bottom: 18px;
    }
    .glass {
        background: rgba(255,255,255,0.76);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(255,255,255,0.45);
        border-radius: 20px;
        padding: 16px;
        box-shadow: 0 10px 30px rgba(78, 89, 140, 0.12);
    }
    .metric-box {
        background: linear-gradient(135deg, #ffffff, #f7f8ff);
        border-radius: 18px;
        padding: 14px;
        box-shadow: 0 8px 24px rgba(0,0,0,0.08);
        border: 1px solid #edf0ff;
    }
    .small-muted {
        color: #64748b;
        font-size: 13px;
    }
    .success-chip {
        display: inline-block;
        background: #dcfce7;
        color: #166534;
        padding: 6px 12px;
        border-radius: 999px;
        font-size: 13px;
        font-weight: 600;
    }
    .danger-chip {
        display: inline-block;
        background: #fee2e2;
        color: #991b1b;
        padding: 6px 12px;
        border-radius: 999px;
        font-size: 13px;
        font-weight: 600;
    }
    .warn-chip {
        display: inline-block;
        background: #fef3c7;
        color: #92400e;
        padding: 6px 12px;
        border-radius: 999px;
        font-size: 13px;
        font-weight: 600;
    }
    div[data-testid="stMetricValue"] {
        font-size: 28px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# --------------------------
# DATABASE
# --------------------------
DB_NAME = "sawariya_attendance.db"


def get_connection():
    conn = sqlite3.connect(DB_NAME, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


conn = get_connection()


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def init_db():
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS classes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            class_name TEXT UNIQUE NOT NULL,
            description TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            class_id INTEGER NOT NULL,
            student_name TEXT NOT NULL,
            roll_no TEXT,
            phone TEXT,
            notes TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(class_id) REFERENCES classes(id) ON DELETE CASCADE
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            class_id INTEGER NOT NULL,
            attendance_date TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('Present','Absent','Leave')),
            remarks TEXT,
            marked_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(student_id, attendance_date),
            FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE,
            FOREIGN KEY(class_id) REFERENCES classes(id) ON DELETE CASCADE
        )
        """
    )

    cur.execute("SELECT * FROM admins WHERE username = ?", ("admin",))
    existing_admin = cur.fetchone()
    if not existing_admin:
        cur.execute(
            "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
            ("admin", hash_password("admin123")),
        )

    conn.commit()


init_db()

# --------------------------
# HELPERS
# --------------------------
def login(username: str, password: str) -> bool:
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM admins WHERE username = ? AND password_hash = ?",
        (username, hash_password(password)),
    )
    return cur.fetchone() is not None


def get_classes():
    cur = conn.cursor()
    cur.execute("SELECT * FROM classes ORDER BY class_name")
    return cur.fetchall()


def get_students(class_id=None):
    cur = conn.cursor()
    if class_id:
        cur.execute(
            "SELECT * FROM students WHERE class_id = ? ORDER BY student_name",
            (class_id,),
        )
    else:
        cur.execute(
            """
            SELECT students.*, classes.class_name
            FROM students
            JOIN classes ON students.class_id = classes.id
            ORDER BY classes.class_name, students.student_name
            """
        )
    return cur.fetchall()


def get_class_name(class_id):
    cur = conn.cursor()
    cur.execute("SELECT class_name FROM classes WHERE id = ?", (class_id,))
    row = cur.fetchone()
    return row[0] if row else "Unknown"


def add_class(class_name, description):
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO classes (class_name, description) VALUES (?, ?)",
            (class_name.strip(), description.strip()),
        )
        conn.commit()
        return True, "Class added successfully."
    except sqlite3.IntegrityError:
        return False, "This class already exists."


def update_class(class_id, class_name, description):
    try:
        cur = conn.cursor()
        cur.execute(
            "UPDATE classes SET class_name = ?, description = ? WHERE id = ?",
            (class_name.strip(), description.strip(), class_id),
        )
        conn.commit()
        return True, "Class updated successfully."
    except sqlite3.IntegrityError:
        return False, "Another class with this name already exists."


def delete_class(class_id):
    cur = conn.cursor()
    cur.execute("DELETE FROM attendance WHERE class_id = ?", (class_id,))
    cur.execute("DELETE FROM students WHERE class_id = ?", (class_id,))
    cur.execute("DELETE FROM classes WHERE id = ?", (class_id,))
    conn.commit()


def add_student(class_id, student_name, roll_no, phone, notes):
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO students (class_id, student_name, roll_no, phone, notes)
        VALUES (?, ?, ?, ?, ?)
        """,
        (class_id, student_name.strip(), roll_no.strip(), phone.strip(), notes.strip()),
    )
    conn.commit()


def update_student(student_id, student_name, roll_no, phone, notes, class_id):
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE students
        SET student_name = ?, roll_no = ?, phone = ?, notes = ?, class_id = ?
        WHERE id = ?
        """,
        (student_name.strip(), roll_no.strip(), phone.strip(), notes.strip(), class_id, student_id),
    )
    conn.commit()


def delete_student(student_id):
    cur = conn.cursor()
    cur.execute("DELETE FROM attendance WHERE student_id = ?", (student_id,))
    cur.execute("DELETE FROM students WHERE id = ?", (student_id,))
    conn.commit()


def upsert_attendance(student_id, class_id, attendance_date, status, remarks=""):
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO attendance (student_id, class_id, attendance_date, status, remarks)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(student_id, attendance_date)
        DO UPDATE SET status = excluded.status, remarks = excluded.remarks, class_id = excluded.class_id
        """,
        (student_id, class_id, attendance_date, status, remarks.strip()),
    )
    conn.commit()


def get_attendance_for_date(class_id, attendance_date):
    cur = conn.cursor()
    cur.execute(
        """
        SELECT a.student_id, a.status, a.remarks
        FROM attendance a
        WHERE a.class_id = ? AND a.attendance_date = ?
        """,
        (class_id, attendance_date),
    )
    rows = cur.fetchall()
    return {row["student_id"]: {"status": row["status"], "remarks": row["remarks"]} for row in rows}


def get_student_percentage(student_id):
    cur = conn.cursor()
    cur.execute(
        "SELECT COUNT(*) AS total FROM attendance WHERE student_id = ?",
        (student_id,),
    )
    total = cur.fetchone()["total"]

    cur.execute(
        "SELECT COUNT(*) AS present_count FROM attendance WHERE student_id = ? AND status = 'Present'",
        (student_id,),
    )
    present = cur.fetchone()["present_count"]

    percentage = round((present / total) * 100, 2) if total > 0 else 0.0
    return total, present, percentage


def get_dashboard_stats():
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) AS c FROM classes")
    total_classes = cur.fetchone()["c"]

    cur.execute("SELECT COUNT(*) AS c FROM students")
    total_students = cur.fetchone()["c"]

    today_str = str(date.today())
    cur.execute("SELECT COUNT(*) AS c FROM attendance WHERE attendance_date = ?", (today_str,))
    total_marked_today = cur.fetchone()["c"]

    cur.execute("SELECT COUNT(*) AS c FROM attendance WHERE attendance_date = ? AND status = 'Present'", (today_str,))
    present_today = cur.fetchone()["c"]

    return total_classes, total_students, total_marked_today, present_today


def get_class_report(class_id):
    students = get_students(class_id)
    report = []
    for student in students:
        total, present, percentage = get_student_percentage(student["id"])
        report.append(
            {
                "Student Name": student["student_name"],
                "Roll No": student["roll_no"],
                "Phone": student["phone"],
                "Total Marked Days": total,
                "Present Days": present,
                "Attendance %": percentage,
            }
        )
    return pd.DataFrame(report)


def get_recent_attendance(limit=20):
    cur = conn.cursor()
    cur.execute(
        """
        SELECT a.attendance_date, a.status, s.student_name, c.class_name, a.remarks
        FROM attendance a
        JOIN students s ON a.student_id = s.id
        JOIN classes c ON a.class_id = c.id
        ORDER BY a.attendance_date DESC, a.marked_at DESC
        LIMIT ?
        """,
        (limit,),
    )
    return cur.fetchall()


# --------------------------
# SESSION STATE
# --------------------------
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "selected_class_id" not in st.session_state:
    st.session_state.selected_class_id = None


# --------------------------
# LOGIN SCREEN
# --------------------------
if not st.session_state.logged_in:
    left, center, right = st.columns([1, 1.2, 1])
    with center:
        st.markdown('<div class="glass">', unsafe_allow_html=True)
        st.markdown('<div class="main-title">🎓 SAWARIYA INSTITUTE</div>', unsafe_allow_html=True)
        st.markdown('<div class="sub-title">Premium Attendance & Student Management Portal</div>', unsafe_allow_html=True)
        st.info("Default Admin Login → Username: admin | Password: admin123")

        with st.form("login_form"):
            username = st.text_input("Admin Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login", use_container_width=True)

            if submitted:
                if login(username, password):
                    st.session_state.logged_in = True
                    st.success("Login successful.")
                    st.rerun()
                else:
                    st.error("Invalid username or password.")
        st.markdown('</div>', unsafe_allow_html=True)
    st.stop()


# --------------------------
# SIDEBAR
# --------------------------
with st.sidebar:
    st.markdown("## 🎓 SAWARIYA INSTITUTE")
    st.caption("Admin Control Panel")

    menu = st.radio(
        "Navigation",
        [
            "Dashboard",
            "Take Attendance",
            "Class-wise Attendance",
            "Manage Classes",
            "Manage Students",
            "Reports & Export",
            "Settings",
        ],
    )

    st.divider()
    if st.button("Logout", use_container_width=True):
        st.session_state.logged_in = False
        st.rerun()


# --------------------------
# HEADER
# --------------------------
st.markdown('<div class="main-title">SAWARIYA INSTITUTE</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="sub-title">Smart, colorful, premium attendance website for tuition & school management</div>',
    unsafe_allow_html=True,
)


# --------------------------
# DASHBOARD
# --------------------------
if menu == "Dashboard":
    total_classes, total_students, total_marked_today, present_today = get_dashboard_stats()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Classes", total_classes)
    c2.metric("Total Students", total_students)
    c3.metric("Attendance Marked Today", total_marked_today)
    c4.metric("Present Today", present_today)

    st.write("")
    left, right = st.columns([1.3, 1])

    with left:
        st.markdown("### 📌 Recent Attendance Activity")
        recent = get_recent_attendance(30)
        if recent:
            recent_df = pd.DataFrame(recent)
            recent_df.columns = ["Date", "Status", "Student", "Class", "Remarks"]
            st.dataframe(recent_df, use_container_width=True, hide_index=True)
        else:
            st.info("No attendance records available yet.")

    with right:
        st.markdown("### 🚀 Quick Features")
        st.markdown(
            """
            <div class="glass">
            ✅ Admin Login<br>
            ✅ Add/Edit/Delete Classes<br>
            ✅ Add/Edit/Delete Students<br>
            ✅ Daily Attendance with Calendar<br>
            ✅ Automatic Attendance Percentage<br>
            ✅ Class-wise Reports<br>
            ✅ Export to CSV<br>
            ✅ Leave / Absent / Present Tracking
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.write("")
        st.markdown("### 💡 Tips")
        st.caption("1. First add classes.")
        st.caption("2. Then add students.")
        st.caption("3. Use Take Attendance daily.")
        st.caption("4. View class-wise percentages in reports.")


# --------------------------
# TAKE ATTENDANCE
# --------------------------
elif menu == "Take Attendance":
    st.markdown("### 🗓️ Take Daily Attendance")
    classes = get_classes()

    if not classes:
        st.warning("Please add at least one class first.")
    else:
        class_map = {c["class_name"]: c["id"] for c in classes}
        selected_class_name = st.selectbox("Select Class", list(class_map.keys()))
        class_id = class_map[selected_class_name]
        selected_date = st.date_input("Select Date", value=date.today())
        selected_date_str = str(selected_date)

        students = get_students(class_id)
        if not students:
            st.warning("No students found in this class. Add students first.")
        else:
            existing = get_attendance_for_date(class_id, selected_date_str)
            st.markdown(f"#### Attendance for {selected_class_name} on {selected_date.strftime('%d %b %Y')}")

            with st.form("attendance_form"):
                attendance_payload = []
                for student in students:
                    s1, s2 = st.columns([2.2, 1])
                    with s1:
                        default_status = existing.get(student["id"], {}).get("status", "Present")
                        status = st.radio(
                            f"{student['student_name']} ({student['roll_no'] if student['roll_no'] else 'No Roll No'})",
                            ["Present", "Absent", "Leave"],
                            index=["Present", "Absent", "Leave"].index(default_status),
                            horizontal=True,
                            key=f"attendance_{student['id']}",
                        )
                    with s2:
                        remarks = st.text_input(
                            f"Remarks - {student['student_name']}",
                            value=existing.get(student["id"], {}).get("remarks", ""),
                            key=f"remarks_{student['id']}",
                        )
                    attendance_payload.append((student["id"], status, remarks))

                submitted = st.form_submit_button("Save Attendance", use_container_width=True)
                if submitted:
                    for student_id, status, remarks in attendance_payload:
                        upsert_attendance(student_id, class_id, selected_date_str, status, remarks)
                    st.success("Attendance saved successfully.")
                    st.rerun()


# --------------------------
# CLASS-WISE ATTENDANCE VIEW
# --------------------------
elif menu == "Class-wise Attendance":
    st.markdown("### 📚 Class-wise Student Attendance Percentage")
    classes = get_classes()

    if not classes:
        st.warning("No classes available.")
    else:
        button_cols = st.columns(min(4, max(1, len(classes))))
        for idx, cls in enumerate(classes):
            with button_cols[idx % len(button_cols)]:
                if st.button(cls["class_name"], use_container_width=True):
                    st.session_state.selected_class_id = cls["id"]

        if st.session_state.selected_class_id:
            class_id = st.session_state.selected_class_id
            st.markdown(f"#### Students of {get_class_name(class_id)}")
            students = get_students(class_id)
            if not students:
                st.info("No students in this class.")
            else:
                rows = []
                for student in students:
                    total, present, percentage = get_student_percentage(student["id"])
                    rows.append(
                        {
                            "Student Name": student["student_name"],
                            "Roll No": student["roll_no"],
                            "Phone": student["phone"],
                            "Present Days": present,
                            "Total Days": total,
                            "Attendance %": percentage,
                        }
                    )

                df = pd.DataFrame(rows)
                st.dataframe(df, use_container_width=True, hide_index=True)

                st.markdown("#### Performance Status")
                for row in rows:
                    pct = row["Attendance %"]
                    if pct >= 75:
                        chip = f'<span class="success-chip">Good - {pct}%</span>'
                    elif pct >= 50:
                        chip = f'<span class="warn-chip">Average - {pct}%</span>'
                    else:
                        chip = f'<span class="danger-chip">Low - {pct}%</span>'
                    st.markdown(f"**{row['Student Name']}** &nbsp;&nbsp; {chip}", unsafe_allow_html=True)


# --------------------------
# MANAGE CLASSES
# --------------------------
elif menu == "Manage Classes":
    st.markdown("### 🏫 Manage Classes")

    left, right = st.columns([1, 1.2])

    with left:
        st.markdown("#### Add New Class")
        with st.form("add_class_form"):
            class_name = st.text_input("Class Name", placeholder="Example: Class 9")
            description = st.text_area("Description", placeholder="Science batch / Morning batch / Section A")
            add_class_btn = st.form_submit_button("Add Class", use_container_width=True)
            if add_class_btn:
                if class_name.strip():
                    success, msg = add_class(class_name, description)
                    if success:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)
                else:
                    st.error("Class name is required.")

    with right:
        st.markdown("#### Existing Classes")
        classes = get_classes()
        if not classes:
            st.info("No classes available.")
        else:
            for cls in classes:
                with st.expander(f"{cls['class_name']}"):
                    st.write(f"Description: {cls['description'] if cls['description'] else 'No description'}")
                    new_name = st.text_input("Edit Class Name", value=cls["class_name"], key=f"cls_name_{cls['id']}")
                    new_desc = st.text_area("Edit Description", value=cls["description"] or "", key=f"cls_desc_{cls['id']}")
                    c1, c2 = st.columns(2)
                    with c1:
                        if st.button("Update", key=f"update_class_{cls['id']}", use_container_width=True):
                            success, msg = update_class(cls["id"], new_name, new_desc)
                            if success:
                                st.success(msg)
                                st.rerun()
                            else:
                                st.error(msg)
                    with c2:
                        if st.button("Delete", key=f"delete_class_{cls['id']}", use_container_width=True):
                            delete_class(cls["id"])
                            st.success("Class deleted successfully.")
                            st.rerun()


# --------------------------
# MANAGE STUDENTS
# --------------------------
elif menu == "Manage Students":
    st.markdown("### 👨‍🎓 Manage Students")
    classes = get_classes()

    if not classes:
        st.warning("Please create a class first.")
    else:
        class_map = {c["class_name"]: c["id"] for c in classes}
        selected_class_name = st.selectbox("Select Class", list(class_map.keys()), key="manage_students_class")
        class_id = class_map[selected_class_name]

        left, right = st.columns([1, 1.5])

        with left:
            st.markdown("#### Add Student")
            with st.form("add_student_form"):
                student_name = st.text_input("Student Name")
                roll_no = st.text_input("Roll Number")
                phone = st.text_input("Phone Number")
                notes = st.text_area("Notes")
                add_student_btn = st.form_submit_button("Add Student", use_container_width=True)
                if add_student_btn:
                    if student_name.strip():
                        add_student(class_id, student_name, roll_no, phone, notes)
                        st.success("Student added successfully.")
                        st.rerun()
                    else:
                        st.error("Student name is required.")

        with right:
            st.markdown(f"#### Students in {selected_class_name}")
            students = get_students(class_id)
            if not students:
                st.info("No students found in this class.")
            else:
                for student in students:
                    with st.expander(f"{student['student_name']} ({student['roll_no'] if student['roll_no'] else 'No Roll'})"):
                        new_student_name = st.text_input("Edit Name", value=student["student_name"], key=f"student_name_{student['id']}")
                        new_roll = st.text_input("Edit Roll No", value=student["roll_no"] or "", key=f"student_roll_{student['id']}")
                        new_phone = st.text_input("Edit Phone", value=student["phone"] or "", key=f"student_phone_{student['id']}")
                        new_notes = st.text_area("Edit Notes", value=student["notes"] or "", key=f"student_notes_{student['id']}")

                        new_class_name = st.selectbox(
                            "Move to Class",
                            list(class_map.keys()),
                            index=list(class_map.values()).index(student["class_id"]),
                            key=f"move_class_{student['id']}",
                        )
                        new_class_id = class_map[new_class_name]

                        c1, c2 = st.columns(2)
                        with c1:
                            if st.button("Update Student", key=f"update_student_{student['id']}", use_container_width=True):
                                update_student(
                                    student["id"],
                                    new_student_name,
                                    new_roll,
                                    new_phone,
                                    new_notes,
                                    new_class_id,
                                )
                                st.success("Student updated successfully.")
                                st.rerun()
                        with c2:
                            if st.button("Delete Student", key=f"delete_student_{student['id']}", use_container_width=True):
                                delete_student(student["id"])
                                st.success("Student deleted successfully.")
                                st.rerun()


# --------------------------
# REPORTS
# --------------------------
elif menu == "Reports & Export":
    st.markdown("### 📊 Reports & Export")
    classes = get_classes()

    if not classes:
        st.warning("No classes available.")
    else:
        class_map = {c["class_name"]: c["id"] for c in classes}
        selected_class_name = st.selectbox("Select Class for Report", list(class_map.keys()), key="report_class")
        class_id = class_map[selected_class_name]

        report_df = get_class_report(class_id)
        if report_df.empty:
            st.info("No students found for this class.")
        else:
            st.dataframe(report_df, use_container_width=True, hide_index=True)

            csv = report_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                "⬇️ Download CSV Report",
                data=csv,
                file_name=f"{selected_class_name.lower().replace(' ', '_')}_attendance_report.csv",
                mime="text/csv",
                use_container_width=True,
            )

            avg_attendance = round(report_df["Attendance %"].mean(), 2)
            st.metric("Average Attendance %", f"{avg_attendance}%")


# --------------------------
# SETTINGS
# --------------------------
elif menu == "Settings":
    st.markdown("### ⚙️ Settings")
    st.markdown(
        """
        <div class="glass">
        <b>Default Admin Credentials</b><br><br>
        Username: <code>admin</code><br>
        Password: <code>admin123</code><br><br>
        <span class="small-muted">For production use, change the default password in the database or add a proper admin management module.</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.write("")
    st.markdown("### 🌟 Suggested Future Upgrades")
    st.markdown(
        """
        - Parent login portal
        - Student dashboard
        - Fee tracking
        - WhatsApp SMS alerts for low attendance
        - Monthly PDF report card
        - Subject-wise attendance
        - Multiple teachers login
        - Cloud deployment on Render / Railway / AWS
        """
    )

    st.write("")
    st.success("Your premium attendance website base is ready.")
