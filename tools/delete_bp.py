"""Удаляет из Garmin Connect ВСЕ замеры давления за период выгрузки давления PICOOC.

Период — от первого до последнего измерения в переданном файле (±1 день). В выгрузке
PICOOC всегда вся история, поэтому любая свежая выгрузка покрывает все годы. Удаляются
и записи не от PICOOC (ручные, с других тонометров), если они попали в этот период.

    .venv\\Scripts\\python.exe tools\\delete_bp.py "Blood pressure data file.csv"            # проверка
    .venv\\Scripts\\python.exe tools\\delete_bp.py "Blood pressure data file.csv" --apply    # удаление

После удаления загрузите данные заново: windows\\upload.bat или новый экспорт в PICOOC.
"""
import sys
import time

import pandas as pd

from picooc2garmin.garmin import connect
from picooc2garmin.sync import chunks, load_exports

args = [a for a in sys.argv[1:] if not a.startswith("--")]
apply = "--apply" in sys.argv
if len(args) != 1:
    sys.exit(__doc__)
exports, _ = load_exports(args)
if "bp" not in exports:
    sys.exit(f"{args[0]}: это не выгрузка давления PICOOC")

df = exports["bp"]
start = df["utc"].min().normalize() - pd.Timedelta(days=1)
end = df["utc"].max().normalize() + pd.Timedelta(days=1)
print(f"Период: {start:%d.%m.%Y} — {end:%d.%m.%Y}")

api = connect(interactive=True)
n = 0
for s, e in chunks(start, end, 90):
    for summ in api.get_blood_pressure(s, e).get("measurementSummaries") or []:
        for m in summ.get("measurements") or []:
            day = (m.get("measurementTimestampLocal") or summ.get("startDate"))[:10]
            n += 1
            print(f"{m.get('measurementTimestampLocal', day)} {m.get('systolic')}/{m.get('diastolic')}",
                  "→ удаляю" if apply else "")
            if apply:
                api.delete_blood_pressure(m["version"], day)
                time.sleep(0.4)

print(f"\nЗамеров давления: {n}", "(удалены)" if apply else "(проверка, ничего не удалено; удалить — добавьте --apply)")
if apply:
    print("Теперь сделайте экспорт в PICOOC (или запустите upload) — не раньше, чем скрипт закончил работу.")
