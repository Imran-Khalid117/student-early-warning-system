# An Explainable Generative AI Framework for Automated Early Academy Risk Detection and Multi-Stakeholder Communication

**Developed by Tahir Mehmood**

A complete, production-style full-stack web application for early academic risk detection, transparent rule-based Explainable AI (XAI), fact-grounded Generative AI stakeholder communication, and human-in-the-loop email dispatch.

---

## Standalone Windows App (No Python / No Node.js Required)

You can run this application on **any Windows 10/11 PC** without installing Python, Node.js, or any coding environment:

1. Copy the folder `portable\AcademyXAI_EWS\` anywhere (or run directly from this repository).
2. Double-click **`Launch_Portable_App.bat`** (or **`portable\AcademyXAI_EWS\AcademyXAI_EWS.exe`**).
3. It automatically selects a free localhost port (starting at `8010`), initializes a persistent SQLite database (`ews.db`) next to the `.exe`, and opens the web UI in your browser.

---

## Architecture Overview

- **Backend (`backend/`)**: FastAPI, SQLAlchemy (SQLite `ews.db`), Pydantic v2, Pandas & OpenPyXL (CSV / `.xlsx` import & export), HTTPX (Gemini, OpenAI-compatible, and local Ollama APIs), and `smtplib` (live SMTP + Simulated Institutional Outbox fallback).
- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS, Recharts, and Lucide Icons.
- **Deterministic Risk & XAI Engine (`backend/app/services/risk_engine.py`)**:
  - Strictly deterministic classification (LLMs never determine risk status):
    - **Critical Risk**: Attendance `< 75%` **AND** Marks `< 50%`
    - **High Risk**: Exactly one of Attendance `< 75%` **OR** Marks `< 50%`
    - **Low Risk**: Attendance `>= 75%` **AND** Marks `>= 50%`
  - Percentages are always computed from raw counts (`classes_attended / total_classes_held * 100` and `obtained_marks / total_marks * 100`), with validation against division by zero and out-of-range counts.
  - Transparent rule-based XAI (explicitly separated from ML/SHAP) plus a documented **Supplementary Risk Score (0–100)**:
    $$\text{RiskScore} = 20 \cdot \mathbb{I}(\text{Att} < 75) + 20 \cdot \mathbb{I}(\text{Marks} < 50) + 30 \cdot \frac{\max(0, 75 - \text{Att})}{75} + 30 \cdot \frac{\max(0, 50 - \text{Marks})}{50}$$
- **Provider-Independent GenAI Service (`backend/app/services/genai_service.py`)**:
  - Supports **Gemini API**, **OpenAI-compatible APIs**, **Local Ollama**, and **Deterministic Template Fallback** (works offline with zero API keys).
  - Generates three distinct stakeholder reports per student (**Course Instructor**, **Head of Department**, **Father / Parent / Guardian**) using strictly verified facts.

---

## Developer Mode (Optional)

### Ubuntu / Linux setup

Create the project-level Python environment and install the locked backend dependencies:

```bash
cd student-early-warning-system
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r backend/requirements.lock
```

Start the backend on localhost:

```bash
cd backend
../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

In a second terminal, restore the frontend dependencies from the lockfile and start Vite:

```bash
cd student-early-warning-system/frontend
npm ci
npm run dev
```

Open `http://127.0.0.1:5174`. Vite proxies `/api` requests to the backend at
`http://127.0.0.1:8010`. Keep both services bound to localhost because the app
is intended for local institutional administration.

Create the first administrator interactively after applying migrations:

```bash
.venv/bin/alembic -c backend/alembic.ini upgrade head
cd backend
../.venv/bin/python -m app.cli create-admin
```

The command prompts without echoing the password, requires at least 12
characters, and refuses duplicate usernames. For non-interactive deployment,
set `EWS_ADMIN_USERNAME` and `EWS_ADMIN_PASSWORD` only in the process environment;
do not add them to `.env` or Git.

Sessions use an HTTP-only SameSite cookie, expire after eight hours by default,
and require a CSRF token for state-changing requests. Set `AUTH_COOKIE_SECURE=true`
when the application is served through HTTPS. Configure production browser
origins as a comma-separated `ALLOWED_ORIGINS` environment variable.

