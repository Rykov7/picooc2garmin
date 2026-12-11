"""Вход в Garmin Connect по сохранённым токенам."""
import getpass
import os
import pathlib
import sys

from garminconnect import Garmin


def tokens_path() -> str:
    return os.environ.get("GARMIN_TOKENS") or str(pathlib.Path("~/.garminconnect").expanduser())


def connect(interactive: bool | None = None) -> Garmin:
    """Входит по токенам. Если их нет и есть терминал — спрашивает логин и пароль."""
    tokens = tokens_path()
    try:
        api = Garmin()
        api.login(tokens)
        return api
    except Exception as e:
        if interactive is False or (interactive is None and not sys.stdin.isatty()):
            raise
        print(f"Нет рабочих токенов Garmin ({e}), нужен вход.")
    return login_interactive(tokens)


def login_interactive(tokens: str | None = None) -> Garmin:
    tokens = tokens or tokens_path()
    api = Garmin(input("Garmin email: "), getpass.getpass("Password: "),
                 prompt_mfa=lambda: input("MFA code: "))
    api.login(tokens)  # токены сохраняются в tokens
    return api
