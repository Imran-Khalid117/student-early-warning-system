@echo off
cd /d "%~dp0backend"
echo Starting Explainable GenAI Student Early Warning System on http://127.0.0.1:8010
start "" /b cmd /c "timeout /t 2 /nobreak >nul && start "" http://127.0.0.1:8010"
".\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8010
