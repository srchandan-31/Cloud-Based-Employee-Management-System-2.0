import json, os, uuid
from datetime import datetime, date
from functools import wraps
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory, abort
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
UPLOADS = BASE / "uploads" / "resumes"
DATA.mkdir(exist_ok=True)
UPLOADS.mkdir(parents=True, exist_ok=True)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-before-deployment")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {"pdf", "doc", "docx"}

FILES = {
    "users": DATA / "users.json",
    "leaves": DATA / "leaves.json",
    "audit": DATA / "audit_logs.json",
}

def read_data(name):
    path = FILES[name]
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []

def write_data(name, records):
    FILES[name].write_text(json.dumps(records, indent=2), encoding="utf-8")

def audit(action, details=""):
    logs = read_data("audit")
    logs.insert(0, {
        "id": str(uuid.uuid4()),
        "actor": session.get("username", "system"),
        "action": action,
        "details": details,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    write_data("audit", logs[:500])

def current_user():
    if "user_id" not in session:
        return None
    return next((u for u in read_data("users") if u["id"] == session["user_id"]), None)

@app.context_processor
def inject_user():
    return {"current_user": current_user()}

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def role_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = current_user()
            if not user:
                return redirect(url_for("login"))
            if user["role"] not in roles:
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return decorator

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def ensure_seed_data():
    users = read_data("users")
    if not users:
        users = [
            {"id": "admin-001", "name": "System Admin", "username": "admin", "email": "admin@example.com",
             "password": generate_password_hash("Admin@123"), "role": "admin", "department": "IT", "resume": ""},
            {"id": "manager-001", "name": "Demo Manager", "username": "manager", "email": "manager@example.com",
             "password": generate_password_hash("Manager@123"), "role": "manager", "department": "Operations", "resume": ""},
            {"id": "employee-001", "name": "Demo Employee", "username": "employee", "email": "employee@example.com",
             "password": generate_password_hash("Employee@123"), "role": "employee", "department": "Engineering", "resume": ""}
        ]
        write_data("users", users)

ensure_seed_data()

@app.route("/")
def index():
    return redirect(url_for("dashboard") if current_user() else url_for("login"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        username = request.form.get("username", "").strip().lower()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        department = request.form.get("department", "").strip()
        users = read_data("users")
        if not all([name, username, email, password]):
            flash("Please complete all required fields.", "danger")
        elif len(password) < 8:
            flash("Password must contain at least 8 characters.", "danger")
        elif any(u["username"] == username or u["email"] == email for u in users):
            flash("Username or email already exists.", "danger")
        else:
            users.append({"id": str(uuid.uuid4()), "name": name, "username": username, "email": email,
                          "password": generate_password_hash(password), "role": "employee",
                          "department": department, "resume": ""})
            write_data("users", users)
            audit("Employee registered", username)
            flash("Registration successful. Please log in.", "success")
            return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        user = next((u for u in read_data("users") if u["username"] == username), None)
        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            audit("Login", user["role"])
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    audit("Logout")
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    users = read_data("users")
    leaves = read_data("leaves")
    if user["role"] == "admin":
        stats = {"employees": len(users), "pending": sum(x["status"] == "Pending" for x in leaves),
                 "approved": sum(x["status"] == "Approved" for x in leaves)}
    elif user["role"] == "manager":
        stats = {"employees": sum(x["role"] == "employee" for x in users),
                 "pending": sum(x["status"] == "Pending" for x in leaves),
                 "approved": sum(x["status"] == "Approved" for x in leaves)}
    else:
        mine = [x for x in leaves if x["user_id"] == user["id"]]
        stats = {"requests": len(mine), "pending": sum(x["status"] == "Pending" for x in mine),
                 "approved": sum(x["status"] == "Approved" for x in mine)}
    return render_template("dashboard.html", stats=stats, leaves=leaves, users=users)

@app.route("/profile")
@login_required
def profile():
    return render_template("profile.html", user=current_user())

@app.route("/resume", methods=["POST"])
@login_required
def upload_resume():
    file = request.files.get("resume")
    if not file or not file.filename:
        flash("Choose a resume file first.", "warning")
        return redirect(url_for("profile"))
    if not allowed_file(file.filename):
        flash("Only PDF, DOC, and DOCX files are allowed.", "danger")
        return redirect(url_for("profile"))
    user = current_user()
    filename = secure_filename(f'{user["id"]}_{file.filename}')
    file.save(UPLOADS / filename)
    users = read_data("users")
    for u in users:
        if u["id"] == user["id"]:
            u["resume"] = filename
    write_data("users", users)
    audit("Resume uploaded", filename)
    flash("Resume uploaded successfully.", "success")
    return redirect(url_for("profile"))

@app.route("/resume/<path:filename>")
@login_required
def download_resume(filename):
    user = current_user()
    if user["role"] not in ("admin", "manager") and not filename.startswith(user["id"] + "_"):
        abort(403)
    return send_from_directory(UPLOADS, filename, as_attachment=True)

@app.route("/leave", methods=["GET", "POST"])
@login_required
@role_required("employee")
def leave():
    if request.method == "POST":
        start = request.form.get("start_date", "")
        end = request.form.get("end_date", "")
        reason = request.form.get("reason", "").strip()
        try:
            if date.fromisoformat(end) < date.fromisoformat(start):
                raise ValueError()
        except ValueError:
            flash("Please enter valid dates. End date must not be before start date.", "danger")
            return redirect(url_for("leave"))
        leaves = read_data("leaves")
        leaves.append({"id": str(uuid.uuid4()), "user_id": current_user()["id"],
                       "employee": current_user()["name"], "start_date": start, "end_date": end,
                       "reason": reason, "status": "Pending", "reviewed_by": "", "created_at": datetime.now().strftime("%Y-%m-%d %H:%M")})
        write_data("leaves", leaves)
        audit("Leave requested", f"{start} to {end}")
        flash("Leave request submitted.", "success")
        return redirect(url_for("dashboard"))
    return render_template("leave.html")

@app.route("/manager/leaves")
@login_required
@role_required("manager", "admin")
def manage_leaves():
    return render_template("manage_leaves.html", leaves=read_data("leaves"))

@app.route("/manager/leaves/<leave_id>/<decision>", methods=["POST"])
@login_required
@role_required("manager", "admin")
def review_leave(leave_id, decision):
    if decision not in ("approve", "reject"):
        abort(400)
    leaves = read_data("leaves")
    item = next((x for x in leaves if x["id"] == leave_id), None)
    if not item:
        abort(404)
    if item["status"] != "Pending":
        flash("This request has already been reviewed.", "warning")
    else:
        item["status"] = "Approved" if decision == "approve" else "Rejected"
        item["reviewed_by"] = current_user()["name"]
        write_data("leaves", leaves)
        audit("Leave " + item["status"].lower(), item["employee"])
        flash("Leave request " + item["status"].lower() + ".", "success")
    return redirect(url_for("manage_leaves"))

@app.route("/admin/users")
@login_required
@role_required("admin")
def users_admin():
    return render_template("users.html", users=read_data("users"))

@app.route("/admin/users/<user_id>/role", methods=["POST"])
@login_required
@role_required("admin")
def update_role(user_id):
    role = request.form.get("role")
    if role not in ("employee", "manager", "admin"):
        abort(400)
    users = read_data("users")
    target = next((u for u in users if u["id"] == user_id), None)
    if not target:
        abort(404)
    if target["id"] == current_user()["id"] and role != "admin":
        flash("You cannot remove your own admin role.", "danger")
    else:
        target["role"] = role
        write_data("users", users)
        audit("Role updated", f'{target["username"]}: {role}')
        flash("User role updated.", "success")
    return redirect(url_for("users_admin"))

@app.route("/admin/audit")
@login_required
@role_required("admin")
def audit_logs():
    return render_template("audit.html", logs=read_data("audit"))

@app.route("/health")
def health():
    return {"status": "healthy", "application": "Employee Management System 2.0"}

@app.errorhandler(403)
def forbidden(_):
    return render_template("error.html", code=403, message="You do not have permission to access this page."), 403

@app.errorhandler(404)
def not_found(_):
    return render_template("error.html", code=404, message="The requested page was not found."), 404

@app.errorhandler(413)
def too_large(_):
    return "File too large. Maximum upload size is 5 MB.", 413

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "false").lower() == "true")
