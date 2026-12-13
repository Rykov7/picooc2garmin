"""Команды delete-weight и delete-bp: удаляют из Garmin Connect ВСЕ записи за период выгрузки PICOOC.

Нужны, чтобы переделать историю — например, перезагрузить её после появления нового поля.
Запускаются только вручную; сам бот (watcher) из Garmin ничего не удаляет.

    delete-weight                 # что будет удалено (выгрузка берётся из почты)
    delete-weight --apply         # удалить
    delete-weight --apply --reupload   # удалить и попросить бота загрузить всё заново
    delete-weight "Health data file.xlsx" --apply    # период из файла, без почты
"""
import argparse
import imaplib
import sys
import time

import pandas as pd

from .garmin import connect
from .sync import LOCAL_TZ, chunks, load_exports

LABEL = {"weight": "веса", "bp": "давления"}
PAUSE = 0.4   # между запросами на удаление, чтобы не упереться в лимиты Garmin


def period(df):
    """Первый и последний день выгрузки с запасом в сутки (часовые пояса)."""
    return (df["utc"].min().normalize() - pd.Timedelta(days=1),
            df["utc"].max().normalize() + pd.Timedelta(days=1))


def from_file(kind, path):
    exports, _ = load_exports([path])
    if kind not in exports:
        sys.exit(f"{path}: это не выгрузка {LABEL[kind]} PICOOC")
    return exports[kind]


def from_mailbox(kind):
    """Самое свежее письмо PICOOC с выгрузкой нужного типа. Возвращает (df, uid)."""
    from . import watcher as w   # читает IMAP_USER / IMAP_PASSWORD из окружения — они есть в контейнере

    with imaplib.IMAP4_SSL(w.HOST) as imap:
        imap.login(w.USER, w.PASSWORD)
        imap.select("INBOX", readonly=True)
        _, data = imap.uid("SEARCH", None, *w.criteria())
        for uid in reversed(data[0].split()):
            msg = w.fetch(imap, uid)
            if not w.allowed(w.text(msg["From"])):
                continue
            exports = w.exports_of(msg)
            if kind in exports:
                return exports[kind], uid
    sys.exit(f"В почте нет письма PICOOC с выгрузкой {LABEL[kind]}. Сделайте экспорт в приложении "
             "или передайте файл выгрузки аргументом.")


def mark_unread(uid):
    from . import watcher as w

    with imaplib.IMAP4_SSL(w.HOST) as imap:
        imap.login(w.USER, w.PASSWORD)
        imap.select("INBOX")
        imap.uid("STORE", uid, "-FLAGS", "\\Seen")


def delete_weight(api, start, end, apply, out=print, pause=PAUSE):
    """Удаляет взвешивания по одному: каждая запись — отдельная строка со своим временем."""
    found = []
    for s, e in chunks(start, end, 365):
        for day in api.get_weigh_ins(s, e).get("dailyWeightSummaries") or []:
            for m in day.get("allWeightMetrics") or []:
                found.append((m, m.get("calendarDate") or day["summaryDate"]))
    found.sort(key=lambda x: x[0].get("timestampGMT") or 0)
    for i, (m, day) in enumerate(found, 1):
        ts = m.get("timestampGMT")
        when = (pd.Timestamp(ts, unit="ms", tz="UTC").tz_convert(LOCAL_TZ).strftime("%d.%m.%Y %H:%M")
                if ts else day)
        grams = m.get("weight")
        what = f"{grams / 1000:.1f} кг" if grams else "?"
        out(f"[{i}/{len(found)}] {when}  {what}" + (" → удаляю" if apply else ""))
        if apply:
            api.delete_weigh_in(m["samplePk"], day)
            time.sleep(pause)
    return len(found)


def delete_bp(api, start, end, apply, out=print, pause=PAUSE):
    found = []
    for s, e in chunks(start, end, 90):
        for summ in api.get_blood_pressure(s, e).get("measurementSummaries") or []:
            for m in summ.get("measurements") or []:
                found.append((m, (m.get("measurementTimestampLocal") or summ.get("startDate"))[:10]))
    for i, (m, day) in enumerate(found, 1):
        local = m.get("measurementTimestampLocal")
        when = pd.Timestamp(local[:19]).strftime("%d.%m.%Y %H:%M") if local else day
        out(f"[{i}/{len(found)}] {when}  {m.get('systolic')}/{m.get('diastolic')}"
            + (" → удаляю" if apply else ""))
        if apply:
            api.delete_blood_pressure(m["version"], day)
            time.sleep(pause)
    return len(found)


def run(kind, argv=None):
    name = {"weight": "delete-weight", "bp": "delete-bp"}[kind]
    p = argparse.ArgumentParser(
        prog=name,
        description=f"Удаляет из Garmin Connect ВСЕ записи {LABEL[kind]} за период выгрузки PICOOC — "
                    "включая ручные и с других устройств. Без --apply только показывает, что удалит.")
    p.add_argument("file", nargs="?", help="файл выгрузки; без него берётся самое свежее письмо PICOOC из почты")
    p.add_argument("--apply", action="store_true", help="действительно удалить")
    p.add_argument("--reupload", action="store_true",
                   help="после удаления пометить письмо с выгрузкой непрочитанным — бот загрузит всё заново")
    a = p.parse_args(argv)
    if a.reupload and a.file:
        p.error("--reupload работает только с выгрузкой из почты (без файла)")

    if a.file:
        df, uid = from_file(kind, a.file), None
        print(f"Выгрузка: {a.file}")
    else:
        df, uid = from_mailbox(kind)
        print("Выгрузка: самое свежее письмо PICOOC в почте")
    start, end = period(df)
    print(f"Период: {start:%d.%m.%Y} — {end:%d.%m.%Y}, записей в выгрузке: {len(df)}")

    api = connect(interactive=True)
    total = (delete_weight if kind == "weight" else delete_bp)(api, start, end, a.apply)

    if not a.apply:
        print(f"\nВ Garmin записей {LABEL[kind]} за период: {total}. Ничего не удалено — это проверка.")
        print(f"Удалить: {name} --apply" + ("" if a.file else f"   (и сразу загрузить заново: {name} --apply --reupload)"))
        return
    print(f"\nУдалено записей {LABEL[kind]}: {total}")
    if a.reupload:
        mark_unread(uid)
        print("Письмо с выгрузкой помечено непрочитанным — бот загрузит данные заново при следующей проверке почты.")
    else:
        print("Чтобы загрузить данные заново, сделайте экспорт в PICOOC или пометьте письмо с выгрузкой непрочитанным.")


def main_weight():
    run("weight")


def main_bp():
    run("bp")
