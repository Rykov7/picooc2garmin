"""Удаляет из Garmin Connect ВСЕ взвешивания за период выгрузки веса PICOOC.

Период — от первого до последнего измерения в переданном файле (±1 день). В выгрузке
PICOOC всегда вся история, поэтому любая свежая выгрузка покрывает все годы. Удаляются
и записи не от PICOOC (ручные, с других весов), если они попали в этот период.

    .venv\\Scripts\\python.exe tools\\delete_weight.py "Health data file.xlsx"            # проверка
    .venv\\Scripts\\python.exe tools\\delete_weight.py "Health data file.xlsx" --apply    # удаление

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
if "weight" not in exports:
    sys.exit(f"{args[0]}: это не выгрузка веса PICOOC")

df = exports["weight"]
start = df["utc"].min().normalize() - pd.Timedelta(days=1)
end = df["utc"].max().normalize() + pd.Timedelta(days=1)
print(f"Период: {start:%d.%m.%Y} — {end:%d.%m.%Y}")

api = connect(interactive=True)
days = {}
for s, e in chunks(start, end, 365):
    for day in api.get_weigh_ins(s, e).get("dailyWeightSummaries") or []:
        n = len(day.get("allWeightMetrics") or [])
        if n:
            days[day["summaryDate"]] = n

for d, n in sorted(days.items()):
    print(f"{d}: {n}", "→ удаляю" if apply else "")
    if apply:
        api.delete_weigh_ins(d, delete_all=True)
        time.sleep(0.4)

total = sum(days.values())
print(f"\nВзвешиваний: {total}", "(удалены)" if apply else "(проверка, ничего не удалено; удалить — добавьте --apply)")
if apply:
    print("Теперь сделайте экспорт в PICOOC (или запустите upload) — не раньше, чем скрипт закончил работу.")
