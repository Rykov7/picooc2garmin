"""Синтетические выгрузки PICOOC в том же формате, что и настоящие (личные выгрузки в git не кладём)."""
import openpyxl

WEIGHT_HEADERS = {
    "en": ["Measurement time", "Body weight(kg)", "Body fat(%)", "Visceral fat index", "Muscles(%)",
           "Protein(%)", "Water content(%)", "Metabolic age", "Bone mass(kg)", "BMR(kcal)", "BMI"],
    "ru": ["Время измерения", "Вес(кг)", "Жир(%)", "Индекс висцерального жира", "Мышцы(%)",
           "Белок(%)", "Вода(%)", "Метаболический возраст", "Костная масса(кг)", "СООВ(ккал)", "ИМТ"],
}
BP_HEADERS = {
    "en": ["Measurement time", "Systolic pressure", "Diastolic pressure", "Pulse", "Arrhythmia"],
    "ru": ["Время измерения", "Систолическое давление", "Диастолическое давление", "Пульс", "Аритмия"],
}

# Время весов — по UTC+8, как в настоящих выгрузках
WEIGHT_ROWS = [
    ["2026-12-12 03:38:53", 75.7, 22.0, 7, 73.9, 19.0, 54.9, 35, 3.1, 1710, 23.6],
    ["2026-06-29 14:45:00", 76.2, 20.7, 7, 75.1, 18.7, 56.4, 35, 3.2, 1718, 23.8],
]
# Время давления — местное (TZ)
BP_ROWS = [
    ["2026-12-07 11:34:56", 125, 82, 64, "No"],
    ["2026-11-30 09:10:00", 118, 76, 58, "No"],
]


def _write(path, headers, rows):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(headers)
    for r in rows:
        ws.append(r)
    wb.save(path)
    return path


def make_weight(path, lang="en", rows=None):
    return _write(path, WEIGHT_HEADERS[lang], rows or WEIGHT_ROWS)


def make_bp(path, lang="en", rows=None):
    return _write(path, BP_HEADERS[lang], rows or BP_ROWS)
