@echo off
title Run Daily Marketing Agent
cd /d "%~dp0"

if not exist ".env" (
    copy ".env.example" ".env" >nul
)

if not exist ".venv\Scripts\python.exe" (
    echo [INFO] Please run START_DASHBOARD.bat once first to complete setup.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" run_daily_agent.py
echo.
echo [OK] Daily agent run finished.
pause
