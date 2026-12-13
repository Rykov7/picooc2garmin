@echo off
rem Manual PICOOC -> Garmin sync on Windows (see windows\README.md)
rem
rem upload.exe is this project's "upload" command. pip creates it in
rem .venv\Scripts when the package is installed (step "once" in the README).
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0.."

if not exist ".venv\Scripts\upload.exe" (
    echo The "upload" command is not installed yet: .venv\Scripts\upload.exe not found.
    echo Run the one-time setup from windows\README.md first.
    pause
    exit /b 1
)

".venv\Scripts\upload.exe" %*

echo.
pause
