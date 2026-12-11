"""Picooc → Garmin Connect: загружает в Garmin только те измерения веса и давления,
которых там ещё нет.

Установка (один раз):
    python -m pip install --upgrade garminconnect curl_cffi pandas openpyxl

Запуск:
    python picooc_to_garmin.py                  # сам найдёт свежие выгрузки в «Загрузках»
    python picooc_to_garmin.py "файл1" "файл2"  # или укажите файлы явно
    python picooc_to_garmin.py --dry-run        # только показать, что будет загружено
    python picooc_to_garmin.py --yes            # без вопроса «Загрузить?»

Логика:
  * Время веса Picooc выгружает по UTC+8 (Китай), а давления — по местному
    (московскому) времени; скрипт переводит оба в реальное.
  * Из Garmin читаются все записи за период выгрузки; измерение считается уже
    загруженным, если в Garmin есть запись с тем же временем (±2 мин).
  * Вес загружается с составом тела (жир, вода, кости, висцеральный жир, BMR, ИМТ),
    без метаболического возраста — его Garmin показывает некорректно.
  * Скрипт ничего не удаляет и не изменяет, только добавляет недостающее.
"""
import sys, time, getpass, pathlib, warnings, datetime as dt
import pandas as pd

# выгрузки Picooc без стилей — openpyxl каждый раз предупреждает об этом, шум в логе
warnings.filterwarnings("ignore", message="Workbook contains no default style", module="openpyxl")
from garminconnect import Garmin

from zoneinfo import ZoneInfo
import os
WEIGHT_TZ = dt.timezone(dt.timedelta(hours=8))           # весы: время по Китаю (UTC+8)
try:
    LOCAL_TZ = ZoneInfo(os.environ.get("TZ") or "Europe/Moscow")
except Exception:  # на Windows без пакета tzdata
    LOCAL_TZ = dt.timezone(dt.timedelta(hours=3))
BP_TZ = LOCAL_TZ                                         # тонометр: местное время телефона
TOLERANCE = pd.Timedelta(minutes=2)
DOWNLOADS = pathlib.Path.home() / "Downloads"

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DRY = "--dry-run" in sys.argv
YES = "--yes" in sys.argv
QUIET = "--quiet" in sys.argv   # для бота: печатать только загруженные измерения
say = (lambda *a, **k: None) if QUIET else print


# ---------- файлы ----------
def newest(pattern):
    files = sorted(DOWNLOADS.glob(pattern), key=lambda p: p.stat().st_mtime)
    return files[-1] if files else None

paths = [pathlib.Path(a) for a in args] or [
    p for p in (newest("Health data file*"), newest("Blood pressure data file*")) if p
]
if not paths:
    sys.exit(f"Не нашёл выгрузок Picooc в {DOWNLOADS}. Укажите файлы явно.")

weight_df = bp_df = None
for p in paths:
    df = pd.read_excel(p, engine="openpyxl")  # Picooc отдаёт xlsx, даже если файл .csv
    is_weight = "Body weight(kg)" in df.columns
    tz = WEIGHT_TZ if is_weight else BP_TZ
    df["utc"] = pd.to_datetime(df["time"]).dt.tz_localize(tz, ambiguous="NaT", nonexistent="shift_forward").dt.tz_convert("UTC")
    if is_weight:
        weight_df = df
        say(f"Вес:      {p.name} — {len(df)} измерений")
    elif "Systolic pressure" in df.columns:
        bp_df = df
        say(f"Давление: {p.name} — {len(df)} измерений")
    else:
        say(f"Пропускаю {p.name}: не похоже на выгрузку Picooc")


# ---------- Garmin ----------
import os
tokens = os.environ.get("GARMIN_TOKENS") or str(pathlib.Path("~/.garminconnect").expanduser())
try:
    api = Garmin()
    api.login(tokens)
except Exception as e:
    if not sys.stdin.isatty():
        sys.exit(f"Нет рабочих токенов Garmin ({e}). Выполните вход: python login.py")
    api = Garmin(input("Garmin email: "), getpass.getpass("Password: "),
                 prompt_mfa=lambda: input("MFA code: "))
    api.login(tokens)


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


