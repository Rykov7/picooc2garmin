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
    monkeypatch.setattr(watcher, "FAILED", {})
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
        def __init__(self, host, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def login(self, u, p): pass
        def select(self, box, readonly=False): pass
        def search(self, charset, *crit):
            return "OK", [b"1 2" if "UNSEEN" in crit else b"1 2 3 4 5 6"]
    monkeypatch.setattr(watcher.imaplib, "IMAP4_SSL", Imap)
    line = watcher.check_mail()[0]
    assert "писем от PICOOC" in line and "6" in line and "новых" in line and "2" in line


def test_mailbox_verifies_server_certificate(monkeypatch):
    seen = {}

    class Imap:
        def __init__(self, host, ssl_context=None, timeout=None): seen.update(ctx=ssl_context, timeout=timeout)
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def login(self, u, p): pass
        def select(self, box, readonly=False): seen["readonly"] = readonly
    monkeypatch.setattr(watcher.imaplib, "IMAP4_SSL", Imap)
    with watcher.mailbox(readonly=True):
        pass
    import ssl
    assert seen["ctx"].verify_mode == ssl.CERT_REQUIRED and seen["ctx"].check_hostname
    assert seen["timeout"] and seen["readonly"] is True


def test_sender_must_match_exactly(monkeypatch):
    monkeypatch.setattr(watcher, "ALLOWED", ["service_int@picooc.com"])
    assert watcher.allowed("PICOOC <Service_Int@picooc.com>")
    assert not watcher.allowed("evil.service_int@picooc.com")
    assert not watcher.allowed("service_int@picooc.com.evil.example")
    monkeypatch.setattr(watcher, "ALLOWED", ["picooc.com"])           # домен целиком
    assert watcher.allowed("a@picooc.com") and watcher.allowed("a@mail.picooc.com")
    assert not watcher.allowed("a@notpicooc.com")


def test_search_criteria_filter_senders_on_server(monkeypatch):
    monkeypatch.setattr(watcher, "ALLOWED", ["a@x.com"])
    assert watcher.criteria("UNSEEN") == ["UNSEEN", "FROM", '"a@x.com"']
    monkeypatch.setattr(watcher, "ALLOWED", ["a@x.com", "b@x.com", "c@x.com"])
    assert watcher.criteria() == ["OR", "FROM", '"a@x.com"', "OR", "FROM", '"b@x.com"', "FROM", '"c@x.com"']


def test_failed_email_is_not_downloaded_again(env, weight_file):
    class Imap(FakeImap):
        fetched = 0

        def uid(self, cmd, *args):
            Imap.fetched += cmd == "FETCH"
            return super().uid(cmd, *args)
    imap = Imap({"11": export_email(weight_file)})
    watcher.FAILED["11"] = (watcher.now(), "ошибка")
    watcher.process(imap, "11")
    assert Imap.fetched == 0


def test_subject_cannot_forge_log_lines(env, tmp_path, capsys):
    import email.message
    msg = email.message.EmailMessage()
    msg["From"] = "service_int@picooc.com"
    msg["Subject"] = "=?utf-8?b?" + __import__("base64").b64encode("тема\n✓ поддельная \x1b[2Jстрока".encode()).decode() + "?="
    msg.set_content("без вложений")
    watcher.process(FakeImap({"12": msg.as_bytes()}), "12")
    out = capsys.readouterr().out
    assert "\x1b[2J" not in out and "тема✓ поддельная строка" in out


def test_failed_email_is_retried_in_an_hour_without_repeating_the_error(env, tmp_path, weight_file, capsys):
    api, sent = env
    junk = tmp_path / "photo.jpg"
    junk.write_bytes(b"\xff\xd8not an export")
    imap = FakeImap({"13": export_email(junk)})
    watcher.process(imap, "13")
    assert len(sent) == 1 and "повторю через час" in capsys.readouterr().out

    hour_ago = watcher.now() - watcher.RETRY_EVERY
    watcher.FAILED["13"] = (hour_ago, watcher.FAILED["13"][1])
    watcher.process(imap, "13")                       # та же ошибка — молчим
    assert len(sent) == 1 and capsys.readouterr().out == ""
    assert watcher.FAILED["13"][0] > hour_ago         # следующая попытка снова через час

    imap.messages["13"] = export_email(weight_file)   # причина ушла (например, Garmin снова отвечает)
    watcher.FAILED["13"] = (hour_ago, watcher.FAILED["13"][1])
    watcher.process(imap, "13")
    assert "13" not in watcher.FAILED and "\\Seen" in imap.flags["13"]
    assert "обработано при повторе" in capsys.readouterr().out