Provider and SMTP secrets supplied directly through environment variables are
preferred and override stored values. To save a secret through the Settings UI,
generate a Fernet key outside the database and set it as
`SETTINGS_ENCRYPTION_KEY` in the backend process environment. Existing legacy
plaintext settings are read for compatibility and are not silently migrated or
deleted; take a database backup before planning an explicit encryption migration.

### Administrator security operations

An authenticated administrator can change their password, inspect or revoke
active sessions, and review paginated audit events from **Administrator
Security**. Password changes require the current password, prevent reuse, and
revoke every other active session.

If an administrator cannot log in, a local authorized operator can reset the
password without displaying it:

```bash
cd student-early-warning-system/backend
../.venv/bin/python -m app.cli reset-admin-password --username ADMIN_USERNAME
```

Login throttling is persisted in SQLite and therefore survives process restarts
and is shared by backend workers using the same database. Defaults are five
failed attempts per account or twenty per client address within fifteen minutes.
The socket peer address is used; forwarded IP headers are intentionally ignored.
Configure the policy with `LOGIN_RATE_WINDOW_SECONDS`,
`LOGIN_RATE_MAX_ACCOUNT`, and `LOGIN_RATE_MAX_CLIENT`.

Expired and revoked sessions are retained for 30 days, then can be removed
idempotently with:

```bash
cd student-early-warning-system/backend
../.venv/bin/python -m app.cli cleanup-sessions --retention-days 30
```

This command can be scheduled daily with systemd or cron; it never removes an
unexpired, unrevoked session.

Legacy plaintext provider/SMTP secrets are migrated only after a verified
backup and a persistent external Fernet key are available:

```bash
export SETTINGS_ENCRYPTION_KEY='persistent-key-from-secret-manager'
cd student-early-warning-system/backend
../.venv/bin/python -m app.cli migrate-secrets --backup-verified
```

The utility reports only a migrated count and never prints credential values.

Run the verification suite from the project root:

```bash
cd student-early-warning-system
.venv/bin/python -m pytest backend/tests -v
cd frontend
npm run build
```

The existing database is baselined with Alembic. Apply future migrations from
the project root with:

```bash
.venv/bin/alembic -c backend/alembic.ini upgrade head
```

### Session-based attendance

Phase 4 adds normalized academic sessions, courses, class sections, enrollments,
attendance meetings, records, and correction history. The Attendance screen
supports opening a meeting, saving draft marks, finalizing a complete roster,
and keeps this workflow separate from the legacy aggregate attendance fields
used by risk scoring. Attendance statuses are `PRESENT`, `ABSENT`, `LATE`, and
`EXCUSED`; finalized corrections require a reason and are audit logged.

### Run from Source
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```
Open `http://127.0.0.1:8010`, or run `start_ews.bat`.

### Frontend Hot Reload
```powershell
cd frontend
npm run dev
```
Open `http://localhost:5174`.

### Run Automated Tests
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### Docker Compose

Build and start the production-style local deployment:

```bash
docker compose up -d --build
```

Open `http://localhost:8080`. The frontend container serves the React build and
proxies `/api` to the internal FastAPI container. SQLite and LMS uploads are
stored in the named `ews-data` volume under `/data`; the repository's
`backend/ews.db` is never copied into the image.

On a fresh Docker volume, create the first administrator interactively after
the backend is running:

```bash
docker compose exec backend python -m app.cli create-admin
```

The command prompts for a username, password, and password confirmation. The
password is hidden while typing. It uses the configured Docker database
(`sqlite:////data/ews.db`), the existing administrator account model, the
existing Argon2 password hashing, and the normal username/password validation.
It refuses an existing username and never resets or creates an administrator
automatically during container startup. There is no default administrator
credential.

Copy `.env.example` to `.env` only when local runtime configuration is needed.
AWS Bedrock uses the standard boto3 credential chain, and SMTP/LLM secrets are
passed to Compose at runtime rather than baked into images.

To intentionally import an existing database, stop the stack, back up the
volume, and copy the database into the volume's `/data/ews.db` location before
starting it again. Do not overwrite an existing database without a backup.
Back up with `docker run --rm -v ews-data:/data -v "$PWD:/backup" alpine
tar czf /backup/ews-data-backup.tgz -C /data .` and restore only after stopping
the stack.
