#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Объединяет корпус 2020-2026 с добором 2010-2019 и строит лесной ML-поднабор."""
import csv
import importlib.util
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA = BASE / "данные"

spec = importlib.util.spec_from_file_location("otbor", BASE / "отобрать_статьи.py")
otbor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(otbor)

FIELDS = [
    "openalex_id", "doi", "title", "year", "publication_date", "type", "language",
    "journal", "publisher", "issn", "country_codes", "country_names",
    "first_country", "corresponding_country", "n_countries", "n_authors",
    "cited_by_count", "topic", "keywords", "is_oa", "oa_url", "landing_url",
    "abstract", "queries",
]


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def key(row):
    return row.get("doi") or row.get("openalex_id")


def save(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    old = read(DATA / "openalex_статьи.csv")
    new = read(DATA / "openalex_статьи_2010_2019.csv")

    merged = {}
    for row in old + new:
        k = key(row)
        if not k:
            continue
        if k not in merged:
            merged[k] = dict(row)
        else:
            names = set(merged[k].get("queries", "").split(";")) | set(row.get("queries", "").split(";"))
            merged[k]["queries"] = ";".join(sorted(name for name in names if name))

    rows = list(merged.values())
    rows.sort(key=lambda row: (row["year"], row["openalex_id"]))
    save(DATA / "openalex_статьи_2010_2026.csv", rows)

    rows_2025 = [row for row in rows if row["year"] in {str(year) for year in range(2010, 2026)}]
    save(DATA / "openalex_статьи_2010_2025.csv", rows_2025)

    forest_ml = [
        row for row in rows_2025
        if otbor.is_forest(row) and otbor.ML_TERMS.search(otbor.full_text(row)) and row["abstract"].strip()
    ]
    forest_ml.sort(key=lambda row: (row["year"], row["openalex_id"]))
    save(DATA / "openalex_статьи_лес_ML_2010_2025.csv", forest_ml)

    forest_ml_2026 = [
        row for row in rows
        if "2020" <= row["year"] <= "2026"
        and otbor.is_forest(row) and otbor.ML_TERMS.search(otbor.full_text(row)) and row["abstract"].strip()
    ]
    forest_ml_2026.sort(key=lambda row: (row["year"], row["openalex_id"]))
    save(DATA / "openalex_статьи_лес_ML.csv", forest_ml_2026)

    by_year = Counter(int(row["year"]) for row in rows_2025)
    by_year_ml = Counter(int(row["year"]) for row in forest_ml)
    print(f"Всего 2010-2025: {len(rows_2025)}")
    print(f"Лесной ML 2010-2025: {len(forest_ml)}")
    print("Год | корпус | лесной ML")
    for year in range(2010, 2026):
        print(f"{year} | {by_year.get(year, 0)} | {by_year_ml.get(year, 0)}")

    print("")
    print(f"Лесной ML 2020-2026: {len(forest_ml_2026)}")
    print("Контроль 2020-2025:", sum(by_year_ml.get(year, 0) for year in range(2020, 2026)), "(ожидалось 1636)")
    print("С DOI в лесном ML:", sum(1 for row in forest_ml if row["doi"]))
    print("С аффилиацией в лесном ML:", sum(1 for row in forest_ml if row["country_codes"]))
    print("С аннотацией в лесном ML:", sum(1 for row in forest_ml if row["abstract"]))


if __name__ == "__main__":
    main()
