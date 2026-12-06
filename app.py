import os
import hmac
import secrets
import sqlite3
from datetime import date, datetime
from functools import wraps
from pathlib import Path

from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("DATABASE_PATH", str(BASE_DIR / "sam_study.db")))
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY")
if not app.secret_key:
    if os.environ.get("RENDER"):
        raise RuntimeError("SECRET_KEY must be set in the Render environment.")
    app.secret_key = "local-development-only-change-this-secret"
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=bool(os.environ.get("RENDER")),
    PERMANENT_SESSION_LIFETIME=60 * 60 * 8,
)
USERNAME = os.environ.get("APP_USERNAME", "student")
PASSWORD = os.environ.get("APP_PASSWORD")


DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()

from database import connect_database


def get_db():
    return connect_database(DATABASE_URL, DB_PATH)


def csrf_token():
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def protect_posts():
    if request.method == "POST":
        if request.path == "/api/school-diary/import":
            return None
        supplied = request.headers.get("X-CSRF-Token", "") or request.form.get("_csrf_token", "")
        expected = session.get("_csrf_token", "")
        if not supplied or not expected or not hmac.compare_digest(supplied, expected):
            return "Invalid or expired form token. Refresh the page and try again.", 400


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if not PASSWORD:
            return "The app administrator has not configured APP_PASSWORD yet.", 503
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        if hmac.compare_digest(username, USERNAME) and hmac.compare_digest(password, PASSWORD):
            session.clear()
            session["logged_in"] = True
            session.permanent = True
            flash("Welcome back!", "success")
            destination = request.args.get("next", "")
            return redirect(destination if destination.startswith("/") and not destination.startswith("//") else url_for("dashboard"))
        flash("Incorrect username or password.", "error")
    return render_template("login.html")


@app.post("/logout")
@login_required
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


