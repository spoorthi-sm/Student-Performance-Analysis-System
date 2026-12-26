from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from pathlib import Path
from functools import wraps

app = Flask(__name__)
app.secret_key = "change-this-demo-secret"
DB_PATH = Path(__file__).with_name("students.db")

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usn TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
            department TEXT, semester TEXT)""")
        con.execute("""CREATE TABLE IF NOT EXISTS marks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            subject TEXT NOT NULL, marks REAL NOT NULL,
            max_marks REAL NOT NULL DEFAULT 100,
            FOREIGN KEY(student_id) REFERENCES students(id),
            UNIQUE(student_id, subject))""")

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def category(pct):
    if pct >= 85: return "Excellent"
    if pct >= 70: return "Good"
    if pct >= 50: return "Average"
    return "Needs Improvement"

@app.route("/", methods=["GET"])
def home():
    if not session.get("logged_in"):
        return redirect(url_for("login"))
    return redirect(url_for("dashboard"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        # Demo login for local Skill Lab prototype. Change before any real deployment.
        if request.form.get("username") == "admin" and request.form.get("password") == "admin123":
            session["logged_in"] = True
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    with db() as con:

        students = con.execute(
            "SELECT * FROM students ORDER BY name"
        ).fetchall()

        mark_rows = con.execute("""
            SELECT m.*, s.name, s.usn
            FROM marks m
            JOIN students s ON s.id=m.student_id
        """).fetchall()

        count = len(students)

        avg = (
            sum((r["marks"] / r["max_marks"]) * 100
                for r in mark_rows) / len(mark_rows)
        ) if mark_rows else 0

        subject_rows = con.execute("""
            SELECT subject,
            AVG(marks * 100.0 / max_marks) AS avg_pct
            FROM marks
            GROUP BY subject
            ORDER BY subject
        """).fetchall()

        recent = con.execute("""
            SELECT s.id, s.name, s.usn,
            SUM(m.marks) AS obtained,
            SUM(m.max_marks) AS maximum
            FROM students s
            LEFT JOIN marks m ON s.id=m.student_id
            GROUP BY s.id
            ORDER BY s.name
            LIMIT 8
        """).fetchall()

        performance_counts = {
            "Excellent": 0,
            "Good": 0,
            "Average": 0,
            "Needs Improvement": 0
        }

        at_risk_students = []

        for student in students:

            rows = con.execute("""
                SELECT marks, max_marks
                FROM marks
                WHERE student_id=?
            """, (student["id"],)).fetchall()

            total = sum(r["marks"] for r in rows)
            maximum = sum(r["max_marks"] for r in rows)

            if maximum > 0:

                percentage = total * 100 / maximum
                student_category = category(percentage)

                performance_counts[student_category] += 1

                if percentage < 50:
                    at_risk_students.append({
                        "id": student["id"],
                        "name": student["name"],
                        "usn": student["usn"],
                        "percentage": percentage,
                        "status": "Needs Improvement"
                    })

            else:

                at_risk_students.append({
                    "id": student["id"],
                    "name": student["name"],
                    "usn": student["usn"],
                    "percentage": None,
                    "status": "Marks Pending"
                })

    return render_template(
        "dashboard.html",
        count=count,
        avg=avg,
        subjects=subject_rows,
        recent=recent,
        performance_counts=performance_counts,
        at_risk_students=at_risk_students
    )

@app.route("/students", methods=["GET", "POST"])
@login_required
def students():
    if request.method == "POST":
        try:
            with db() as con:
                con.execute("INSERT INTO students(usn,name,department,semester) VALUES(?,?,?,?)",
                    (request.form["usn"].strip(), request.form["name"].strip(),
                     request.form.get("department","").strip(), request.form.get("semester","").strip()))
            flash("Student added successfully.")
        except sqlite3.IntegrityError:
            flash("That USN already exists. Please use a unique USN.")
        return redirect(url_for("students"))
    with db() as con:
        rows = con.execute("SELECT * FROM students ORDER BY name").fetchall()
    return render_template("students.html", students=rows)

@app.route("/students/<int:sid>/edit", methods=["GET", "POST"])
@login_required
def edit_student(sid):

    with db() as con:
        student = con.execute(
            "SELECT * FROM students WHERE id=?", (sid,)
        ).fetchone()

        if not student:
            return redirect(url_for("students"))

        if request.method == "POST":
            try:
                con.execute("""
                    UPDATE students
                    SET usn=?, name=?, department=?, semester=?
                    WHERE id=?
                """, (
                    request.form["usn"].strip(),
                    request.form["name"].strip(),
                    request.form.get("department", "").strip(),
                    request.form.get("semester", "").strip(),
                    sid
                ))

                flash("Student details updated successfully.")

            except sqlite3.IntegrityError:
                flash("USN already exists. Please enter a unique USN.")

            return redirect(url_for("students"))

    return render_template("edit_student.html", student=student)

@app.route("/students/<int:sid>/delete", methods=["POST"])
@login_required
def delete_student(sid):
    with db() as con:
        con.execute("DELETE FROM marks WHERE student_id=?", (sid,))
        con.execute("DELETE FROM students WHERE id=?", (sid,))
    flash("Student and associated marks deleted.")
    return redirect(url_for("students"))

@app.route("/marks", methods=["GET", "POST"])
@login_required
def marks():
    with db() as con:
        students = con.execute(
            "SELECT * FROM students ORDER BY name"
        ).fetchall()

        if request.method == "POST":
            try:
                obtained = float(request.form["marks"])
                maximum = float(request.form["max_marks"])
                subject = request.form["subject"].strip()
                student_id = request.form["student_id"]

                if (
                    not subject
                    or maximum <= 0
                    or obtained < 0
                    or obtained > maximum
                ):
                    raise ValueError()

                con.execute("""
                    INSERT INTO marks(student_id, subject, marks, max_marks)
                    VALUES(?,?,?,?)
                    ON CONFLICT(student_id, subject)
                    DO UPDATE SET
                        marks=excluded.marks,
                        max_marks=excluded.max_marks
                """, (student_id, subject, obtained, maximum))

                flash("Marks saved successfully.")

            except (ValueError, KeyError):
                flash("Enter valid marks. Obtained marks must be between 0 and maximum marks.")

            return redirect(url_for("marks"))

        rows = con.execute("""
            SELECT m.*, s.name, s.usn
            FROM marks m
            JOIN students s ON s.id = m.student_id
            ORDER BY s.name, m.subject
        """).fetchall()

    return render_template("marks.html", students=students, marks=rows)


@app.route("/marks/<int:mid>/edit", methods=["GET", "POST"])
@login_required
def edit_marks(mid):
    with db() as con:
        mark = con.execute(
            "SELECT * FROM marks WHERE id=?", (mid,)
        ).fetchone()

        if not mark:
            flash("Marks record not found.")
            return redirect(url_for("marks"))

        students = con.execute(
            "SELECT * FROM students ORDER BY name"
        ).fetchall()

        if request.method == "POST":
            try:
                obtained = float(request.form["marks"])
                maximum = float(request.form["max_marks"])
                subject = request.form["subject"].strip()
                student_id = request.form["student_id"]

                if (
                    not subject
                    or maximum <= 0
                    or obtained < 0
                    or obtained > maximum
                ):
                    raise ValueError()

                con.execute("""
                    UPDATE marks
                    SET student_id=?, subject=?, marks=?, max_marks=?
                    WHERE id=?
                """, (student_id, subject, obtained, maximum, mid))

                flash("Marks updated successfully.")

            except ValueError:
                flash("Please enter valid marks.")

            except sqlite3.IntegrityError:
                flash("This student already has marks recorded for that subject.")

            return redirect(url_for("marks"))

    return render_template("edit_marks.html", mark=mark, students=students)


@app.route("/marks/<int:mid>/delete", methods=["POST"])
@login_required
def delete_marks(mid):
    with db() as con:
        con.execute("DELETE FROM marks WHERE id=?", (mid,))

    flash("Marks deleted successfully.")
    return redirect(url_for("marks"))

@app.route("/reports")
@login_required
def reports():
    with db() as con:
        students = con.execute("SELECT * FROM students ORDER BY name").fetchall()
        results = []
        for s in students:
            rows = con.execute("SELECT * FROM marks WHERE student_id=? ORDER BY subject", (s["id"],)).fetchall()
            obtained = sum(r["marks"] for r in rows)
            maximum = sum(r["max_marks"] for r in rows)
            pct = obtained * 100 / maximum if maximum else 0
            results.append({"student":s, "marks":rows, "obtained":obtained,
                            "maximum":maximum, "percentage":pct,
                            "category":category(pct) if maximum else "No marks entered"})
    return render_template("reports.html", results=results)

@app.route("/report/<int:sid>")
@login_required
def student_report(sid):
    with db() as con:
        student = con.execute(
            "SELECT * FROM students WHERE id=?", (sid,)
        ).fetchone()

        if not student:
            return redirect(url_for("reports"))

        rows = con.execute(
            "SELECT * FROM marks WHERE student_id=? ORDER BY subject",
            (sid,)
        ).fetchall()

    obtained = sum(r["marks"] for r in rows)
    maximum = sum(r["max_marks"] for r in rows)

    percentage = obtained * 100 / maximum if maximum else 0

    performance_category = (
        category(percentage) if maximum else "No marks entered"
    )

    # Calculate subject-wise performance
    subject_performance = []

    for m in rows:
        subject_percentage = (m["marks"] / m["max_marks"]) * 100

        subject_performance.append({
            "subject": m["subject"],
            "percentage": subject_percentage
        })

    # Calculate insights
    if subject_performance:

        strongest = max(
            subject_performance,
            key=lambda x: x["percentage"]
        )

        weakest = min(
            subject_performance,
            key=lambda x: x["percentage"]
        )

        average_subject_performance = sum(
            s["percentage"] for s in subject_performance
        ) / len(subject_performance)

        if len(subject_performance) == 1:
            weakest = None

        if weakest and weakest["percentage"] < 50:
            recommendation = (
                f"Focus on improving performance in {weakest['subject']}. "
                "Regular practice and additional revision are recommended."
            )

        elif weakest and weakest["percentage"] < 70:
            recommendation = (
                f"Give additional attention to {weakest['subject']} "
                "through regular practice and revision."
            )

        elif percentage >= 85:
            recommendation = (
                "Excellent performance! Continue maintaining this "
                "consistency across all subjects."
            )

        else:
            recommendation = (
                "Good progress! Continue practising regularly "
                "to improve overall academic performance."
            )

    else:
        strongest = None
        weakest = None
        average_subject_performance = 0
        recommendation = "Enter marks to generate performance insights."

    return render_template(
        "student_report.html",
        student=student,
        marks=rows,
        obtained=obtained,
        maximum=maximum,
        percentage=percentage,
        category=performance_category,
        strongest=strongest,
        weakest=weakest,
        average_subject_performance=average_subject_performance,
        recommendation=recommendation
    )



if __name__ == "__main__":
    init_db()
    app.run(debug=True)
