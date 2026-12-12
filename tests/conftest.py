"""Общие настройки тестов. Переменные окружения задаются до импорта модулей бота."""
import os
import pathlib
import sys

import pytest

os.environ.setdefault("IMAP_USER", "bot@example.com")
os.environ.setdefault("IMAP_PASSWORD", "secret")
os.environ.setdefault("TZ", "Europe/Moscow")
os.environ.setdefault("KEEP_EMAILS", "10")
os.environ.pop("TELEGRAM_BOT_TOKEN", None)
for name in ("UPLOAD_LEAN_MASS", "UPLOAD_VISCERAL_FAT"):
    os.environ.pop(name, None)

sys.path.insert(0, str(pathlib.Path(__file__).parent))

from factories import make_bp, make_weight  # noqa: E402


@pytest.fixture(autouse=True)
def _tokens(tmp_path, monkeypatch):
    monkeypatch.setenv("GARMIN_TOKENS", str(tmp_path / "tokens"))


@pytest.fixture
def weight_file(tmp_path):
    return make_weight(tmp_path / "Health data file.xlsx")


@pytest.fixture
def bp_file(tmp_path):
    # PICOOC называет файл .csv, хотя внутри xlsx
    return make_bp(tmp_path / "Blood pressure data file.csv")
