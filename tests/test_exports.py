import pandas as pd
import pytest
from factories import make_bp, make_weight

from picooc2garmin import sync


@pytest.mark.parametrize("lang", ["en", "ru"])
def test_weight_recognized_by_column_order(tmp_path, lang):
    kind, df = sync.read_export(make_weight(tmp_path / "w.xlsx", lang))
    assert kind == "weight"
    assert list(df.columns) == sync.WEIGHT_COLUMNS
    assert df["Body weight(kg)"].tolist() == [75.7, 76.2]


@pytest.mark.parametrize("lang", ["en", "ru"])
def test_bp_recognized_by_column_order(tmp_path, lang):
    kind, df = sync.read_export(make_bp(tmp_path / "bp.csv", lang))
    assert kind == "bp"
    assert list(df.columns) == sync.BP_COLUMNS


def test_xlsx_named_csv(bp_file):
    assert bp_file.suffix == ".csv"
    assert sync.read_export(bp_file)[0] == "bp"


def test_weight_time_is_utc_plus_8(weight_file):
    exports, skipped = sync.load_exports([weight_file])
    assert not skipped
    assert exports["weight"]["utc"].iloc[0] == pd.Timestamp("2026-12-11 19:38:53", tz="UTC")


def test_bp_time_is_local(bp_file):
    exports, _ = sync.load_exports([bp_file])
    assert exports["bp"]["utc"].iloc[0] == pd.Timestamp("2026-12-07 08:34:56", tz="UTC")  # Москва = UTC+3


def test_garbage_is_skipped(tmp_path):
    p = tmp_path / "x.xlsx"
    make_weight(p, rows=[["2026-01-01 10:00:00", 900, 22, 7, 70, 19, 55, 35, 3, 1700, 23]])  # вес 900 кг
    (tmp_path / "not-excel.csv").write_text("a,b\n1,2\n")
    exports, skipped = sync.load_exports([p, tmp_path / "not-excel.csv"])
    assert exports == {} and len(skipped) == 2


def test_chunks_cover_range_without_gaps():
    start, end = pd.Timestamp("2025-01-01"), pd.Timestamp("2026-03-01")
    parts = list(sync.chunks(start, end, 365))
    assert parts[0][0] == "2025-01-01" and parts[-1][1] == "2026-03-01"
    for (_, e1), (s2, _) in zip(parts, parts[1:]):
        assert pd.Timestamp(s2) - pd.Timestamp(e1) == pd.Timedelta(days=1)


def test_oversized_archive_is_not_parsed(tmp_path, monkeypatch):
    import zipfile
    from picooc2garmin import sync
    bomb = tmp_path / "bomb.xlsx"
    with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/worksheets/sheet1.xml", b"0" * (sync.MAX_EXPORT_BYTES + 1))
    assert bomb.stat().st_size < 100_000            # маленький файл, огромный после распаковки
    monkeypatch.setattr(sync.pd, "read_excel", lambda *a, **k: pytest.fail("файл не должен разбираться"))
    assert sync.read_export(bomb) == (None, None)
