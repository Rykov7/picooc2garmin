"""Обработка письма целиком: поддельный IMAP, поддельный Garmin, перехват Telegram."""
import email.message

import pytest

from picooc2garmin import notify, watcher
from test_plan_upload import FakeApi


class FakeImap:
    def __init__(self, messages):
        self.messages = messages          # uid -> bytes
        self.flags = {uid: set() for uid in messages}
        self.expunged = False

    def uid(self, cmd, *args):
        if cmd == "FETCH":
            return "OK", [(b"1 (BODY[] {1})", self.messages[args[0]])]
        if cmd == "STORE":
            uid, _, flag = args
            self.flags[uid].add(flag)
            return "OK", []
        if cmd == "SEARCH":
            return "OK", [b" ".join(u.encode() if isinstance(u, str) else u for u in self.messages)]
        raise AssertionError(cmd)

    def expunge(self):
        self.expunged = True


def export_email(*files, sender="service_int@picooc.com"):
    msg = email.message.EmailMessage()
    msg["From"] = f"PICOOC <{sender}>"
    msg["Subject"] = "Файл данных о здоровье"
    msg.set_content("Выгрузка во вложении")
    for f in files:
        msg.add_attachment(f.read_bytes(), maintype="application", subtype="octet-stream", filename=f.name)
    return msg.as_bytes()


@pytest.fixture
def env(monkeypatch):
    api = FakeApi()
    sent = []
    monkeypatch.setattr(watcher, "garmin", lambda quiet=False: api)
    monkeypatch.setattr(watcher, "FAILED", set())
    monkeypatch.setattr(watcher, "KEEP", 0)
    monkeypatch.setattr(notify, "send", lambda kind, text, **kw: sent.append((kind, text)))
    import picooc2garmin.sync as s
    monkeypatch.setattr(s.time, "sleep", lambda x: None)
    return api, sent


def test_export_email_uploaded_and_marked_seen(env, weight_file, bp_file):
    api, sent = env
    imap = FakeImap({"7": export_email(weight_file, bp_file)})
    watcher.process(imap, "7")
    kinds = [k for k, _ in api.calls]
    assert kinds.count("weight") == 2 and kinds.count("bp") == 2
    assert "\\Seen" in imap.flags["7"]
    assert not [k for k, _ in sent if k == "errors"]


def test_foreign_sender_ignored(env, weight_file):
    api, _ = env
    imap = FakeImap({"8": export_email(weight_file, sender="spam@example.com")})
    watcher.process(imap, "8")
    assert api.calls == [] and imap.flags["8"] == set()


def test_email_without_exports_stays_unread(env, tmp_path):
    api, sent = env
    junk = tmp_path / "photo.jpg"
    junk.write_bytes(b"\xff\xd8not an export")
    imap = FakeImap({"9": export_email(junk)})
    watcher.process(imap, "9")
    assert imap.flags["9"] == set()
    assert "9" in watcher.FAILED
    assert [k for k, _ in sent] == ["errors"]


def test_upload_log_is_a_tree(env, weight_file, bp_file, capsys):
    imap = FakeImap({"10": export_email(weight_file, bp_file)})
    watcher.process(imap, "10")
    lines = [l for l in capsys.readouterr().out.splitlines() if "├" in l or "└" in l or "Загружаю" in l]
    assert "Загружаю в Garmin" in lines[0] and "4 записи" in lines[0]
    assert "[1/4]" in lines[1] and "[4/4]" in lines[-1]
    assert sum("├" in l for l in lines) == 3 and "└" in lines[-1]


def test_version_change_detected(tmp_path, monkeypatch):
    monkeypatch.setattr(watcher, "STATE_FILE", tmp_path / "version.txt")
    monkeypatch.setattr(watcher, "VERSION", "aaaaaaa")
    assert watcher.previous_version() is None          # первый запуск
    monkeypatch.setattr(watcher, "VERSION", "bbbbbbb")
    assert watcher.previous_version() == "aaaaaaa"     # обновились
    assert watcher.previous_version() == "bbbbbbb"     # просто перезапуск


def test_startup_message(monkeypatch):
    monkeypatch.setattr(watcher, "VERSION", "bbbbbbb")
    monkeypatch.setattr(watcher, "COMMIT_DATE", "2026-12-13T00:20:00+00:00")
    monkeypatch.setattr(watcher, "COMMIT_MSG", "Update dependencies: garminconnect==0.3.23")
    monkeypatch.setattr(watcher, "STATUS", {"mail": (True, "вход выполнен"), "garmin": (True, "Rykov")})
    kind, text = watcher.startup_message("aaaaaaa")
    assert kind == "update"
    assert "aaaaaaa → bbbbbbb" in text and "13.12.2026 03:20" in text and "garminconnect==0.3.23" in text
    assert "Почта" in text and "Rykov" in text and "каждые" in text
    kind, text = watcher.startup_message("bbbbbbb")
    assert kind == "startup" and "Изменение" not in text


def test_banner_mail_counts_total_and_unseen(monkeypatch):
    class Imap:
        def __init__(self, host): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def login(self, u, p): pass
        def select(self, box, readonly=False): pass
        def search(self, charset, *crit):
            return "OK", [b"1 2" if "UNSEEN" in crit else b"1 2 3 4 5 6"]
    monkeypatch.setattr(watcher.imaplib, "IMAP4_SSL", Imap)
    line = watcher.check_mail()[0]
    assert "писем от PICOOC" in line and "6" in line and "новых" in line and "2" in line
