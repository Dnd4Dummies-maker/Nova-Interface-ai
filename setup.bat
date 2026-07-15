@echo off
echo ===================================
echo  J.A.R.V.I.S. Setup
echo ===================================
echo.

echo Checking Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo Python not found! Please install Python 3.10+
    pause
    exit /b 1
)

echo Creating virtual environment...
python -m venv venv
call venv\Scripts\activate

echo Installing dependencies...
pip install -r requirements.txt

echo.
echo ===================================
echo  Setup Complete!
echo ===================================
echo.
echo To run JARVIS:
echo   1. Start Ollama: ollama serve
echo   2. Pull a model: ollama pull qwen3:8b
echo   3. Run: python jarvis.py
echo.
echo For voice mode: python jarvis.py --voice
echo.
pause