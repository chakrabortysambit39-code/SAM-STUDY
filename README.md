# SAM-STUDY v1.1 — Phase 1

A private Grade 7 study dashboard built with Flask, SQLite, HTML and CSS.

## Features
- Grade 7 subjects
- Add, complete and delete homework
- Homework due dates and priority
- Add and delete study sessions
- Dashboard stats and completion percentage
- Single-user sign-in, secure session cookies on Render, and CSRF protection for all forms

Groq is included for a future AI tutor phase. No Groq API call is made in Phase 1.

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

The current Render service is on the free plan and has **no persistent disk attached**. It uses SQLite in the service's temporary filesystem. Homework and planner entries may disappear after a restart, redeploy or instance replacement. Treat this hosted version as a demo and do not rely on it as the only copy of important schoolwork.

For persistent online storage, the service needs a Render plan that supports a persistent disk. Attach a disk mounted at `/var/data` and set `DATABASE_PATH=/var/data/sam_study.db` in the service environment. Keep backups even after persistent storage is configured.

## Troubleshooting

- **`py` is not recognized:** reinstall Python and select Add Python to PATH.
- **`No module named flask`:** activate `.venv` and run `pip install -r requirements.txt`.
- **Login unavailable:** confirm `APP_PASSWORD` is set in the environment.
- **Page does not load:** check the terminal locally or the Render service logs.

Never commit `.env`, `.venv`, `sam_study.db`, or any API key to GitHub.