def existing_weights(df):
    start = df["utc"].min().normalize() - pd.Timedelta(days=1)
    end = df["utc"].max().normalize() + pd.Timedelta(days=1)
    out = []
    for s, e in chunks(start, end, 365):
        for day in api.get_weigh_ins(s, e).get("dailyWeightSummaries") or []:
            for m in day.get("allWeightMetrics") or []:
                if m.get("timestampGMT"):
                    out.append(pd.Timestamp(m["timestampGMT"], unit="ms", tz="UTC"))
    return out


def existing_bp(df):
    start = df["utc"].min().normalize() - pd.Timedelta(days=1)
    end = df["utc"].max().normalize() + pd.Timedelta(days=1)
    out = []
    for s, e in chunks(start, end, 90):
        for summ in api.get_blood_pressure(s, e).get("measurementSummaries") or []:
            for m in summ.get("measurements") or []:
                ts = m.get("measurementTimestampGMT")
                if ts:
                    out.append(pd.Timestamp(ts).tz_localize("UTC") if pd.Timestamp(ts).tzinfo is None
                               else pd.Timestamp(ts).tz_convert("UTC"))
    return out


todo_w = missing(weight_df, existing_weights(weight_df)) if weight_df is not None else None
todo_bp = missing(bp_df, existing_bp(bp_df)) if bp_df is not None else None

def local(t):
    return t.tz_convert(LOCAL_TZ).strftime("%d.%m.%Y %H:%M")

say()
if todo_w is not None:
    say(f"Вес — новых измерений: {len(todo_w)}")
    for _, r in todo_w.iterrows():
        say(f"  {local(r.utc)}  {r['Body weight(kg)']} кг, жир {r['Body fat(%)']}%")
if todo_bp is not None:
    say(f"Давление — новых измерений: {len(todo_bp)}")
    for _, r in todo_bp.iterrows():
        say(f"  {local(r.utc)}  {r['Systolic pressure']}/{r['Diastolic pressure']}, пульс {r['Pulse']}")

total = (0 if todo_w is None else len(todo_w)) + (0 if todo_bp is None else len(todo_bp))
if total == 0:
    say("\nВсё уже в Garmin, загружать нечего."); sys.exit(0)
if DRY:
    print("\n--dry-run: ничего не загружено."); sys.exit(0)
if not YES and input("\nЗагрузить в Garmin? [y/N] ").strip().lower() not in ("y", "д", "yes", "да"):
    print("Отменено."); sys.exit(0)


# ---------- загрузка ----------
for _, r in (todo_w if todo_w is not None else pd.DataFrame()).iterrows():
    api.add_body_composition(
        timestamp=r.utc.isoformat(),
        weight=float(r["Body weight(kg)"]),
        percent_fat=float(r["Body fat(%)"]),
        percent_hydration=float(r["Water content(%)"]),
        bone_mass=float(r["Bone mass(kg)"]),
        basal_met=float(r["BMR(kcal)"]),
        visceral_fat_rating=float(r["Visceral fat index"]),
        bmi=float(r["BMI"]),
    )
    print(f"  ✓ вес {local(r.utc)}  {r['Body weight(kg)']} кг, жир {r['Body fat(%)']}%")
    time.sleep(0.5)

for _, r in (todo_bp if todo_bp is not None else pd.DataFrame()).iterrows():
    api.set_blood_pressure(
        systolic=int(r["Systolic pressure"]),
        diastolic=int(r["Diastolic pressure"]),
        pulse=int(r["Pulse"]),
        timestamp=r.utc.tz_convert(LOCAL_TZ).isoformat(),
        notes="",
    )
    print(f"  ✓ давление {local(r.utc)}  {r['Systolic pressure']}/{r['Diastolic pressure']}, пульс {r['Pulse']}")
    time.sleep(0.5)

say("\nГотово.")
