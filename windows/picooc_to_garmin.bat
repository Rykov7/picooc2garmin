@echo off
rem Manual Picooc -> Garmin sync on Windows (see windows\README.md)
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0.."

if not exist ".venv\Scripts\picooc-to-garmin.exe" (
    echo Not installed. See windows\README.md
    pause
    exit /b 1
)

".venv\Scripts\picooc-to-garmin.exe" %*

echo.
pause
