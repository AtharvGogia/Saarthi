@echo off
setlocal
echo ==========================================
echo First Time Setup: Saarthi Local System
echo ==========================================

cd /d "%~dp0"

echo [1/3] Downloading 'phi3' AI Model (This might take a few minutes)...
:: We ensure the ollama service is running first
start /B "" ollama serve >NUL 2>NUL
timeout /t 3 >NUL
ollama pull phi3

echo.
echo [2/3] Installing Backend Dependencies...
cd backend
pip install -r requirements.txt
cd ..

echo.
echo [3/3] Installing Frontend Packages...
cd frontend
npm install
cd ..

echo.
echo ==========================================
echo Setup Complete! You can now double-click start.bat
echo ==========================================
pause
