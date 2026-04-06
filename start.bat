@echo off
setlocal
echo ==========================================
echo Starting Saarthi Backend & Frontend
echo ==========================================

cd /d "%~dp0"

echo [1/3] Ensuring Ollama is running...
start /B "" ollama serve >NUL 2>NUL
timeout /t 3 >NUL

echo [2/3] Starting Backend Server (Logs will appear in a new window)...
start "Saarthi Backend Logs" cmd /k "cd backend && title Backend Logs && uvicorn main:app --reload"

echo [3/3] Starting Frontend (Will open in a new window)...
start "Saarthi Frontend" cmd /k "cd frontend && title Frontend && npm run dev"

echo.
echo ==========================================
echo Both servers have been started in separate windows!
echo - API: http://127.0.0.1:8000
echo - Web: http://localhost:5173
echo ==========================================
pause
