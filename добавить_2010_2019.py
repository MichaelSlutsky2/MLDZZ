#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Добирает корпус OpenAlex за 2010-2019 теми же запросами, что и основной сбор."""
import csv
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import собрать_литературу as base

base.START_YEAR = 2010
base.END_YEAR = 2019
base.CACHE = base.DATA / "_кэш_openalex_2010_2019"
base.CACHE.mkdir(parents=True, exist_ok=True)
base.SLEEP = 2.0
base.MAX_PAGES = 80

FIELDS = [
    "openalex_id", "doi", "title", "year", "publication_date", "type", "language",
    "journal", "publisher", "issn", "country_codes", "country_names",
    "first_country", "corresponding_country", "n_countries", "n_authors",
    "cited_by_count", "topic", "keywords", "is_oa", "oa_url", "landing_url",
    "abstract", "queries",
]


def main():
    started = time.time()
    records = {}
    totals = {}
    for name, query in base.QUERIES.items():
        works, total = base.fetch_query(name, query)
        totals[name] = total
        for work in works:
            key = base.clean_doi(work.get("doi")) or base.clean_openalex_id(work.get("id"))
            if not key:
                continue
            if key not in records:
                row = base.build_row(work, name)
                row["queries"] = name
                row.pop("_query_names", None)
                records[key] = row
            else:
                names = set(records[key]["queries"].split(";"))
                names.add(name)
                records[key]["queries"] = ";".join(sorted(names))
        print(f"{name}: всего {total}, уникальных {len(records)}")

    rows = list(records.values())
    rows.sort(key=lambda row: (row["year"], row["openalex_id"]))
    output = base.DATA / "openalex_статьи_2010_2019.csv"
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    print("")
    print(f"Уникальных работ 2010-2019: {len(rows)}")
    print(f"С DOI: {sum(1 for row in rows if row['doi'])}")
    print(f"С аннотацией: {sum(1 for row in rows if row['abstract'])}")
    print(f"С аффилиацией: {sum(1 for row in rows if row['country_codes'])}")
    print(f"Файл: {output}")
    print(f"Время: {round(time.time() - started, 1)} с")
    print(f"Totals: {totals}")


if __name__ == "__main__":
    main()