def init_db():
    with get_db() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS subjects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                color TEXT NOT NULL DEFAULT '#6478f5'
            );
            CREATE TABLE IF NOT EXISTS homework (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                subject_id INTEGER,
                due_date TEXT,
                priority TEXT NOT NULL DEFAULT 'Normal',
                completed INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY(subject_id) REFERENCES subjects(id) ON DELETE SET NULL
            );
            CREATE TABLE IF NOT EXISTS study_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                subject_id INTEGER,
                session_date TEXT NOT NULL,
                start_time TEXT NOT NULL,
                duration INTEGER NOT NULL DEFAULT 30,
                FOREIGN KEY(subject_id) REFERENCES subjects(id) ON DELETE SET NULL
            );
            CREATE TABLE IF NOT EXISTS school_diary_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                diary_date TEXT NOT NULL,
                subject TEXT NOT NULL,
                description TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'MyClassBoard',
                source_entry_id TEXT,
                synced_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_school_diary_date
                ON school_diary_entries(diary_date);
            CREATE TABLE IF NOT EXISTS school_diary_syncs (
                diary_date TEXT NOT NULL,
                subject TEXT NOT NULL,
                synced_at TEXT NOT NULL,
                entry_count INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (diary_date, subject)
            );
            CREATE TABLE IF NOT EXISTS school_diary_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                diary_date TEXT NOT NULL,
                subject TEXT NOT NULL,
                description TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'MyClassBoard',
                source_entry_id TEXT,
                synced_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_school_diary_date
                ON school_diary_entries(diary_date);
        """)
        if db.execute("SELECT COUNT(*) AS row_count FROM subjects").fetchone()["row_count"] == 0:
            db.executemany(
                "INSERT INTO subjects(name, color) VALUES (?, ?)",
                [
                    ("Mathematics", "#6c7cf5"), ("Science", "#18a985"),
                    ("English", "#e5a33b"), ("Social Science", "#e47777"),
                    ("Hindi", "#a477dc"), ("Marathi", "#3c9fc2"),
                    ("French", "#dc78a8"),
                ],
            )


def migrate_existing_sqlite_data():
    """Best-effort one-time copy of the old SQLite database into PostgreSQL."""
    if not DATABASE_URL or not DB_PATH.exists():
        return

    source = sqlite3.connect(DB_PATH)
    source.row_factory = sqlite3.Row
    stat = DB_PATH.stat()
    migration_key = "sqlite-import-" + str(stat.st_size) + "-" + str(stat.st_mtime_ns)
    tables = [
        ("subjects", ["id"]),
        ("homework", ["id"]),
        ("study_sessions", ["id"]),
        ("school_diary_entries", ["id"]),
        ("school_diary_syncs", ["diary_date", "subject"]),
        ("notes", ["id"]),
        ("ai_settings", ["id"]),
        ("ai_messages", ["id"]),
        ("ai_usage", ["usage_date"]),
        ("flashcards", ["id"]),
        ("quizzes", ["id"]),
        ("quiz_attempts", ["id"]),
    ]
    serial_tables = [
        "subjects", "homework", "study_sessions", "school_diary_entries",
        "notes", "ai_messages", "flashcards", "quizzes",
    ]
    try:
        available = {
            row["name"] for row in source.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        with get_db() as target:
            target.execute(
                "CREATE TABLE IF NOT EXISTS sam_migrations "
                "(migration_key TEXT PRIMARY KEY, completed_at TEXT NOT NULL)"
            )
            completed = target.execute(
                "SELECT migration_key FROM sam_migrations WHERE migration_key = ?",
                (migration_key,),
            ).fetchone()
            if completed:
                return

            copied = 0
            for table, conflict_columns in tables:
                if table not in available:
                    continue
                rows = source.execute("SELECT * FROM " + table).fetchall()
                if not rows:
                    continue
                columns = [item[1] for item in source.execute("PRAGMA table_info(" + table + ")")]
                column_sql = ", ".join(columns)
                placeholders = ", ".join(["?"] * len(columns))
                conflicts = ", ".join(conflict_columns)
                updates = [col for col in columns if col not in conflict_columns]
                if updates:
                    action = "DO UPDATE SET " + ", ".join(
                        col + " = EXCLUDED." + col for col in updates
                    )
                else:
                    action = "DO NOTHING"
                statement = (
                    "INSERT INTO " + table + " (" + column_sql + ") VALUES (" + placeholders + ") "
                    "ON CONFLICT (" + conflicts + ") " + action
                )
                for row in rows:
                    target.execute(statement, tuple(row[col] for col in columns))
                    copied += 1

            for table in serial_tables:
                target.execute(
                    "SELECT setval(pg_get_serial_sequence('" + table + "', 'id'), "
                    "COALESCE(MAX(id), 1), COUNT(*) > 0) FROM " + table
                )
            target.execute(
                "INSERT INTO sam_migrations(migration_key, completed_at) VALUES (?, ?)",
                (migration_key, datetime.now().isoformat(timespec="seconds")),
            )
        app.logger.info("Copied %s rows from the previous SQLite database into PostgreSQL.", copied)
    finally:
        source.close()


@app.route("/")
@login_required
def dashboard():
    today = date.today().isoformat()
    requested_date = request.args.get("diary_date", today)
    try:
        selected_diary_date = datetime.strptime(requested_date, "%Y-%m-%d").date().isoformat()
    except ValueError:
        selected_diary_date = today

    with get_db() as db:
        subjects = db.execute("SELECT * FROM subjects ORDER BY name").fetchall()
        school_diary_entries = db.execute(
            "SELECT * FROM school_diary_entries WHERE diary_date = ? ORDER BY subject, id",
            (selected_diary_date,)
        ).fetchall()
        school_diary_sync = db.execute(
            "SELECT * FROM school_diary_syncs WHERE diary_date = ? ORDER BY synced_at DESC LIMIT 1",
            (selected_diary_date,)
        ).fetchone()
        homework = db.execute("""
            SELECT homework.*, subjects.name AS subject_name, subjects.color AS subject_color
            FROM homework LEFT JOIN subjects ON subjects.id = homework.subject_id
            ORDER BY completed ASC,
                     CASE WHEN due_date IS NULL OR due_date = '' THEN 1 ELSE 0 END,
                     due_date ASC,
                     CASE priority WHEN 'High' THEN 1 WHEN 'Normal' THEN 2 ELSE 3 END,
                     id DESC
        """).fetchall()
        sessions = db.execute("""
            SELECT study_sessions.*, subjects.name AS subject_name, subjects.color AS subject_color
            FROM study_sessions LEFT JOIN subjects ON subjects.id = study_sessions.subject_id
            WHERE session_date = ? ORDER BY start_time ASC
        """, (today,)).fetchall()
        total = db.execute("SELECT COUNT(*) AS row_count FROM homework").fetchone()["row_count"]
        done = db.execute("SELECT COUNT(*) AS row_count FROM homework WHERE completed = 1").fetchone()["row_count"]
        pending = db.execute("SELECT COUNT(*) AS row_count FROM homework WHERE completed = 0").fetchone()["row_count"]
    progress = round((done / total) * 100) if total else 0
    return render_template(
        "dashboard.html", subjects=subjects, homework=homework,
        sessions=sessions, total=total, done=done, pending=pending,
        progress=progress, today=today,
        today_label=date.today().strftime("%A, %d %B %Y"),
        selected_diary_date=selected_diary_date,
        selected_diary_date_label=datetime.strptime(selected_diary_date, "%Y-%m-%d").strftime("%A, %d %B %Y"),
        school_diary_entries=school_diary_entries,
        school_sync_connected=bool(os.environ.get("SCHOOL_SYNC_TOKEN")),
        school_diary_sync=school_diary_sync
    )


@app.post("/homework/add")
@login_required
def add_homework():
    title = request.form.get("title", "").strip()
    subject_id = request.form.get("subject_id") or None
    due_date = request.form.get("due_date") or None
    priority = request.form.get("priority", "Normal")
    if not title:
        flash("Please enter a homework title.", "error")
        return redirect(url_for("dashboard"))
    if priority not in ("Low", "Normal", "High"):
        priority = "Normal"
    with get_db() as db:
        db.execute(
            "INSERT INTO homework(title, subject_id, due_date, priority, created_at) VALUES (?, ?, ?, ?, ?)",
            (title, subject_id, due_date, priority, datetime.now().isoformat(timespec="seconds"))
        )
    flash("Homework added!", "success")
    return redirect(url_for("dashboard"))


@app.post("/homework/<int:item_id>/toggle")
@login_required
def toggle_homework(item_id):
    with get_db() as db:
        db.execute("UPDATE homework SET completed = CASE completed WHEN 0 THEN 1 ELSE 0 END WHERE id = ?", (item_id,))
    return redirect(url_for("dashboard"))


@app.post("/homework/<int:item_id>/delete")
@login_required
def delete_homework(item_id):
    with get_db() as db:
        db.execute("DELETE FROM homework WHERE id = ?", (item_id,))
    flash("Homework deleted.", "success")
    return redirect(url_for("dashboard"))


@app.post("/planner/add")
@login_required
def add_session():
    title = request.form.get("title", "").strip()
    subject_id = request.form.get("subject_id") or None
    session_date = request.form.get("session_date") or date.today().isoformat()
    start_time = request.form.get("start_time") or "17:00"
    try:
        duration = int(request.form.get("duration", "30"))
        if duration < 5 or duration > 240:
            raise ValueError
    except ValueError:
        flash("Study duration must be between 5 and 240 minutes.", "error")
        return redirect(url_for("dashboard"))
    if not title:
        flash("Please enter a study session title.", "error")
        return redirect(url_for("dashboard"))
    with get_db() as db:
        db.execute(
            "INSERT INTO study_sessions(title, subject_id, session_date, start_time, duration) VALUES (?, ?, ?, ?, ?)",
            (title, subject_id, session_date, start_time, duration)
        )
    flash("Study session added!", "success")
    return redirect(url_for("dashboard"))


@app.post("/planner/<int:session_id>/delete")
@login_required
def delete_session(session_id):
    with get_db() as db:
        db.execute("DELETE FROM study_sessions WHERE id = ?", (session_id,))
    flash("Study session deleted.", "success")
    return redirect(url_for("dashboard"))




@app.route("/sync-setup")
@login_required
def sync_setup():
    sync_token = os.environ.get("SCHOOL_SYNC_TOKEN", "")
    return render_template("sync_setup.html", sync_token=sync_token)


@app.post("/api/school-diary/import")
def import_school_diary():
    expected_token = os.environ.get("SCHOOL_SYNC_TOKEN", "")
    auth_header = request.headers.get("Authorization", "")
    supplied_token = auth_header[7:] if auth_header.startswith("Bearer ") else ""
    if not expected_token or not supplied_token or not hmac.compare_digest(supplied_token, expected_token):
        return jsonify({"ok": False, "error": "Not authorised"}), 401

    payload = request.get_json(silent=True) or {}
    diary_date = str(payload.get("diary_date", "")).strip()
    subject = str(payload.get("subject", "")).strip()[:80]
    entries = payload.get("entries", [])
    confirmed_empty = payload.get("confirmed_empty") is True
    try:
        datetime.strptime(diary_date, "%Y-%m-%d")
    except ValueError:
        return jsonify({"ok": False, "error": "Invalid diary date"}), 400
    if not subject or not isinstance(entries, list) or len(entries) > 100:
        return jsonify({"ok": False, "error": "Invalid subject or entry list"}), 400
    if not entries and not confirmed_empty:
        return jsonify({"ok": False, "error": "No diary rows were detected; nothing was changed"}), 400

    cleaned = []
    seen = set()
    for item in entries:
        if not isinstance(item, dict):
            continue
        description = str(item.get("description", "")).strip()[:4000]
        source_entry_id = str(item.get("source_entry_id", "")).strip()[:120] or None
        if description and description not in seen:
            cleaned.append((description, source_entry_id))
            seen.add(description)

    now = datetime.now().isoformat(timespec="seconds")
    with get_db() as db:
        # Replace only the selected date + subject, so old edited diary text won't linger.
        db.execute(
            "DELETE FROM school_diary_entries WHERE diary_date = ? AND subject = ?",
            (diary_date, subject)
        )
        for description, source_entry_id in cleaned:
            db.execute(
                """INSERT INTO school_diary_entries
                   (diary_date, subject, description, source, source_entry_id, synced_at)
                   VALUES (?, ?, ?, 'MyClassBoard', ?, ?)""",
                (diary_date, subject, description, source_entry_id, now)
            )
        db.execute(
            """INSERT INTO school_diary_syncs(diary_date, subject, synced_at, entry_count)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(diary_date, subject) DO UPDATE SET
                 synced_at=excluded.synced_at, entry_count=excluded.entry_count""",
            (diary_date, subject, now, len(cleaned))
        )
    return jsonify({
        "ok": True,
        "diary_date": diary_date,
        "subject": subject,
        "synced": len(cleaned),
        "message": "No diary entries found for this date and subject." if not cleaned else "Diary entries synced."
    })


@app.route("/health")
def health():
    return {"status": "ok", "app": "SAM-STUDY", "version": "2.1", "database": "postgres" if DATABASE_URL else "sqlite"}


from study_features import register_study_features, init_study_db
register_study_features(app, get_db, login_required)
init_db()
init_study_db(get_db)
migrate_existing_sqlite_data()

if __name__ == "__main__":
    app.run(debug=False)
