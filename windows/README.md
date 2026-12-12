# Windows: manual sync without a server

Same sync as the bot, run by hand on exported files.

```bat
:: once, from the repository root
python -m venv .venv
.venv\Scripts\pip install -r requirements\requirements.txt
.venv\Scripts\pip install --no-deps .

:: every time: export from PICOOC, download the files from the e-mail, then
windows\upload.bat            :: picks up the latest exports from Downloads
windows\upload.bat --dry-run  :: only show what would be uploaded
```

The first run asks for your Garmin e-mail and password; tokens are saved to `%USERPROFILE%\.garminconnect`.
