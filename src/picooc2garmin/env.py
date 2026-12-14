"""Настройки из переменных окружения: переключатели и папка с состоянием бота."""
import os
import pathlib

_TRUE = {"1", "true", "yes", "on", "да"}
_FALSE = {"0", "false", "no", "off", "нет"}

# Служебные файлы бота лежат рядом с сессией Garmin, но сессией не являются.
CHAT_CACHE = "telegram_chat.json"   # найденный chat_id для TELEGRAM_CHAT=@username
VERSION_FILE = "version.txt"        # версия при прошлом запуске
OWN_FILES = {CHAT_CACHE, VERSION_FILE}


def flag(name: str, default: bool) -> bool:
    """true/1/yes/on/да → True, false/0/no/off/нет → False, иначе — значение по умолчанию."""
    v = os.environ.get(name, "").strip().lower()
    return True if v in _TRUE else False if v in _FALSE else default


def state_dir() -> pathlib.Path:
    """Папка с сессией Garmin и служебными файлами ($GARMIN_TOKENS, в контейнере — том /tokens)."""
    return pathlib.Path(os.environ.get("GARMIN_TOKENS") or "~/.garminconnect").expanduser()
