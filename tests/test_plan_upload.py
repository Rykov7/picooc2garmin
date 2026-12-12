import importlib

import pandas as pd

from picooc2garmin import sync


class FakeApi:
    def __init__(self, weigh_ins=(), bp=()):
        self.weigh_ins, self.bp, self.calls = list(weigh_ins), list(bp), []

    def get_weigh_ins(self, start, end):
        ms = [{"timestampGMT": int(t.timestamp() * 1000)} for t in self.weigh_ins
              if start <= t.strftime("%Y-%m-%d") <= end]
        return {"dailyWeightSummaries": [{"allWeightMetrics": ms}]}

    def get_blood_pressure(self, start, end):
        ms = [{"measurementTimestampGMT": t.strftime("%Y-%m-%dT%H:%M:%S.0")} for t in self.bp
              if start <= t.strftime("%Y-%m-%d") <= end]
        return {"measurementSummaries": [{"measurements": ms}]}

    def add_body_composition(self, **kw):
        self.calls.append(("weight", kw))

    def set_blood_pressure(self, **kw):
        self.calls.append(("bp", kw))


def test_plan_skips_measurements_already_in_garmin(weight_file, bp_file):
    exports, _ = sync.load_exports([weight_file, bp_file])
    # первое взвешивание уже в Garmin (с расхождением в минуту), второе — нет
    api = FakeApi(weigh_ins=[pd.Timestamp("2026-12-11 19:39:50", tz="UTC")],
                  bp=[pd.Timestamp("2026-12-07 08:34:56", tz="UTC")])
    todo = sync.plan(api, exports)
    assert todo["weight"]["utc"].tolist() == [pd.Timestamp("2026-06-29 06:45:00", tz="UTC")]
    assert len(todo["bp"]) == 1


def test_plan_tolerance_is_two_minutes(weight_file):
    exports, _ = sync.load_exports([weight_file])
    api = FakeApi(weigh_ins=[pd.Timestamp("2026-12-11 19:41:00", tz="UTC")])  # +2 мин 7 с
    assert len(sync.plan(api, exports)["weight"]) == 2


def _upload_first_weight(mod, weight_file):
    exports, _ = mod.load_exports([weight_file])
    api = FakeApi()
    mod.upload(api, "weight", exports["weight"].iloc[0])
    return api.calls[0][1]


def test_upload_weight_fields(weight_file, monkeypatch):
    monkeypatch.setattr(sync.time, "sleep", lambda s: None)
    kw = _upload_first_weight(sync, weight_file)
    assert kw["weight"] == 75.7 and kw["percent_fat"] == 22.0 and kw["percent_hydration"] == 54.9
    assert kw["bone_mass"] == 3.1 and kw["bmi"] == 23.6
    assert kw["muscle_mass"] == 59.0          # сухая масса = вес − жир
    assert kw["visceral_fat_rating"] == 7.0
    assert "basal_met" not in kw and "metabolic_age" not in kw  # Garmin их не хранит / показывает мусор
    assert pd.Timestamp(kw["timestamp"]) == pd.Timestamp("2026-12-11 19:38:53", tz="UTC")


def test_upload_switches_off(weight_file, monkeypatch):
    monkeypatch.setenv("UPLOAD_LEAN_MASS", "false")
    monkeypatch.setenv("UPLOAD_VISCERAL_FAT", "нет")
    mod = importlib.reload(sync)
    try:
        monkeypatch.setattr(mod.time, "sleep", lambda s: None)
        kw = _upload_first_weight(mod, weight_file)
        assert "muscle_mass" not in kw and "visceral_fat_rating" not in kw
    finally:
        monkeypatch.delenv("UPLOAD_LEAN_MASS")
        monkeypatch.delenv("UPLOAD_VISCERAL_FAT")
        importlib.reload(sync)


def test_upload_bp_in_local_time(bp_file, monkeypatch):
    monkeypatch.setattr(sync.time, "sleep", lambda s: None)
    exports, _ = sync.load_exports([bp_file])
    api = FakeApi()
    sync.upload(api, "bp", exports["bp"].iloc[0])
    kw = api.calls[0][1]
    assert (kw["systolic"], kw["diastolic"], kw["pulse"]) == (125, 82, 64)
    assert kw["timestamp"].startswith("2026-12-07T11:34:56+03:00")
