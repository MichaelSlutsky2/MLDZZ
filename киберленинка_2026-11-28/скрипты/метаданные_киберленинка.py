#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Метаданные выбранных работ «КиберЛенинки» для российского дополнения."""
import csv
import json
import os
import re
import time
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, "данные", "киберленинка_2026-11-28")
SHORT = os.path.join(RAW, "короткий_список_строгий_2026-11-28.csv")
OUT = os.path.join(RAW, "выбранные_работы_2026-11-28.csv")
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"

SELECTED = [
    "Таксационно-дешифровочные показатели",
    "Модели и методы глубокого обучения",
    "Сравнительный анализ нейросетевых моделей",
    "НЕЙРОСЕТЕВАЯ МОДЕЛЬ ДЛЯ СЕГМЕНТАЦИИ",
    "ПРИМЕНЕНИЕ НЕЙРОННЫХ СЕТЕЙ ГЛУБОКОГО ОБУЧЕНИЯ",
    "Автоматическое определение лесных пород",
    "Применение алгоритма Random Forest для анализа динамики",
    "ИССЛЕДОВАНИЕ МЕТОДОВ И ОБРАБОТКА БАЗ ДАННЫХ О БИОМАССЕ ЛЕСОВ ЕВРАЗИИ. ЧАСТЬ 1",
    "Оценка повреждений темнохвойных лесов",
    "Современные тенденции развития лесотаксационного",
    "Выделение леса на космических снимках",
    "Методика пошаговой классификации",
    'АЛГОРИТМ "ДЕРЕВО РЕШЕНИЙ"',
    "Помехоустойчивость модели полносверточной",
    "Совершенствование методологии дистанционного мониторинга пожарной опасности",
    "Применение методов машинного обучения для предварительного анализа данных о лесных пожарах Республики Бурятия",
    "Исследование взаимосвязи толщины лесной подстилки",
    "Оценка масштабов лесных пожаров в Сибири",
    "МЕТОДЫ ОБНАРУЖЕНИЯ И КЛАССИФИКАЦИИ ДЛЯ РАЗРАБОТКИ ПРОГРАММНО-АППАРАТНОГО КОМПЛЕКСА",
    "РАЗРАБОТКА СИСТЕМЫ РАННЕГО ОБНАРУЖЕНИЯ ЛЕСНЫХ ПОЖАРОВ",
]


def meta(html: str, name: str):
    vals = re.findall(r'<meta\s+name="' + re.escape(name) + r'"\s+content="([^"]*)"', html, re.I)
    if not vals:
        vals = re.findall(r'<meta\s+content="([^"]*)"\s+name="' + re.escape(name) + r'"', html, re.I)
    return [v.strip() for v in vals]


def main():
    rows = list(csv.DictReader(open(SHORT, encoding="utf-8-sig")))
    selected = []
    used = set()
    for needle in SELECTED:
        found = None
        for i, r in enumerate(rows):
            if i in used:
                continue
            if needle.lower() in r["title"].lower():
                found = (i, r)
                break
        if not found:
            print("НЕ НАЙДЕНО:", needle)
            continue
        i, r = found
        used.add(i)
        selected.append(r)
    print("выбрано:", len(selected))

    out = []
    for n, r in enumerate(selected, 1):
        print(f"[{n}/{len(selected)}] {r['title'][:80]}")
        try:
            req = urllib.request.Request(r["link"], headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as resp:
                html = resp.read().decode("utf-8", "ignore")
        except Exception as e:
            print("  ОШИБКА:", e)
            out.append({**r, "meta_error": str(e)})
            continue
        authors = meta(html, "citation_author")
        doi = (meta(html, "citation_doi") or [""])[0]
        year = (meta(html, "citation_publication_date") or [r["year"]])[0]
        journal = (meta(html, "citation_journal_title") or [r["journal"]])[0]
        issue = (meta(html, "citation_issue") or [""])[0]
        volume = (meta(html, "citation_volume") or [""])[0]
        firstpage = (meta(html, "citation_firstpage") or [""])[0]
        lastpage = (meta(html, "citation_lastpage") or [""])[0]
        issn = (meta(html, "citation_issn") or [""])[0]
        keywords = (meta(html, "citation_keywords") or [""])[0]
        description = (meta(html, "description") or [r["annotation"]])[0]
        row = {
            "n": n,
            "title": (meta(html, "citation_title") or [r["title"]])[0],
            "authors": "; ".join(authors) if authors else r["authors"],
            "year": year,
            "journal": journal,
            "volume": volume,
            "issue": issue,
            "pages": f"{firstpage}-{lastpage}" if firstpage and lastpage else "",
            "issn": issn,
            "doi": doi,
            "keywords": keywords,
            "annotation": description,
            "link": r["link"],
            "in_openalex_by_title": r["in_openalex"],
            "query": r["query"],
            "meta_error": "",
        }
        out.append(row)
        time.sleep(1.2)

    with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    print("CSV:", OUT)
    print("\n=== ВЫБРАННЫЕ ===")
    for r in out:
        print(f"{r['n']:2d} | {r['year']} | {r['title'][:90]} | {r['journal'][:55]} | DOI={r['doi']}")


if __name__ == "__main__":
    main()
