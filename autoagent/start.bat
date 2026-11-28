@echo off
echo.
echo  ============================================
echo    AutoAgent - AI Device Automation Bot
echo  ============================================
echo.

:: Check for .env file
if not exist "%~dp0.env" (
    echo [ERROR] .env file not found!
    echo Please copy .env and add your OPENAI_API_KEY.
    pause
    exit /b 1
)

:: Check if key is set
findstr /i "sk-" "%~dp0.env" >nul 2>&1
if errorlevel 1 (
    echo [WARNING] OPENAI_API_KEY might not be set in .env
    echo Edit autoagent\.env and replace the placeholder with your real key.
    pause
)

echo  Starting AutoAgent server...
echo  Open your browser at: http://127.0.0.1:8000
echo  Press Ctrl+C to stop.
echo.

cd /d "%~dp0"
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload

pause
