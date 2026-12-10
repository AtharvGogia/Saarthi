@echo off
setlocal
echo ==========================================
echo Starting Saarthi Backend ^& Frontend
echo ==========================================

cd /d "%~dp0"

echo [1/2] Starting Backend Server (logs appear in a new window)...
start "Saarthi Backend Logs" cmd /k "cd backend && title Backend Logs && uvicorn main:app --reload"

echo [2/2] Starting Frontend (opens in a new window)...
start "Saarthi Frontend" cmd /k "cd frontend && title Frontend && npm run dev"

echo.
echo ==========================================
echo Both servers have been started in separate windows.
echo - API: http://127.0.0.1:8000
echo - Web: http://localhost:5173
echo The backend starts in a few seconds once install.bat has built the search index.
echo ==========================================
pause
