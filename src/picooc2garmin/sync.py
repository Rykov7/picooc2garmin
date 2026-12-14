"""upload — загружает в Garmin только те измерения веса и давления из выгрузок
PICOOC, которых там ещё нет. Ничего не удаляет и не изменяет.

    upload                  # сам найдёт свежие выгрузки в «Загрузках»
    upload файл1 файл2      # или укажите файлы явно
    upload --dry-run        # только показать, что будет загружено
    upload --yes            # без вопроса «Загрузить?»

Время веса PICOOC выгружает по UTC+8 (Китай), а давления — по местному времени
телефона (TZ); оба переводятся в реальное. Совпадение с записью в Garmin — по
времени ±2 мин. Метаболический возраст не загружается: Garmin показывает его неверно.
"""
import argparse
import datetime as dt
import os
import pathlib
import sys
import time
import warnings
import zipfile
from zoneinfo import ZoneInfo

import pandas as pd

from .env import flag
from .garmin import connect

# выгрузки PICOOC без стилей — openpyxl каждый раз предупреждает об этом, шум в логе
warnings.filterwarnings("ignore", message="Workbook contains no default style", module="openpyxl")

WEIGHT_TZ = dt.timezone(dt.timedelta(hours=8))           # весы: время по Китаю (UTC+8)
try:
    LOCAL_TZ = ZoneInfo(os.environ.get("TZ") or "Europe/Moscow")
except Exception:  # на Windows без пакета tzdata
    LOCAL_TZ = dt.timezone(dt.timedelta(hours=3))
BP_TZ = LOCAL_TZ                                         # тонометр: местное время телефона
TOLERANCE = pd.Timedelta(minutes=2)
DOWNLOADS = pathlib.Path.home() / "Downloads"
LABEL = {"weight": "Вес", "bp": "Давление"}
# Выгрузка за 6 лет весит десятки килобайт. Предел — от «zip-бомбы» в письме с поддельным отправителем.
MAX_EXPORT_BYTES = 20 * 2**20   # в распакованном виде


# Заголовки колонок зависят от языка приложения PICOOC, поэтому колонки
# распознаются по порядку, а не по названию. Внутри кода используются эти имена.
WEIGHT_COLUMNS = ["time", "Body weight(kg)", "Body fat(%)", "Visceral fat index", "Muscles(%)",
                  "Protein(%)", "Water content(%)", "Metabolic age", "Bone mass(kg)", "BMR(kcal)", "BMI"]
BP_COLUMNS = ["time", "Systolic pressure", "Diastolic pressure", "Pulse", "Arrhythmia"]


def classify(df):
    """Определяет тип выгрузки по числу колонок и проверяет, что значения правдоподобны.
    Возвращает ('weight' | 'bp', df с каноническими именами колонок) или (None, None)."""
    if len(df.columns) == len(WEIGHT_COLUMNS):
        kind, cols = "weight", WEIGHT_COLUMNS
    elif len(df.columns) == len(BP_COLUMNS):
        kind, cols = "bp", BP_COLUMNS
    else:
        return None, None
    df = df.set_axis(cols, axis=1)
    if df.empty:
        return kind, df
    try:
        pd.to_datetime(df["time"])
        if kind == "weight":
            w, fat = df["Body weight(kg)"].astype(float), df["Body fat(%)"].astype(float)
            ok = w.between(20, 300).all() and fat.between(0, 80).all()
        else:
            sys_, dia = df["Systolic pressure"].astype(float), df["Diastolic pressure"].astype(float)
            ok = sys_.between(50, 300).all() and dia.between(20, 200).all() and (sys_ > dia).all()
    except (ValueError, TypeError):
        ok = False
    return (kind, df) if ok else (None, None)


def read_export(path):
    """Читает выгрузку PICOOC: ('weight' | 'bp', df) или (None, None)."""
    try:
        with zipfile.ZipFile(path) as z:  # xlsx — это zip-архив, даже если файл назван .csv
            if sum(i.file_size for i in z.infolist()) > MAX_EXPORT_BYTES:
                return None, None
        return classify(pd.read_excel(path, engine="openpyxl"))
    except Exception:
        return None, None


def find_in_downloads():
    """Самые свежие выгрузки веса и давления в «Загрузках». Имена файлов зависят от языка
    приложения, поэтому файлы распознаются по содержимому."""
    files = sorted((p for p in DOWNLOADS.glob("*") if p.suffix.lower() in (".xlsx", ".csv")),
                   key=lambda p: p.stat().st_mtime, reverse=True)[:50]
    found = {}
    for p in files:
        kind, _ = read_export(p)
        if kind and kind not in found:
            found[kind] = p
        if len(found) == 2:
            break
    return list(found.values())


def local(t):
    return t.tz_convert(LOCAL_TZ).strftime("%d.%m.%Y %H:%M")


def chunks(start, end, days):
    s = start
    while s <= end:
        e = min(s + pd.Timedelta(days=days - 1), end)
        yield s.strftime("%Y-%m-%d"), e.strftime("%Y-%m-%d")
        s = e + pd.Timedelta(days=1)


def missing(df, existing):
    existing = pd.Series(sorted(existing), dtype="datetime64[ns, UTC]")
    def found(t):
        return len(existing) and (existing - t).abs().min() <= TOLERANCE
    return df[[not found(t) for t in df["utc"]]].sort_values("utc")


def period(df):
    """Первый и последний день выгрузки с запасом в сутки (часовые пояса)."""
    return (df["utc"].min().normalize() - pd.Timedelta(days=1),
            df["utc"].max().normalize() + pd.Timedelta(days=1))


