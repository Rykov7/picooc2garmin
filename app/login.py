"""Разовый вход в Garmin на сервере: сохраняет токены в GARMIN_TOKENS.
Запуск из консоли контейнера:  python login.py"""
import os, getpass
from garminconnect import Garmin

tokens = os.environ.get("GARMIN_TOKENS", "/tokens")
api = Garmin(input("Garmin email: "), getpass.getpass("Password: "),
             prompt_mfa=lambda: input("MFA code: "))
api.login(tokens)
print(f"Готово, токены сохранены в {tokens}. Профиль: {api.get_full_name()}")
