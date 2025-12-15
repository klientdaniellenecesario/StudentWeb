from flask import Flask, render_template, request, redirect, session, url_for, flash, jsonify
from db import get_db, init_db
import os
from werkzeug.utils import secure_filename
from datetime import datetime

app = Flask(__name__)
app.secret_key = "secret123"

IMAGE_FOLDER = "static/images"
os.makedirs(IMAGE_FOLDER, exist_ok=True)

@app.route("/")
def index():
    return render_template("index.html", show_login=True)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]
        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO users(email,password) VALUES (?,?)", (email, password))
            conn.commit()
        except Exception as e:
            print("Registration error:", e)
        finally:
            conn.close()
        return redirect("/login")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE email=? AND password=?", (email, password))
        user = cursor.fetchone()
        conn.close()
        if user:
            session["user_id"] = user[0]
            return redirect("/admin/user-management")
        else:
            return "Invalid Login!"
    return render_template("login.html", show_login=False)

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

@app.route("/admin/user-management", methods=["GET", "POST"])
@app.route("/admin/user-management/<int:user_id>", methods=["GET", "POST"])
def admin_user_management(user_id=None):
    if "user_id" not in session:
        return redirect("/login")

    conn = get_db()
    cursor = conn.cursor()
    user_to_edit = None
    if user_id:
        cursor.execute("SELECT * FROM users WHERE id=?", (user_id,))
        user_to_edit = cursor.fetchone()

    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]
        if request.form.get("user_id"):
            uid = request.form["user_id"]
            cursor.execute("UPDATE users SET email=?, password=? WHERE id=?", (email, password, uid))
        else:
            cursor.execute("INSERT INTO users(email,password) VALUES (?,?)", (email, password))
        conn.commit()
        return redirect("/admin/user-management")

    cursor.execute("SELECT * FROM users")
    users = cursor.fetchall()
    conn.close()
    return render_template("user_management.html", users=users, user_to_edit=user_to_edit, show_logout=True)

@app.route("/admin/user-management/delete/<int:user_id>")
def delete_user(user_id):
    if "user_id" not in session:
        return redirect("/login")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM users WHERE id=?", (user_id,))
    conn.commit()
    conn.close()
    return redirect("/admin/user-management")