def existing_weights(api, df):
    out = []
    for s, e in chunks(*period(df), 365):
        for day in api.get_weigh_ins(s, e).get("dailyWeightSummaries") or []:
            for m in day.get("allWeightMetrics") or []:
                if m.get("timestampGMT"):
                    out.append(pd.Timestamp(m["timestampGMT"], unit="ms", tz="UTC"))
    return out


def existing_bp(api, df):
    out = []
    for s, e in chunks(*period(df), 90):
        for summ in api.get_blood_pressure(s, e).get("measurementSummaries") or []:
            for m in summ.get("measurements") or []:
                ts = m.get("measurementTimestampGMT")
                if ts:
                    out.append(pd.to_datetime(ts, utc=True))  # без пояса — считается UTC
    return out


# ---------- API для бота и CLI ----------
def load_exports(paths):
    """Читает файлы. Возвращает {'weight': df, 'bp': df} (только распознанные) и список пропущенных."""
    found, skipped = {}, []
    for p in paths:
        kind, df = read_export(p)
        if kind is None:
            skipped.append(p)
            continue
        tz = WEIGHT_TZ if kind == "weight" else BP_TZ
        df["utc"] = (pd.to_datetime(df["time"])
                     .dt.tz_localize(tz, ambiguous="NaT", nonexistent="shift_forward").dt.tz_convert("UTC"))
        found[kind] = df
    return found, skipped


def plan(api, exports):
    """Какие измерения из выгрузок ещё не в Garmin: {'weight': df, 'bp': df}."""
    todo = {}
    if "weight" in exports:
        todo["weight"] = missing(exports["weight"], existing_weights(api, exports["weight"]))
    if "bp" in exports:
        todo["bp"] = missing(exports["bp"], existing_bp(api, exports["bp"]))
    return todo


def describe(kind, r):
    """Человекочитаемая строка измерения (без даты)."""
    if kind == "weight":
        return f"{r['Body weight(kg)']} кг, жир {r['Body fat(%)']}%"
    return f"{r['Systolic pressure']}/{r['Diastolic pressure']}, пульс {r['Pulse']}"


# Поля, которые не совсем совпадают по смыслу с Garmin (см. README → «Полезно знать»).
UPLOAD_LEAN_MASS = flag("UPLOAD_LEAN_MASS", True)        # сухая масса → «Масса скелетных мышц»
UPLOAD_VISCERAL_FAT = flag("UPLOAD_VISCERAL_FAT", True)  # индекс PICOOC, шкала не Garmin/Tanita


def upload(api, kind, r):
    if kind == "weight":
        weight, fat = float(r["Body weight(kg)"]), float(r["Body fat(%)"])
        extra = {}
        if UPLOAD_LEAN_MASS:
            # сухая масса = вес − жир, так же PICOOC пишет её в Health Connect
            extra["muscle_mass"] = round(weight * (100 - fat) / 100, 1)
        if UPLOAD_VISCERAL_FAT:
            extra["visceral_fat_rating"] = float(r["Visceral fat index"])
        api.add_body_composition(
            timestamp=r.utc.isoformat(),
            weight=weight,
            percent_fat=fat,
            percent_hydration=float(r["Water content(%)"]),
            bone_mass=float(r["Bone mass(kg)"]),
            bmi=float(r["BMI"]),
            **extra,
        )
    else:
        api.set_blood_pressure(
            systolic=int(r["Systolic pressure"]),
            diastolic=int(r["Diastolic pressure"]),
            pulse=int(r["Pulse"]),
            timestamp=r.utc.tz_convert(LOCAL_TZ).isoformat(),
            notes="",
        )
    time.sleep(0.5)



# ---------- CLI ----------
def main(argv=None) -> None:
    p = argparse.ArgumentParser(
        prog="upload",
        description="Загружает в Garmin Connect измерения из выгрузок PICOOC, которых там ещё нет. "
                    "Ничего не удаляет и не изменяет.")
    p.add_argument("files", nargs="*", type=pathlib.Path,
                   help="файлы выгрузок; без них берутся самые свежие из папки «Загрузки»")
    p.add_argument("--dry-run", action="store_true", help="только показать, что будет загружено")
    p.add_argument("--yes", "-y", action="store_true", help="не спрашивать подтверждение")
    a = p.parse_args(argv)

    paths = a.files or find_in_downloads()
    if not paths:
        sys.exit(f"Не нашёл выгрузок PICOOC в {DOWNLOADS}. Укажите файлы явно.")
    exports, skipped = load_exports(paths)
    for p in skipped:
        print(f"Пропускаю {p.name}: не похоже на выгрузку PICOOC")
    if not exports:
        sys.exit("В файлах нет выгрузок PICOOC (вес или давление) — формат не распознан.")
    for kind, df in exports.items():
        print(f"{LABEL[kind] + ':':10}{len(df)} измерений")

    try:
        api = connect()
    except Exception as e:
        sys.exit(f"Нет рабочих токенов Garmin ({e}). Выполните вход: signin")

    todo = plan(api, exports)
    print()
    for kind, df in todo.items():
        print(f"{LABEL[kind]} — новых измерений: {len(df)}")
        for _, r in df.iterrows():
            print(f"  {local(r.utc)}  {describe(kind, r)}")
    if not sum(len(df) for df in todo.values()):
        print("\nВсё уже в Garmin, загружать нечего.")
        return
    if a.dry_run:
        print("\n--dry-run: ничего не загружено.")
        return
    if not a.yes and input("\nЗагрузить в Garmin? [y/N] ").strip().lower() not in ("y", "д", "yes", "да"):
        print("Отменено.")
        return
    for kind, df in todo.items():
        for _, r in df.iterrows():
            upload(api, kind, r)
            print(f"  ✓ {LABEL[kind].lower()} {local(r.utc)}  {describe(kind, r)}")
    print("\nГотово.")


if __name__ == "__main__":
    main()
