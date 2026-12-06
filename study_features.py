import os
import json
import re
import hmac
import base64
import hashlib
from datetime import date, datetime
from functools import wraps

from flask import flash, jsonify, redirect, render_template, request, url_for
from groq import Groq
from cryptography.fernet import Fernet, InvalidToken

DEFAULT_MODEL = "openai/gpt-oss-20b"
MODELS = [
    ("openai/gpt-oss-20b", "GPT OSS 20B · balanced"),
    ("openai/gpt-oss-120b", "GPT OSS 120B · advanced"),
    ("llama-3.3-70b-versatile", "Llama 3.3 70B · versatile"),
    ("llama-3.1-8b-instant", "Llama 3.1 8B · fast"),
]


def init_study_db(get_db):
    with get_db() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                chapter TEXT NOT NULL DEFAULT '',
                subject_id INTEGER,
                content TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'Manual',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_notes_updated ON notes(updated_at);
            CREATE TABLE IF NOT EXISTS ai_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                model TEXT NOT NULL,
                encrypted_api_key TEXT,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS ai_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL CHECK(role IN ('user','assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS ai_usage (
                usage_date TEXT PRIMARY KEY,
                request_count INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS flashcards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_id INTEGER,
                front TEXT NOT NULL,
                back TEXT NOT NULL,
                mastered INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS quizzes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                subject_id INTEGER,
                questions_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS quiz_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quiz_id INTEGER NOT NULL,
                score INTEGER NOT NULL,
                total INTEGER NOT NULL,
                attempted_at TEXT NOT NULL
            );
        """)
        db.execute(
            "INSERT OR IGNORE INTO ai_settings(id, model, encrypted_api_key, updated_at) VALUES (1, ?, NULL, ?)",
            (DEFAULT_MODEL, datetime.now().isoformat(timespec="seconds")),
        )


def register_study_features(app, get_db, login_required):
    def fernet_box():
        secret = app.secret_key.encode("utf-8")
        derived = hashlib.sha256(b"SAM-STUDY-AI-KEY-v1:" + secret).digest()
        return Fernet(base64.urlsafe_b64encode(derived))

    def saved_key():
        with get_db() as db:
            row = db.execute("SELECT encrypted_api_key FROM ai_settings WHERE id=1").fetchone()
        if not row or not row["encrypted_api_key"]:
            return ""
        try:
            return fernet_box().decrypt(row["encrypted_api_key"].encode("utf-8")).decode("utf-8")
        except (InvalidToken, ValueError):
            return ""

    def ai_config():
        env_key = os.environ.get("GROQ_API_KEY", "").strip()
        with get_db() as db:
            row = db.execute("SELECT model FROM ai_settings WHERE id=1").fetchone()
        model = row["model"] if row and row["model"] in [m[0] for m in MODELS] else DEFAULT_MODEL
        key = env_key or saved_key()
        source = "Render environment" if env_key else ("Encrypted app settings" if key else "Not configured")
        return key, model, source

    @app.context_processor
    def inject_learning_stats():
        key, model, source = ai_config()
        with get_db() as db:
            note_count = db.execute("SELECT COUNT(*) AS row_count FROM notes").fetchone()["row_count"]
            flashcard_count = db.execute("SELECT COUNT(*) AS row_count FROM flashcards").fetchone()["row_count"]
            quiz_count = db.execute("SELECT COUNT(*) AS row_count FROM quizzes").fetchone()["row_count"]
        return {
            "note_count": note_count,
            "flashcard_count": flashcard_count,
            "quiz_count": quiz_count,
            "ai_ready": bool(key),
            "ai_model": model,
            "ai_source": source,
            "database_persistent": bool(os.environ.get("DATABASE_URL", "").strip()),
        }

    def ask_ai(messages, max_tokens=1800):
        key, model, _ = ai_config()
        if not key:
            raise ValueError("Add your Groq API key in AI Settings before using the AI tools.")
        today = date.today().isoformat()
        with get_db() as db:
            row = db.execute("SELECT request_count FROM ai_usage WHERE usage_date=?", (today,)).fetchone()
            count = row["request_count"] if row else 0
            if count >= 40:
                raise ValueError("Today's AI limit (40 requests) has been reached. Try again tomorrow.")
            db.execute(
                "INSERT INTO ai_usage(usage_date, request_count) VALUES (?, 1) "
                "ON CONFLICT(usage_date) DO UPDATE SET request_count=request_count+1",
                (today,),
            )
        client = Groq(api_key=key)
        response = client.chat.completions.create(
            model=model, messages=messages, temperature=0.35,
            max_completion_tokens=max_tokens,
        )
        answer = response.choices[0].message.content or ""
        if not answer.strip():
            raise ValueError("The AI returned an empty response. Please try again.")
        return answer.strip()

    @app.route("/notes")
    @login_required
    def notes():
        query = request.args.get("q", "").strip()[:100]
        subject_id = request.args.get("subject_id", "").strip()
        with get_db() as db:
            subjects = db.execute("SELECT * FROM subjects ORDER BY name").fetchall()
            sql = """
                SELECT notes.*, subjects.name AS subject_name, subjects.color AS subject_color
                FROM notes LEFT JOIN subjects ON subjects.id=notes.subject_id WHERE 1=1
            """
            params = []
            if query:
                sql += " AND (notes.title LIKE ? OR notes.chapter LIKE ? OR notes.content LIKE ?)"
                params.extend([f"%{query}%"] * 3)
            if subject_id.isdigit():
                sql += " AND notes.subject_id=?"
                params.append(int(subject_id))
            sql += " ORDER BY notes.updated_at DESC"
            rows = db.execute(sql, params).fetchall()
        return render_template("notes.html", notes=rows, subjects=subjects, query=query, selected_subject=subject_id)

    @app.post("/notes/add")
    @login_required
    def add_note():
        title = request.form.get("title", "").strip()[:140]
        chapter = request.form.get("chapter", "").strip()[:140]
        content = request.form.get("content", "").strip()[:30000]
        subject_id = request.form.get("subject_id") or None
        if not title or not content:
            flash("A note needs a title and some content.", "error")
            return redirect(url_for("notes"))
        now = datetime.now().isoformat(timespec="seconds")
        with get_db() as db:
            db.execute(
                "INSERT INTO notes(title,chapter,subject_id,content,source,created_at,updated_at) VALUES (?,?,?,?,?,?,?)",
                (title, chapter, subject_id, content, "Manual", now, now),
            )
        flash("Note saved to your library.", "success")
        return redirect(url_for("notes"))

    @app.post("/notes/<int:note_id>/edit")
    @login_required
    def edit_note(note_id):
        title = request.form.get("title", "").strip()[:140]
        chapter = request.form.get("chapter", "").strip()[:140]
        content = request.form.get("content", "").strip()[:30000]
        subject_id = request.form.get("subject_id") or None
        if not title or not content:
            flash("A note needs a title and some content.", "error")
            return redirect(url_for("notes"))
        with get_db() as db:
            db.execute(
                "UPDATE notes SET title=?,chapter=?,subject_id=?,content=?,updated_at=? WHERE id=?",
                (title, chapter, subject_id, content, datetime.now().isoformat(timespec="seconds"), note_id),
            )
        flash("Note updated.", "success")
        return redirect(url_for("notes"))

    @app.post("/notes/<int:note_id>/delete")
    @login_required
    def delete_note(note_id):
        with get_db() as db:
            db.execute("DELETE FROM notes WHERE id=?", (note_id,))
        flash("Note deleted.", "success")
        return redirect(url_for("notes"))

    @app.route("/mentor")
    @login_required
    def mentor():
        with get_db() as db:
            rows = db.execute("SELECT * FROM ai_messages ORDER BY id DESC LIMIT 40").fetchall()
        key, model, source = ai_config()
        return render_template("mentor.html", messages=list(reversed(rows)), ai_ready=bool(key), ai_model=model, ai_source=source)

    @app.post("/api/mentor/chat")
    @login_required
    def mentor_chat():
        payload = request.get_json(silent=True) or {}
        message = str(payload.get("message", "")).strip()
        if not message or len(message) > 3000:
            return jsonify({"ok": False, "error": "Write a message of 1–3000 characters."}), 400
        with get_db() as db:
            history = db.execute("SELECT role,content FROM ai_messages ORDER BY id DESC LIMIT 12").fetchall()
        prompt = [{
            "role": "system",
            "content": (
                "You are SAM, a kind, patient and accurate study mentor for a school student. "
                "Use age-appropriate language and clear steps. Teach reasoning, ask a small "
                "check-for-understanding question when useful, and do not shame mistakes. "
                "When school material is supplied, prioritise that material and say when it "
                "does not contain an answer. For maths, show working. Keep the first answer focused."
            ),
        }]
        prompt.extend({"role": row["role"], "content": row["content"]} for row in reversed(history))
        prompt.append({"role": "user", "content": message})
        try:
            answer = ask_ai(prompt, 1600)
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        except Exception:
            app.logger.exception("AI mentor request failed")
            return jsonify({"ok": False, "error": "AI service unavailable. Check your API key and model in AI Settings."}), 502
        now = datetime.now().isoformat(timespec="seconds")
        with get_db() as db:
            db.execute("INSERT INTO ai_messages(role,content,created_at) VALUES ('user',?,?)", (message, now))
            db.execute("INSERT INTO ai_messages(role,content,created_at) VALUES ('assistant',?,?)", (answer, now))
        return jsonify({"ok": True, "answer": answer})

    @app.post("/mentor/clear")
    @login_required
    def clear_mentor():
        with get_db() as db:
            db.execute("DELETE FROM ai_messages")
        flash("Mentor chat cleared.", "success")
        return redirect(url_for("mentor"))

    @app.route("/settings/ai", methods=["GET", "POST"])
    @login_required
    def ai_settings():
        if request.method == "POST":
            model = request.form.get("model", DEFAULT_MODEL)
            if model not in [m[0] for m in MODELS]:
                model = DEFAULT_MODEL
            new_key = request.form.get("api_key", "").strip()
            remove_key = request.form.get("remove_key") == "yes"
            env_key = os.environ.get("GROQ_API_KEY", "").strip()
            with get_db() as db:
                row = db.execute("SELECT encrypted_api_key FROM ai_settings WHERE id=1").fetchone()
                encrypted = row["encrypted_api_key"] if row else None
                if not env_key:
                    if remove_key:
                        encrypted = None
                    elif new_key:
                        if not new_key.startswith("gsk_") or len(new_key) < 20:
                            flash("That does not look like a Groq API key. Check it and try again.", "error")
                            return redirect(url_for("ai_settings"))
                        encrypted = fernet_box().encrypt(new_key.encode("utf-8")).decode("utf-8")
                db.execute(
                    "UPDATE ai_settings SET model=?,encrypted_api_key=?,updated_at=? WHERE id=1",
                    (model, encrypted, datetime.now().isoformat(timespec="seconds")),
                )
            flash("AI settings saved. Your key is encrypted before it is stored.", "success")
            return redirect(url_for("ai_settings"))
        key, model, source = ai_config()
        with get_db() as db:
            usage = db.execute("SELECT request_count FROM ai_usage WHERE usage_date=?", (date.today().isoformat(),)).fetchone()
        return render_template(
            "ai_settings.html", ai_ready=bool(key), ai_model=model, ai_source=source,
            ai_models=MODELS, usage=usage["request_count"] if usage else 0,
            env_managed=bool(os.environ.get("GROQ_API_KEY")), stored_key=bool(saved_key()),
        )

    @app.route("/studio")
    @login_required
    def study_studio():
        with get_db() as db:
            subjects = db.execute("SELECT * FROM subjects ORDER BY name").fetchall()
        return render_template("studio.html", subjects=subjects, ai_ready=bool(ai_config()[0]), ai_model=ai_config()[1])

    @app.post("/studio/make-notes")
    @login_required
    def studio_make_notes():
        topic = request.form.get("topic", "").strip()[:400]
        source_text = request.form.get("source_text", "").strip()[:12000]
        subject_id = request.form.get("subject_id") or None
        grade = request.form.get("grade", "Grade 7")
        if not topic and not source_text:
            flash("Enter a topic or paste study material first.", "error")
            return redirect(url_for("study_studio"))
        task = (
            "Create clear, well-organised study notes for " + grade + ". Use a title, short sections, "
            "definitions, examples, important points and a quick recap. Do not invent facts from supplied "
            "source text; mark anything that needs verification. Use simple language for revision.\n"
            "TOPIC: " + (topic or "Notes from supplied material") + "\nSOURCE MATERIAL:\n" +
            (source_text or "(No source supplied; use general school-level knowledge.)")
        )
        try:
            content = ask_ai([
                {"role": "system", "content": "You are an expert school-note maker. Return clean Markdown only."},
                {"role": "user", "content": task},
            ], 2600)
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("ai_settings"))
        except Exception:
            app.logger.exception("AI note generation failed")
            flash("The AI could not generate notes. Check AI Settings and try again.", "error")
            return redirect(url_for("study_studio"))
        now = datetime.now().isoformat(timespec="seconds")
        with get_db() as db:
            db.execute(
                "INSERT INTO notes(title,chapter,subject_id,content,source,created_at,updated_at) VALUES (?,?,?,?,?,?,?)",
                ((topic or "Study notes")[:140], grade, subject_id, content, "AI Study Studio", now, now),
            )
        flash("AI notes created and saved in Notes Library.", "success")
        return redirect(url_for("notes"))

    @app.post("/studio/make-quiz")
    @login_required
    def studio_make_quiz():
        topic = request.form.get("topic", "").strip()[:300]
        subject_id = request.form.get("subject_id") or None
        grade = request.form.get("grade", "Grade 7")
        try:
            count = int(request.form.get("count", "5"))
            if count not in (5, 10):
                raise ValueError
        except ValueError:
            flash("Choose either 5 or 10 questions.", "error")
            return redirect(url_for("study_studio"))
        if not topic:
            flash("Enter a quiz topic first.", "error")
            return redirect(url_for("study_studio"))
        prompt = (
            "Create exactly " + str(count) + " school-level multiple choice questions for " + grade +
            " about: " + topic + ". Return one valid JSON object only, with keys title and questions. "
            "Each question needs question (string), options (array of exactly four strings), "
            "correct_index (integer 0 to 3), and explanation (string). One unambiguous correct answer."
        )
        try:
            raw = ask_ai([
                {"role": "system", "content": "You create accurate school quizzes. Return valid JSON only, no Markdown fences."},
                {"role": "user", "content": prompt},
            ], 3000)
            fence = chr(96) * 3
            clean = raw.strip()
            if clean.startswith(fence):
                clean = clean.split("\n", 1)[-1]
                clean = clean.rsplit(fence, 1)[0].strip()
            data = json.loads(clean)
            questions = data.get("questions", [])
            if not isinstance(questions, list) or len(questions) != count:
                raise ValueError("The AI did not return the requested number of questions. Try again.")
            valid = []
            for item in questions:
                options = item.get("options") if isinstance(item, dict) else None
                index = item.get("correct_index") if isinstance(item, dict) else None
                if not isinstance(item.get("question"), str) or not isinstance(options, list) or len(options) != 4 or not isinstance(index, int) or index not in range(4):
                    raise ValueError("The AI returned an invalid quiz format. Try again.")
                valid.append({
                    "question": item["question"][:600],
                    "options": [str(x)[:300] for x in options],
                    "correct_index": index,
                    "explanation": str(item.get("explanation", ""))[:1000],
                })
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("study_studio"))
        except Exception:
            app.logger.exception("AI quiz generation failed")
            flash("The AI could not create that quiz. Check AI Settings and try again.", "error")
            return redirect(url_for("study_studio"))
        title = str(data.get("title") or topic)[:160]
        with get_db() as db:
            cur = db.execute(
                "INSERT INTO quizzes(title,subject_id,questions_json,created_at) VALUES (?,?,?,?) RETURNING id",
                (title, subject_id, json.dumps(valid), datetime.now().isoformat(timespec="seconds")),
            )
            quiz_id = cur.fetchone()["id"]
        flash("Quiz generated and saved to Quiz Lab.", "success")
        return redirect(url_for("take_quiz", quiz_id=quiz_id))

    @app.route("/quizzes")
    @login_required
    def quizzes():
        with get_db() as db:
            rows = db.execute("""
                SELECT quizzes.*, subjects.name AS subject_name,
                       (SELECT MAX(score * 100.0 / total) FROM quiz_attempts WHERE quiz_id=quizzes.id) AS best_percent
                FROM quizzes LEFT JOIN subjects ON subjects.id=quizzes.subject_id
                ORDER BY quizzes.created_at DESC
            """).fetchall()
        return render_template("quizzes.html", quizzes=rows)

    @app.route("/quiz/<int:quiz_id>", methods=["GET", "POST"])
    @login_required
    def take_quiz(quiz_id):
        with get_db() as db:
            quiz = db.execute("SELECT * FROM quizzes WHERE id=?", (quiz_id,)).fetchone()
        if not quiz:
            flash("Quiz not found.", "error")
            return redirect(url_for("quizzes"))
        questions = json.loads(quiz["questions_json"])
        result = None
        if request.method == "POST":
            score = 0
            for i, question in enumerate(questions):
                try:
                    selected = int(request.form.get("q" + str(i), "-1"))
                except ValueError:
                    selected = -1
                question["selected"] = selected
                question["correct"] = selected == question["correct_index"]
                if question["correct"]:
                    score += 1
            result = {"score": score, "total": len(questions), "percent": round(score * 100 / len(questions))}
            with get_db() as db:
                db.execute(
                    "INSERT INTO quiz_attempts(quiz_id,score,total,attempted_at) VALUES (?,?,?,?)",
                    (quiz_id, score, len(questions), datetime.now().isoformat(timespec="seconds")),
                )
        display_questions = [{
            "question": q["question"], "options": q["options"],
            **({"selected": q.get("selected"), "correct": q.get("correct"),
                "correct_index": q["correct_index"], "explanation": q.get("explanation", "")} if result else {}),
        } for q in questions]
        return render_template("quiz_take.html", quiz=quiz, questions=display_questions, result=result)

    @app.route("/flashcards")
    @login_required
    def flashcards():
        with get_db() as db:
            subjects = db.execute("SELECT * FROM subjects ORDER BY name").fetchall()
            cards = db.execute("""
                SELECT flashcards.*, subjects.name AS subject_name, subjects.color AS subject_color
                FROM flashcards LEFT JOIN subjects ON subjects.id=flashcards.subject_id
                ORDER BY mastered ASC, created_at DESC
            """).fetchall()
            totals = db.execute("SELECT COUNT(*) AS total, SUM(mastered) AS mastered FROM flashcards").fetchone()
        return render_template("flashcards.html", subjects=subjects, cards=cards, total=totals["total"] or 0, mastered=totals["mastered"] or 0)

    @app.post("/flashcards/add")
    @login_required
    def add_flashcard():
        front = request.form.get("front", "").strip()[:1200]
        back = request.form.get("back", "").strip()[:2000]
        subject_id = request.form.get("subject_id") or None
        if not front or not back:
            flash("Both sides of a flashcard are required.", "error")
            return redirect(url_for("flashcards"))
        with get_db() as db:
            db.execute("INSERT INTO flashcards(subject_id,front,back,created_at) VALUES (?,?,?,?)",
                       (subject_id, front, back, datetime.now().isoformat(timespec="seconds")))
        flash("Flashcard added.", "success")
        return redirect(url_for("flashcards"))

    @app.post("/flashcards/<int:card_id>/mastered")
    @login_required
    def toggle_flashcard(card_id):
        with get_db() as db:
            db.execute("UPDATE flashcards SET mastered=CASE mastered WHEN 0 THEN 1 ELSE 0 END WHERE id=?", (card_id,))
        return redirect(url_for("flashcards"))

    @app.post("/flashcards/<int:card_id>/delete")
    @login_required
    def delete_flashcard(card_id):
        with get_db() as db:
            db.execute("DELETE FROM flashcards WHERE id=?", (card_id,))
        return redirect(url_for("flashcards"))
