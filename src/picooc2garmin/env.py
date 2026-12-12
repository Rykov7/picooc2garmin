"""Чтение переключателей из переменных окружения."""
import os

_TRUE = {"1", "true", "yes", "on", "да"}
_FALSE = {"0", "false", "no", "off", "нет"}


def flag(name: str, default: bool) -> bool:
    """true/1/yes/on/да → True, false/0/no/off/нет → False, иначе — значение по умолчанию."""
    v = os.environ.get(name, "").strip().lower()
    return True if v in _TRUE else False if v in _FALSE else default
