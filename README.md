# SAM-STUDY v2.0 — Personal Learning Workspace

A private Grade 7 learning platform built with Flask, HTML and CSS. SQLite is used for local development; PostgreSQL can be connected for durable hosted storage.

## Features
- Grade 7 subjects
- Add, complete and delete homework
- Homework due dates and priority
- Add and delete study sessions
- Dashboard stats and completion percentage
- Single-user sign-in, secure session cookies on Render, and CSRF protection for all forms

The AI Mentor and AI Study Studio use Groq's API. Configure a private Groq key before making AI requests.

## Run locally on Windows

1. Install Python 3.10 or newer from https://www.python.org/downloads/ and select **Add Python to PATH**.
2. Open the project folder, type `cmd` in File Explorer's address bar and press Enter.
3. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .venv\\Scripts\\activate
   ```

4. Install packages:

   ```powershell
   py -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

5. Copy `.env.example` to `.env`. Set a long random `SECRET_KEY` and choose a private `APP_PASSWORD`. The default username is `student`; you can change it with `APP_USERNAME`.
6. Start the app:

   ```powershell
   py app.py
   ```

7. Open http://127.0.0.1:5000 and sign in.

Keep the terminal open while using the app. Press `Ctrl+C` to stop it. The local SQLite file is `sam_study.db` in the project folder; back it up to preserve local data.

## Deploy on GitHub + Render

The repository is https://github.com/chakrabortysambit39-code/SAM-STUDY.

The dashboard includes a date selector and a separate MyClassBoard Diary panel. A parent-assisted Chrome helper can send only the currently visible Diary date and subject rows to SAM-STUDY after the user presses Sync. The helper does not log into the school portal or store school credentials. Set a long random `SCHOOL_SYNC_TOKEN` in Render and open `/sync-setup` while signed into SAM-STUDY to configure the helper. Install the unpacked extension from the `browser-helper` folder using Chrome's Extensions developer mode. Use it only with parent approval and the school's terms/policies.

The Render web service is already created in Singapore. Its build command is `pip install -r requirements.txt` and its start command is `gunicorn app:app`.

Required Render environment variables:
- `SECRET_KEY`: a long random secret (already configured)
- `APP_USERNAME`: sign-in username (currently `student`)
- `APP_PASSWORD`: private sign-in password (already configured; change it in Render if you want to replace it)

Set or change secrets only in Render's **Environment** page. Do not put them in GitHub or send them in messages.

## Important: online data storage

The Render web service is currently on the free plan. Its local filesystem is temporary, so SQLite is only a local-development fallback and must not be used as the long-term online database.

For a no-cost persistent database option, create a PostgreSQL project with Neon (ask a parent to supervise account setup). The Neon Free plan currently includes 1 GB of storage per project; its compute scales to zero after inactivity, but the stored database remains. The free plan has compute and network quotas, and the database may be suspended when those quotas are exhausted. Review the current Neon plan details before relying on it: https://neon.com/pricing

1. Create a Neon project in a nearby Asia-Pacific region.
2. Copy its PostgreSQL connection string (use the pooled connection string if Neon offers one).
3. In the Render service Environment page, add an environment variable named DATABASE_URL and paste the connection string directly there. Do not put it in GitHub or send it in a chat message.
4. Deploy the latest main branch. At startup, SAM-STUDY creates the PostgreSQL schema. If the old local SQLite database file is still present, the app attempts a one-time import of its records into PostgreSQL.
5. Open AI Settings. Once the page reports that the persistent database is connected, the notes, quizzes, flashcards, homework, diary records and encrypted AI-key setting use PostgreSQL.

If Render has already discarded the old SQLite file, the app cannot recover its contents; make a backup before changing databases whenever the old file is available. Keep periodic backups even with PostgreSQL. Render's free web service can still spin down after inactivity, but the database data will no longer depend on its filesystem.

## Troubleshooting

- **`py` is not recognized:** reinstall Python and select Add Python to PATH.
- **`No module named flask`:** activate `.venv` and run `pip install -r requirements.txt`.
- **Login unavailable:** confirm `APP_PASSWORD` is set in the environment.
- **Page does not load:** check the terminal locally or the Render service logs.

Never commit `.env`, `.venv`, `sam_study.db`, or any API key to GitHub.


## SAM-STUDY 2.0 — Personal Learning Workspace

The platform includes:
- Notes Library: create, edit, search and organise notes by subject and chapter.
- SAM AI Mentor: a private study chat with age-appropriate, step-by-step tutoring.
- AI Study Studio: generate revision notes from a topic or pasted source material, then save them to Notes.
- Quiz Lab: generate 5- or 10-question multiple-choice quizzes, submit answers and review explanations and scores.
- Flashcards: create question/answer cards, practise recall and mark cards as mastered.
- AI Settings: choose a Groq model and save a Groq API key encrypted using the app's SECRET_KEY.

### Configure AI

1. A parent should supervise the creation of a Groq account and API key, review the provider's terms and usage limits, and keep the key private.
2. Sign in to SAM-STUDY and open AI Settings.
3. Paste the Groq API key and choose a model. The default is openai/gpt-oss-20b.
4. Save, then open AI Mentor or AI Study Studio.

The key is encrypted server-side before it is stored in the configured database. It is not returned to the page after saving, placed in browser JavaScript, or committed to GitHub. The server uses a maximum of 40 AI requests per day for this single-user app. Groq API usage may be subject to account rate limits or charges; review the provider dashboard.

For a server-managed key, set GROQ_API_KEY in Render's private Environment settings. When this environment variable is present, it takes priority over a key saved in the app.

### Data storage reminder

The Render service is currently on the free plan without a persistent disk. The SQLite database is temporary on that plan: notes, flashcards, quizzes, attempts, AI chat history and a key saved through AI Settings may be lost after a restart, redeploy or instance replacement. Keep an independent backup of important study material. For durable online storage, configure persistent storage or move the app to a managed database before relying on it.

### AI limitations

AI-generated notes and quizzes can contain mistakes. Check important facts against your textbook and teacher's material. When source material is pasted into the Notes Generator, the prompt instructs the AI to stay grounded in that material and flag uncertain points, but this is not a guarantee of correctness.
