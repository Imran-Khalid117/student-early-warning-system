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
