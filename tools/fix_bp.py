"""Удаляет из Garmin ВСЕ записи давления за период выгрузки PICOOC (вес не трогает).
После этого запустите picooc_to_garmin.bat — он заново загрузит давление с правильным временем.

    .venv\\Scripts\\python.exe fix_bp.py "Blood pressure data file.csv"            # проверка
    .venv\\Scripts\\python.exe fix_bp.py "Blood pressure data file.csv" --apply    # удаление
"""
import sys, time, getpass, pathlib
import pandas as pd
from garminconnect import Garmin

bp_file = [a for a in sys.argv[1:] if not a.startswith("--")][0]
apply = "--apply" in sys.argv

tokens = str(pathlib.Path("~/.garminconnect").expanduser())
try:
    api = Garmin(); api.login(tokens)
except Exception:
    api = Garmin(input("Garmin email: "), getpass.getpass("Password: "),
                 prompt_mfa=lambda: input("MFA code: "))
    api.login(tokens)

t = pd.to_datetime(pd.read_excel(bp_file, engine="openpyxl").iloc[:, 0])
start, end = t.min().normalize() - pd.Timedelta(days=1), t.max().normalize() + pd.Timedelta(days=1)
n = 0
s = start
while s <= end:
    e = min(s + pd.Timedelta(days=89), end)
    data = api.get_blood_pressure(s.strftime("%Y-%m-%d"), e.strftime("%Y-%m-%d"))
    for summ in data.get("measurementSummaries") or []:
        for m in summ.get("measurements") or []:
            day = (m.get("measurementTimestampLocal") or summ.get("startDate"))[:10]
            n += 1
            print(f"давление {m.get('measurementTimestampLocal', day)} {m.get('systolic')}/{m.get('diastolic')}",
                  "→ удаляю" if apply else "")
            if apply:
                api.delete_blood_pressure(m["version"], day)
                time.sleep(0.4)
    s = e + pd.Timedelta(days=1)
print(f"\nИтого записей давления: {n}", "(удалены)" if apply else "(проверка, ничего не удалено)")
