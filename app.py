from flask import Flask, render_template, request, redirect, url_for, flash, session
import sqlite3
from functools import wraps
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "college.db"
app = Flask(__name__)
app.secret_key = "change-this-secret-key-before-deployment"


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'admin'
        );
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
            phone TEXT, department TEXT NOT NULL, year TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS faculty (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
            department TEXT NOT NULL, phone TEXT
        );
        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL, title TEXT NOT NULL,
            department TEXT NOT NULL, credits INTEGER NOT NULL DEFAULT 3
        );
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
            course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
            date TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('Present','Absent')),
            UNIQUE(student_id, course_id, date)
        );
        CREATE TABLE IF NOT EXISTS fees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
            amount REAL NOT NULL, paid REAL NOT NULL DEFAULT 0,
            due_date TEXT NOT NULL, note TEXT
        );
        """)
        con.execute("INSERT OR IGNORE INTO users(username,password,role) VALUES('admin','admin123','admin')")
        con.execute("INSERT OR IGNORE INTO courses(code,title,department,credits) VALUES('CS101','Introduction to Computing','Computer Science',4)")
        con.execute("INSERT OR IGNORE INTO courses(code,title,department,credits) VALUES('CS202','Database Management Systems','Computer Science',3)")


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        with db() as con:
            user = con.execute(
                "SELECT * FROM users WHERE username=? AND password=?",
                (username, password)
            ).fetchone()
        if user:
            session["user"] = user["username"]
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required
def dashboard():
    with db() as con:
        stats = {key: con.execute(query).fetchone()[0] for key, query in {
            "students": "SELECT COUNT(*) FROM students",
            "faculty": "SELECT COUNT(*) FROM faculty",
            "courses": "SELECT COUNT(*) FROM courses",
            "attendance": "SELECT COUNT(*) FROM attendance WHERE status='Present'"
        }.items()}
        recent = con.execute("""SELECT a.date, a.status, s.name student, c.title course
            FROM attendance a JOIN students s ON s.id=a.student_id
            JOIN courses c ON c.id=a.course_id
            ORDER BY a.date DESC, a.id DESC LIMIT 6""").fetchall()
        outstanding = con.execute(
            "SELECT COALESCE(SUM(amount-paid),0) FROM fees"
        ).fetchone()[0]
    return render_template(
        "dashboard.html", stats=stats, recent=recent, outstanding=outstanding
    )


def list_page(table, title, fields, order="id DESC"):
    with db() as con:
        rows = con.execute(
            f"SELECT * FROM {table} ORDER BY {order}"
        ).fetchall()
    return render_template(
        "records.html", title=title, fields=fields, rows=rows, table=table
    )


@app.route("/students")
@login_required
def students():
    return list_page("students", "Students", [
        ("name", "Name"), ("email", "Email"), ("phone", "Phone"),
        ("department", "Department"), ("year", "Year")
    ])


@app.route("/faculty")
@login_required
def faculty():
    return list_page("faculty", "Faculty", [
        ("name", "Name"), ("email", "Email"),
        ("department", "Department"), ("phone", "Phone")
    ])


@app.route("/courses")
@login_required
def courses():
    return list_page("courses", "Courses", [
        ("code", "Code"), ("title", "Course title"),
        ("department", "Department"), ("credits", "Credits")
    ])


@app.route("/add/<table>", methods=["POST"])
@login_required
def add_record(table):
    configs = {
        "students": ["name", "email", "phone", "department", "year"],
        "faculty": ["name", "email", "department", "phone"],
        "courses": ["code", "title", "department", "credits"]
    }
    if table not in configs:
        flash("Invalid section.", "error")
        return redirect(url_for("dashboard"))
    cols = configs[table]
    values = [request.form.get(c, "").strip() for c in cols]
    if any(not value for value in values):
        flash("Please complete all required fields.", "error")
        return redirect(request.referrer or url_for("dashboard"))
    try:
        with db() as con:
            con.execute(
                f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})",
                values
            )
        flash("Record added successfully.", "success")
    except sqlite3.IntegrityError:
        flash("A record with that email or code already exists, or a value is invalid.", "error")
    return redirect(request.referrer or url_for("dashboard"))


@app.route("/delete/<table>/<int:record_id>", methods=["POST"])
@login_required
def delete_record(table, record_id):
    if table not in {"students", "faculty", "courses"}:
        flash("Invalid section.", "error")
    else:
        with db() as con:
            con.execute(f"DELETE FROM {table} WHERE id=?", (record_id,))
        flash("Record deleted.", "success")
    return redirect(request.referrer or url_for("dashboard"))


@app.route("/attendance", methods=["GET", "POST"])
@login_required
def attendance():
    with db() as con:
        if request.method == "POST":
            try:
                con.execute(
                    "INSERT INTO attendance(student_id,course_id,date,status) VALUES(?,?,?,?)",
                    (request.form["student_id"], request.form["course_id"],
                     request.form["date"], request.form["status"])
                )
                flash("Attendance saved.", "success")
            except sqlite3.IntegrityError:
                flash("Attendance already exists for this student, course and date.", "error")
            return redirect(url_for("attendance"))
        students = con.execute(
            "SELECT id,name FROM students ORDER BY name"
        ).fetchall()
        courses = con.execute(
            "SELECT id,code,title FROM courses ORDER BY code"
        ).fetchall()
        rows = con.execute("""SELECT a.*,s.name student,c.code course_code,c.title course
            FROM attendance a JOIN students s ON s.id=a.student_id
            JOIN courses c ON c.id=a.course_id
            ORDER BY a.date DESC,a.id DESC""").fetchall()
    return render_template(
        "attendance.html", students=students, courses=courses, rows=rows
    )


@app.route("/fees", methods=["GET", "POST"])
@login_required
def fees():
    with db() as con:
        if request.method == "POST":
            con.execute(
                "INSERT INTO fees(student_id,amount,paid,due_date,note) VALUES(?,?,?,?,?)",
                (request.form["student_id"], request.form["amount"],
                 request.form.get("paid") or 0, request.form["due_date"],
                 request.form.get("note", ""))
            )
            flash("Fee record added.", "success")
            return redirect(url_for("fees"))
        students = con.execute(
            "SELECT id,name FROM students ORDER BY name"
        ).fetchall()
        rows = con.execute("""SELECT f.*,s.name student
            FROM fees f JOIN students s ON s.id=f.student_id
            ORDER BY f.due_date DESC""").fetchall()
    return render_template("fees.html", students=students, rows=rows)


@app.route("/fees/delete/<int:record_id>", methods=["POST"])
@login_required
def delete_fee(record_id):
    with db() as con:
        con.execute("DELETE FROM fees WHERE id=?", (record_id,))
    flash("Fee record deleted.", "success")
    return redirect(url_for("fees"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
