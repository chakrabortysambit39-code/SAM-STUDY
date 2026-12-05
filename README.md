# SAM-STUDY v1.0 — Phase 1

A local student dashboard built with Flask, SQLite, HTML, CSS and JavaScript-free forms.

## Phase 1 features
- Grade 7 subject list (editable in \`app.py\`)
- Add, complete and delete homework
- Homework due dates and priority
- Add and delete study sessions
- Dashboard counts and task completion percentage
- SQLite database created automatically

Groq is included in the dependencies and \`.env.example\` is prepared for Phase 3. No API call is made in Phase 1, so you do not need an API key to run this version.

## Windows setup

1. Install Python 3.10 or newer from https://www.python.org/downloads/
   During installation, tick **Add Python to PATH**.
2. Extract the \`SAM-STUDY\` folder.
3. Open the folder in File Explorer.
4. Click the address bar, type \`cmd\`, and press Enter.
5. Create a virtual environment:

   \`\`\`powershell
   py -m venv .venv
   \`\`\`

6. Activate it:

   \`\`\`powershell
   .venv\Scripts\activate
   \`\`\`

   If PowerShell blocks activation, use Command Prompt (cmd) as described above. In PowerShell, you can instead run:
   \`.\.venv\Scripts\Activate.ps1\`

7. Install packages:

   \`\`\`powershell
   py -m pip install --upgrade pip
   pip install -r requirements.txt
   \`\`\`

8. Start the app:

   \`\`\`powershell
   py app.py
   \`\`\`

9. Open this address in your browser:

   http://127.0.0.1:5000

Keep the terminal window open while using the app. Press \`Ctrl+C\` in the terminal to stop it.

## Optional environment setup

Copy \`.env.example\` to \`.env\` and set a random \`SECRET_KEY\`.
For the future Groq tutor, create an API key from the official Groq console and put it in \`GROQ_API_KEY\`. Never share your API key or commit \`.env\` to GitHub.

## Data storage

Your subjects, homework and planner sessions are stored locally in \`sam_study.db\` in this folder. Back up that file if you want to preserve your data.

## Troubleshooting

- **\`py\` is not recognized:** reinstall Python and select Add Python to PATH, then reopen the terminal.
- **\`No module named flask\`:** activate \`.venv\` and run \`pip install -r requirements.txt\` again.
- **Port 5000 is busy:** close the other app using it, or change the final line in \`app.py\` to \`app.run(debug=True, port=5001)\` and open \`http://127.0.0.1:5001\`.
- **Page does not load:** make sure the terminal still shows Flask running and use the exact local address above.

This version includes a single-user login, CSRF tokens on all forms, secure session-cookie settings on Render, and a public health-check endpoint. Set a strong APP_PASSWORD and SECRET_KEY in the Render dashboard before using the site.


## Deploy on GitHub + Render

1. Create a new GitHub repository named \`SAM-STUDY\` (Public or Private).
2. Upload the contents of this project folder to the repository root. Do not upload \`.env\`, \`.venv\`, or \`sam_study.db\`.
3. In Render, choose **New → Web Service**, connect GitHub, and select \`SAM-STUDY\`.
4. Use these settings:
   - Runtime: Python 3
   - Build command: \`pip install -r requirements.txt\`
   - Start command: \`gunicorn app:app\`
5. Add environment variable \`SECRET_KEY\` with a long random value. Do not put secrets in GitHub.
6. Deploy. Render will provide a public \`onrender.com\` URL.

### Important database note
This version uses SQLite on a Render persistent disk. The disk must be mounted at `/var/data`, with `DATABASE_PATH=/var/data/sam_study.db`. Persistent disks are not a substitute for backups. Keep periodic copies of important data.

Groq is not called in Phase 1. Add \`GROQ_API_KEY\` as a Render environment variable only when we implement the AI tutor. Never commit API keys to GitHub.
