@echo off
title Export Clean Client Package
cd /d "%~dp0"

echo ==================================================
echo   Creating Clean Client Handover ZIP Package...
echo ==================================================

if not exist "dist" mkdir dist
set STAGE=dist\_stage\marketing-agent
if exist "dist\_stage" rmdir /s /q "dist\_stage"
mkdir "%STAGE%"

robocopy . "%STAGE%" /E /XD .venv __pycache__ .pytest_cache dist data /XF .env *.pyc *.db >nul
mkdir "%STAGE%\data\generated_posts"

if exist "dist\client-marketing-agent.zip" del /q "dist\client-marketing-agent.zip"
powershell -NoProfile -Command "Compress-Archive -Path '%STAGE%' -DestinationPath 'dist\client-marketing-agent.zip' -Force"
rmdir /s /q "dist\_stage"

echo.
echo [OK] Clean client ZIP created at:
echo      %CD%\dist\client-marketing-agent.zip
echo.
echo Client instructions: Extract ZIP and double-click START_DASHBOARD.bat
pause
