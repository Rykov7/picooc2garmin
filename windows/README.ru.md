# Windows: ручная синхронизация без сервера

[English](README.md) · **Русский** · [中文](README.zh-CN.md)

Та же синхронизация, что у бота, но запускается вручную на скачанных выгрузках. Полное описание проекта: [README](../docs/README.ru.md).

```bat
:: один раз, из корня репозитория
python -m venv .venv
.venv\Scripts\pip install -r requirements\requirements.txt
.venv\Scripts\pip install --no-deps .

:: каждый раз: выгрузите данные из PICOOC, скачайте файлы из письма, затем
windows\upload.bat            :: берёт свежие выгрузки из папки «Загрузки»
windows\upload.bat --dry-run  :: только показать, что будет загружено
```

Последний `pip install` кладёт команды проекта в `.venv\Scripts` в виде `.exe`: `upload.exe`, `signin.exe`, `delete-weight.exe`, `delete-bp.exe`. `upload.bat` — ярлык, который запускает `upload.exe` из нужной папки и не даёт окну закрыться; если установка ещё не сделана, он сообщает об этом и останавливается.

При первом запуске спросит e-mail и пароль Garmin; токены сохраняются в `%USERPROFILE%\.garminconnect`.
