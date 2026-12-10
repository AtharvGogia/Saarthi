@echo off
setlocal
echo ==========================================
echo First Time Setup: Saarthi
echo ==========================================

cd /d "%~dp0"

echo [1/5] Installing Backend Dependencies...
cd backend
pip install -r requirements.txt
if not exist .env (
    copy .env.example .env >NUL
    echo Created backend\.env - add LLM_API_KEY and OPENROUTER_API_KEY to it before starting.
)
cd ..

echo.
echo [2/5] Downloading official scheme documents...
python backend\sync_sources.py

echo.
echo [3/5] Building the document search index (needs OPENROUTER_API_KEY)...
python backend\build_index.py

echo.
echo [4/5] Installing Frontend Packages...
cd frontend
npm install
if not exist .env copy .env.example .env >NUL
cd ..

echo.
echo [5/5] Done.
echo ==========================================
echo Setup Complete! Check the keys in backend\.env, then run start.bat
echo ==========================================
pause
