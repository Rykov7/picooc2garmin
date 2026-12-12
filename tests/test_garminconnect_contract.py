"""Проверяет, что новая версия python-garminconnect по-прежнему понимает наши вызовы.
Сеть не нужна: вместо HTTP-клиента подставляется заглушка, но FIT-файл собирается по-настоящему."""
import inspect

import pytest
from garminconnect import Garmin

from picooc2garmin import sync


class FakeResponse:
    def json(self):
        return {}


class FakeClient:
    def __init__(self):
        self.posts = []

    def post(self, *args, **kwargs):
        self.posts.append((args, kwargs))
        return FakeResponse()


@pytest.fixture
def api():
    g = Garmin()
    g.client = FakeClient()
    return g


def test_methods_we_use_exist():
    for name in ("login", "get_full_name", "get_latest_weight", "get_weigh_ins", "get_blood_pressure",
                 "add_body_composition", "set_blood_pressure", "delete_weigh_ins", "delete_blood_pressure"):
        assert callable(getattr(Garmin, name, None)), name


def test_constructor_accepts_mfa_prompt():
    params = inspect.signature(Garmin.__init__).parameters
    assert "prompt_mfa" in params


def test_weight_upload_builds_fit(api, weight_file, monkeypatch):
    monkeypatch.setattr(sync.time, "sleep", lambda s: None)
    exports, _ = sync.load_exports([weight_file])
    sync.upload(api, "weight", exports["weight"].iloc[0])
    (args, kwargs), = api.client.posts
    fit = kwargs["files"]["file"][1]
    assert fit[8:12] == b".FIT" and len(fit) > 100


def test_bp_upload_payload(api, bp_file, monkeypatch):
    monkeypatch.setattr(sync.time, "sleep", lambda s: None)
    exports, _ = sync.load_exports([bp_file])
    sync.upload(api, "bp", exports["bp"].iloc[0])
    (args, kwargs), = api.client.posts
    body = kwargs["json"]
    assert (body["systolic"], body["diastolic"], body["pulse"]) == (125, 82, 64)
