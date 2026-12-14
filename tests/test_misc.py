import os
import sys

import pytest

from picooc2garmin.env import flag
from picooc2garmin.prompt import clean


@pytest.mark.parametrize("value,expected", [("true", True), ("1", True), ("да", True), ("ON", True),
                                            ("false", False), ("0", False), ("нет", False), ("", None),
                                            ("maybe", None)])
def test_flag(monkeypatch, value, expected):
    monkeypatch.setenv("X_FLAG", value)
    assert flag("X_FLAG", None) is expected


def test_clean_strips_bracketed_paste():
    assert clean("\x1b[200~me@example.com \x1b[201~") == "me@example.com"
    assert clean("pa\x1b[Css\x07") == "pass"


@pytest.mark.skipif(sys.platform == "win32", reason="pty есть только в POSIX")
def test_secret_echoes_stars_and_drops_paste_markers():
    import pty
    import time

    pid, fd = pty.fork()
    if pid == 0:  # дочерний процесс
        sys.stdin = os.fdopen(0, "r", closefd=False)   # pytest подменяет stdin/stdout
        sys.stdout = os.fdopen(1, "w", closefd=False)
        from picooc2garmin.prompt import secret
        os.write(1, ("RESULT=" + secret("Password: ") + "\n").encode())
        os._exit(0)
    time.sleep(0.3)
    os.write(fd, "\x1b[200~пароль9\x1b[201~Z\x7f!\r".encode())
    out = b""
    while True:
        try:
            chunk = os.read(fd, 4096)
        except OSError:
            break
        if not chunk:
            break
        out += chunk
    os.waitpid(pid, 0)
    text = out.decode(errors="replace")
    assert "RESULT=пароль9!" in text
    typed = text.split("RESULT=")[0]
    assert "*******" in typed and "пароль" not in typed


def test_bot_own_files_are_not_a_garmin_session(tmp_path):
    """version.txt пишется при каждом старте — без сессии бот всё равно должен сказать «нужен вход»."""
    from picooc2garmin import garmin
    (tmp_path / "version.txt").write_text("abc1234")
    (tmp_path / "telegram_chat.json").write_text("{}")
    with pytest.raises(FileNotFoundError, match="нужен вход"):
        garmin.check_tokens(str(tmp_path))
    (tmp_path / "garmin_tokens.json").write_text("{}")
    garmin.check_tokens(str(tmp_path))


def test_upload_rejects_unknown_flag(weight_file):
    from picooc2garmin import sync
    with pytest.raises(SystemExit):
        sync.main([str(weight_file), "--dryrun", "--yes"])   # опечатка не должна привести к загрузке


def test_telegram_token_never_goes_over_plain_http(monkeypatch):
    from picooc2garmin import notify
    called = []
    monkeypatch.setattr(notify.urllib.request, "urlopen", lambda *a, **k: called.append(a))
    monkeypatch.setattr(notify, "API_URL", "http://tg.example.com")
    with pytest.raises(RuntimeError, match="https"):
        notify._api("getMe")
    assert called == []
