"""Вход в Garmin Connect по сохранённым токенам."""
import os
import pathlib
import sys

from garminconnect import Garmin

from .env import OWN_FILES, state_dir
from .prompt import ask, secret

MFA_HINT = """
Garmin отправил код подтверждения на почту.
  • Пустой Enter — запросить новый код (с первого раза письмо часто не приходит).
  • Можно запросить код и в браузере: войти в connect.garmin.com в приватной вкладке —
    присланный туда код тоже подходит.
"""


class _ResendCode(BaseException):
    """BaseException, чтобы garminconnect (ловит Exception) не завернул её в свою ошибку."""


def tokens_path() -> str:
    return str(state_dir())


def check_tokens(tokens: str) -> None:
    """Понятные ошибки вместо «Username and password are required» от библиотеки."""
    p = pathlib.Path(tokens)
    # служебные файлы бота (версия, кэш Telegram) — не сессия: с ними одними входа всё равно нет
    files = [f for f in p.iterdir() if f.name not in OWN_FILES] if p.is_dir() else []
    if not p.exists() or (p.is_dir() and not files):
        raise FileNotFoundError("сессия Garmin не сохранена — нужен вход")
    unreadable = [f for f in ([p] + files if p.is_dir() else [p])
                  if not os.access(f, os.R_OK | (os.W_OK if f.is_dir() else 0))]
    if unreadable:
        raise PermissionError(
            f"нет доступа к {unreadable[0]} — файлы сессии принадлежат другому пользователю "
            "(например, том создан старой версией, работавшей от root). Исправить: "
            "docker run --rm -u 0 --entrypoint chown -v <том с токенами>:/tokens "
            "ghcr.io/rykov7/picooc2garmin -R 10001 /tokens")


def connect(interactive: bool | None = None) -> Garmin:
    """Входит по токенам. Если их нет и есть терминал — спрашивает логин и пароль."""
    tokens = tokens_path()
    try:
        check_tokens(tokens)
        api = Garmin()
        api.login(tokens)
        return api
    except Exception as e:
        if interactive is False or (interactive is None and not sys.stdin.isatty()):
            raise
        print(f"Нет рабочих токенов Garmin ({e}), нужен вход.")
    return login_interactive(tokens)


def login_interactive(tokens: str | None = None) -> Garmin:
    """Вход по логину и паролю. Каждая повторная попытка заново запускает вход,
    и Garmin отправляет новый код."""
    tokens = tokens or tokens_path()
    email = ask("Garmin email: ")
    password = secret("Password: ")

    def ask_code() -> str:
        print(MFA_HINT)
        code = ask("Код: ")
        if not code:
            raise _ResendCode
        return code

    while True:
        api = Garmin(email, password, prompt_mfa=ask_code)
        try:
            api.login(tokens)  # токены сохраняются в tokens
            return api
        except _ResendCode:
            print("Запрашиваю новый код…")
