# Windows: manual sync without a server

**English** · [Русский](README.ru.md) · [中文](README.zh-CN.md)

Same sync as the bot, run by hand on exported files. Full description of the project: [README](../README.md).

```bat
:: once, from the repository root
python -m venv .venv
.venv\Scripts\pip install -r requirements\requirements.txt
.venv\Scripts\pip install --no-deps .

:: every time: export from PICOOC, download the files from the e-mail, then
windows\upload.bat            :: picks up the latest exports from Downloads
windows\upload.bat --dry-run  :: only show what would be uploaded
```

The last `pip install` puts this project's commands into `.venv\Scripts` as `.exe` files: `upload.exe`, `signin.exe`, `delete-weight.exe`, `delete-bp.exe`. `upload.bat` is a shortcut that runs `upload.exe` from the right folder and keeps the window open; if the setup hasn't been done yet, it says so and stops.

The first run asks for your Garmin e-mail and password; tokens are saved to `%USERPROFILE%\.garminconnect`.