@app.route("/admin/student-management", methods=["GET", "POST"])
@app.route("/admin/student-management/<int:student_id>", methods=["GET", "POST"])
def admin_student_management(student_id=None):
    if "user_id" not in session:
        return redirect("/login")

    conn = get_db()
    cursor = conn.cursor()

    student_to_edit = None
    if student_id:
        cursor.execute("SELECT * FROM students WHERE id=?", (student_id,))
        student_to_edit = cursor.fetchone()

    if request.method == "POST":
        idno = request.form["idno"]
        lastname = request.form["lastname"]
        firstname = request.form["firstname"]
        course = request.form["course"]
        level = request.form["level"]

        # Handle uploaded photo
        photo_file = request.files.get("photo")
        photo_filename = student_to_edit[6] if student_to_edit else None
        if photo_file and photo_file.filename != "":
            safe_filename = secure_filename(photo_file.filename)
            photo_filename = f"{idno}_{safe_filename}"
            photo_path = os.path.join(IMAGE_FOLDER, photo_filename)
            photo_file.save(photo_path)

        if request.form.get("student_id"):  # Editing
            sid = request.form["student_id"]
            cursor.execute("""
                UPDATE students
                SET idno=?, lastname=?, firstname=?, course=?, level=?, photo=?
                WHERE id=?
            """, (idno, lastname, firstname, course, level, photo_filename, sid))
        else:  # Adding new
            # Check duplicate ID
            cursor.execute("SELECT id FROM students WHERE idno=?", (idno,))
            if cursor.fetchone():
                flash("Error: Student ID already exists!", "error")
                conn.close()
                return redirect(request.url)
            cursor.execute("""
                INSERT INTO students(idno, lastname, firstname, course, level, photo)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (idno, lastname, firstname, course, level, photo_filename))

        conn.commit()
        return redirect("/admin/student-management")

    cursor.execute("SELECT * FROM students")
    students = cursor.fetchall()
    conn.close()

    return render_template(
        "student_management.html",
        students=students,
        student_to_edit=student_to_edit,
        page_title="Python (19877) 8:00 - 10:30 MW"
    )

@app.route("/admin/student-management/delete/<int:student_id>")
def delete_student(student_id):
    if "user_id" not in session:
        return redirect("/login")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM students WHERE id=?", (student_id,))
    conn.commit()
    conn.close()
    return redirect("/admin/student-management")

@app.route("/admin/student-management/add")
def add_student_page():
    if "user_id" not in session:
        return redirect("/login")
    return render_template("student.html", show_logout=True)

@app.route("/admin/attendance")
def admin_attendance():
    if "user_id" not in session:
        return redirect("/login")

    selected_date = request.args.get("date")
    if selected_date:
        session["attendance_date"] = selected_date
    else:
        selected_date = session.get("attendance_date", datetime.now().date().isoformat())

    conn = get_db()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT 
                attendance.id,
                attendance.time_in,
                students.firstname || ' ' || students.lastname AS fullname,
                students.course || ' - ' || students.level AS course_level
            FROM attendance
            JOIN students ON attendance.student_id = students.id
            WHERE attendance.date = ?
            ORDER BY attendance.time_in DESC
        """, (selected_date,))
        records = cursor.fetchall()
    except Exception:
        records = []
    finally:
        conn.close()

    return render_template(
        "attendance.html",
        records=records,
        show_logout=True,
        selected_date=selected_date
    )

@app.route("/qr-result/<string:idno>")
def qr_result(idno):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM students WHERE idno=?", (idno,))
    row = cursor.fetchone()

    student = None
    if row:
        student_id = row[0]
        target_date = session.get("attendance_date", datetime.now().date().isoformat())
        cursor.execute("SELECT time_in FROM attendance WHERE student_id=? AND date=?", (student_id, target_date))
        attendance = cursor.fetchone()

        student = {
            "id": row[0],
            "idno": row[1],
            "lastname": row[2],
            "firstname": row[3],
            "course": row[4],
            "level": row[5],
            "photo": row[6] if row[6] else "default.png",
            "time_in": attendance[0] if attendance else None,
            "status": "Present" if attendance else "Not yet present",
            "date": target_date
        }

    conn.close()
    return render_template("qr_result.html", student=student)

@app.route("/log-attendance/<string:idno>", methods=["POST"])
def log_attendance(idno):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM students WHERE idno=?", (idno,))
    student = cursor.fetchone()
    if not student:
        conn.close()
        return jsonify({"message": "Student not found."}), 404

    target_date = session.get("attendance_date", datetime.now().date().isoformat())
    cursor.execute("SELECT * FROM attendance WHERE student_id=? AND date=?", (student[0], target_date))
    record = cursor.fetchone()

    if record:
        message = f"{student[3]} {student[2]} is already marked present on {target_date}!"
        color = "yellow"
    else:
        time_in = datetime.now().strftime("%H:%M:%S")
        cursor.execute("INSERT INTO attendance(student_id, time_in, date) VALUES (?, ?, ?)",
                       (student[0], time_in, target_date))
        conn.commit()
        message = f"{student[3]} {student[2]} marked present at {time_in} on {target_date}"
        color = "green"

    conn.close()
    return jsonify({"message": message, "color": color, "date": target_date})

@app.route("/get-selected-date")
def get_selected_date():
    if "user_id" not in session:
        return jsonify({"selected_date": None})
    selected_date = session.get("attendance_date", datetime.now().date().isoformat())
    return jsonify({"selected_date": selected_date})

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
