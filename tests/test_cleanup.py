import pandas as pd
import pytest

from picooc2garmin import cleanup


class Api:
    def __init__(self):
        self.deleted = []

    def get_weigh_ins(self, start, end):
        def m(pk, utc, grams):
            t = pd.Timestamp(utc, tz="UTC")
            return {"samplePk": pk, "timestampGMT": int(t.timestamp() * 1000), "weight": grams,
                    "calendarDate": t.tz_convert("Europe/Moscow").strftime("%Y-%m-%d")}
        records = [m(1, "2026-06-29 06:45", 76200), m(2, "2026-12-11 06:10", 75000),
                   m(3, "2026-12-11 19:38", 75700), m(4, "2027-05-01 07:00", 74000)]
        days = {}
        for r in records:
            if start <= r["calendarDate"] <= end:
                days.setdefault(r["calendarDate"], []).append(r)
        return {"dailyWeightSummaries": [{"summaryDate": d, "allWeightMetrics": ms} for d, ms in days.items()]}

    def delete_weigh_in(self, pk, day):
        self.deleted.append((pk, day))

    def get_blood_pressure(self, start, end):
        ms = [{"measurementTimestampLocal": "2026-12-07T11:34:56.0", "systolic": 125, "diastolic": 82, "version": 7}]
        return {"measurementSummaries": [{"startDate": "2026-12-07", "measurements": ms}]
                if start <= "2026-12-07" <= end else []}

    def delete_blood_pressure(self, version, day):
        self.deleted.append((version, day))


@pytest.fixture
def api(monkeypatch):
    a = Api()
    monkeypatch.setattr(cleanup, "connect", lambda interactive: a)
    monkeypatch.setattr(cleanup.time, "sleep", lambda s: None)
    return a


def test_dry_run_deletes_nothing(api, weight_file, capsys):
    cleanup.run("weight", [str(weight_file)])
    assert api.deleted == []
    out = capsys.readouterr().out
    assert "за период: 3" in out and "Ничего не удалено" in out
    # два взвешивания в один день — две отдельные строки со своим местным временем
    assert "11.12.2026 09:10  75.0 кг" in out and "11.12.2026 22:38  75.7 кг" in out


def test_apply_deletes_only_days_inside_export_period(api, weight_file):
    cleanup.run("weight", [str(weight_file), "--apply"])
    assert api.deleted == [(1, "2026-06-29"), (2, "2026-12-11"), (3, "2026-12-11")]   # 2027-05-01 — вне выгрузки


def test_bp_apply(api, bp_file):
    cleanup.run("bp", [str(bp_file), "--apply"])
    assert api.deleted == [(7, "2026-12-07")]


def test_wrong_kind_rejected(api, bp_file):
    with pytest.raises(SystemExit):
        cleanup.run("weight", [str(bp_file)])
    assert api.deleted == []


def test_reupload_marks_newest_export_unread(api, weight_file, bp_file, monkeypatch):
    from test_watcher import export_email
    from picooc2garmin import watcher

    class Imap:
        stored = []

        def __init__(self, host, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def login(self, u, p): pass
        def select(self, box, readonly=False): pass

        def uid(self, cmd, *args):
            mails = {b"3": export_email(weight_file), b"5": export_email(bp_file)}
            if cmd == "SEARCH":
                return "OK", [b"3 5"]
            if cmd == "FETCH":
                return "OK", [(b"", mails[args[0]])]
            if cmd == "STORE":
                Imap.stored.append(args)
                return "OK", []

    monkeypatch.setattr(watcher.imaplib, "IMAP4_SSL", Imap)
    cleanup.run("weight", ["--apply", "--reupload"])
    assert [pk for pk, _ in api.deleted] == [1, 2, 3]
    assert Imap.stored == [(b"3", "-FLAGS", "\\Seen")]       # письмо с весом, а не более свежее с давлением
