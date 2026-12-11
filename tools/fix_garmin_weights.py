"""Удаляет из Garmin Connect ранее импортированные записи веса и давления,
чтобы потом загрузить исправленные FIT-файлы (верное время, без метаболического возраста).

Установка:  pip install --upgrade garminconnect curl_cffi pandas openpyxl
Проверка:   python fix_garmin_weights.py Health_data_file.xlsx Blood_pressure_data_file.csv
Удаление:   python fix_garmin_weights.py Health_data_file.xlsx Blood_pressure_data_file.csv --apply

Без --apply ничего не удаляется, только печатается, что будет удалено.
Вес: удаляются ВСЕ записи за дни, где есть взвешивание Picooc (вместе с ручными дублями).
Давление: удаляются ВСЕ записи в диапазоне дат выгрузки Picooc (вместе с ручными дублями).
"""
import sys, time, getpass, pathlib
import pandas as pd
from garminconnect import Garmin

weight_file, bp_file = sys.argv[1], sys.argv[2]
apply = "--apply" in sys.argv

def picooc_times(path):
    # Picooc отдаёт xlsx, даже если файл называется .csv
    return pd.to_datetime(pd.read_excel(path, engine="openpyxl").iloc[:, 0])

tokens = str(pathlib.Path("~/.garminconnect").expanduser())
try:
    api = Garmin()
    api.login(tokens)          # повторный запуск — по сохранённым токенам
except Exception:
    api = Garmin(input("Garmin email: "), getpass.getpass("Password: "),
                 prompt_mfa=lambda: input("MFA code: "))
    api.login(tokens)          # токены сохранятся сюда

# --- Вес ---
w_dates = sorted(set(picooc_times(weight_file).dt.strftime("%Y-%m-%d")))
w_total = 0
for d in w_dates:
    n = len(api.get_daily_weigh_ins(d).get("dateWeightList") or [])
    if not n:
        continue
    w_total += n
    print(f"вес {d}: {n}", "→ удаляю" if apply else "")
    if apply:
        api.delete_weigh_ins(d, delete_all=True)
        time.sleep(0.4)

# --- Давление ---
bp = picooc_times(bp_file)
start = (bp.min() - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
end = (bp.max() + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
bp_total = 0
for s in pd.date_range(start, end, freq="90D"):
    e = min(s + pd.Timedelta(days=89), pd.Timestamp(end))
    data = api.get_blood_pressure(s.strftime("%Y-%m-%d"), e.strftime("%Y-%m-%d"))
    for summ in data.get("measurementSummaries") or []:
        for m in summ.get("measurements") or []:
            day = (m.get("measurementTimestampLocal") or summ.get("startDate"))[:10]
            bp_total += 1
            print(f"давление {day} {m.get('systolic')}/{m.get('diastolic')}",
                  "→ удаляю" if apply else "")
            if apply:
                api.delete_blood_pressure(m["version"], day)
                time.sleep(0.4)

status = "удалены" if apply else "dry run, ничего не удалено"
print(f"\nИтого: вес {w_total}, давление {bp_total} ({status})")
