@echo off
rem Local run: app\picooc_to_garmin.py with .venv in the repo root
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo .venv not found: %~dp0
    echo Create it: python -m venv .venv ^&^& .venv\Scripts\pip install -r requirements\requirements.txt
    pause
    exit /b 1
)

".venv\Scripts\python.exe" app\picooc_to_garmin.py %*

echo.
pause
