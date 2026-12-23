
@echo off
setlocal
title Marketing Agent Dashboard
cd /d "%~dp0"

echo ==================================================
echo   Starting Marketing Agent Local Dashboard...
echo ==================================================

if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo [OK] Created .env from .env.example
)

if not exist ".venv\Scripts\python.exe" (
    echo [Setup] Creating Python virtual environment...

    where py >nul 2>nul
    if errorlevel 1 (
        python -m venv .venv
    ) else (
        py -3 -m venv .venv
    )

    if not exist ".venv\Scripts\python.exe" (
        echo [ERROR] Python 3.10+ not found.
        pause
        exit /b 1
    )

    echo [Setup] Installing required packages...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip

    if errorlevel 1 (
        echo [ERROR] Pip upgrade failed.
        pause
        exit /b 1
    )

    ".venv\Scripts\python.exe" -m pip install -r requirements.txt

    if errorlevel 1 (
        echo [ERROR] Package installation failed.
        pause
        exit /b 1
    )
)

echo.
echo [OK] Opening Dashboard at http://127.0.0.1:8000
echo.

".venv\Scripts\python.exe" run_dashboard.py

pause
