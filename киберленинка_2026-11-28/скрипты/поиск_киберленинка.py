#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Поиск российских работ по лесному ML в «КиберЛенинке».

Публичный API: POST https://cyberleninka.ru/api/search
Параметры: q, mode=articles, size, from.
Скрипт сохраняет сырые ответы, строит таблицу кандидатов и короткий список.
"""
import csv
import json
import os
import re
import time
import urllib.request
from datetime import date
from difflib import SequenceMatcher

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "данные")
OUT = os.path.join(DATA, "киберленинка_2026-11-28")
CORPUS = os.path.join(DATA, "openalex_статьи_лес_ML_2010_2025.csv")
os.makedirs(OUT, exist_ok=True)

API = "https://cyberleninka.ru/api/search"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"

QUERIES = [
    ("ml_forest", '"машинное обучение" лес'),
    ("remote_forest", '"дистанционное зондирование" лес'),
    ("fire_ml", '"лесные пожары" "машинное обучение"'),
    ("biomass_ml", 'биомасса лес "машинное обучение"'),
    ("cover_nn", '"лесной покров" "нейронные сети"'),
    ("crown", '"кроны деревьев"'),
    ("carbon_rs", 'углерод лес "спутниковые данные"'),
    ("interpret_nn", 'дешифрирование лес "нейронные сети"'),
    ("inventory_ml", 'таксация лес "машинное обучение"'),
    ("reforest_rs", 'лесовосстановление "дистанционное зондирование"'),
]

FOREST_RE = re.compile(
    r"лес|древостой|древес|крон[аы]|биомасс|углерод|пожар|гарь|гари|"
    r"лесовосстанов|дешифрир|таксац|лесопользован|лесхоз|лесничеств",
    re.I,
)
ML_RE = re.compile(
    r"машинн|нейросет|нейронн|глубок|случайн\w*\s+лес|опорных\s+вектор|"
    r"градиентн|бустинг|сверточн|свёрточн|трансформер|искусственн\w*\s+интеллект|"
    r"обучен|классификац|регресси|CNN|SVM|YOLO|U-Net|LSTM|Random\s+Forest|\bRF\b",
    re.I,
)
AGRI_RE = re.compile(
    r"почв|агро|сельск|растениевод|трактор|урожай|полев|зерн|пшениц|кукуруз|"
    r"удобрен|мелиорац|пастбищ|сенокос|садовод|виноград|картофел|свекл",
    re.I,
)
METHOD_RE = re.compile(
    r"нейросет|нейронн|глубок|сверточн|свёрточн|трансформер|случайн\w*\s+лес|"
    r"опорных\s+вектор|градиентн|бустинг|YOLO|U-Net|LSTM|CNN|SVM|Random\s+Forest",
    re.I,
)


def norm_title(s: str) -> str:
    s = (s or "").lower().replace("ё", "е")
    s = re.sub(r"[^\wа-я]+", " ", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip()


def strip_tags(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s or "").replace("&nbsp;", " ").strip()


def post_query(q: str, size: int = 50, from_: int = 0) -> dict:
    body = json.dumps({"q": q, "mode": "articles", "size": size, "from": from_}, ensure_ascii=False).encode()
    req = urllib.request.Request(
        API,
        data=body,
        headers={
            "Content-Type": "application/json",
            "User-Agent": UA,
            "Referer": "https://cyberleninka.ru/search",
            "X-Requested-With": "XMLHttpRequest",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def load_corpus():
    titles = {}
    with open(CORPUS, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            t = norm_title(row.get("title", ""))
            if t:
                titles[t] = row.get("doi", "")
    return titles


def in_corpus(title: str, corpus: dict) -> bool:
    t = norm_title(title)
    if not t:
        return False
    if t in corpus:
        return True
    # близкие названия: сравниваем с первыми 2500 (для скорости) по префиксу
    for ct in corpus:
        if abs(len(ct) - len(t)) > 25:
            continue
        if SequenceMatcher(None, t, ct).ratio() >= 0.94:
            return True
    return False


def main():
    today = date.today().isoformat()
    corpus = load_corpus()
    raw_files = []
    by_link = {}
    per_query = []
    for i, (label, q) in enumerate(QUERIES, 1):
        print(f"[{i}/{len(QUERIES)}] {label}: {q}")
        try:
            d = post_query(q)
        except Exception as e:
            print("  ОШИБКА:", e)
            per_query.append({"label": label, "query": q, "found": 0, "returned": 0, "error": str(e)})
            continue
        raw_path = os.path.join(OUT, f"raw_{i:02d}_{label}.json")
        json.dump(d, open(raw_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        raw_files.append(raw_path)
        arts = d.get("articles", [])
        per_query.append({"label": label, "query": q, "found": d.get("found", 0), "returned": len(arts), "error": ""})
        for a in arts:
            link = a.get("link", "")
            if not link:
                continue
            if link not in by_link:
                by_link[link] = {
                    "query": label,
                    "title": strip_tags(a.get("name", "")),
                    "annotation": strip_tags(a.get("annotation", "")),
                    "authors": "; ".join(a.get("authors") or []),
                    "year": a.get("year", ""),
                    "journal": a.get("journal", ""),
                    "link": "https://cyberleninka.ru" + link,
                }
        time.sleep(1.5)

    rows = []
    for link, a in by_link.items():
        year = str(a.get("year", ""))
        title = a.get("title", "")
        ann = a.get("annotation", "")
        text = title + " " + ann
        forest = bool(FOREST_RE.search(text))
        ml = bool(ML_RE.search(text))
        agri = bool(AGRI_RE.search(text))
        method = bool(METHOD_RE.search(text))
        try:
            y = int(year)
        except ValueError:
            y = 0
        if not (2010 <= y <= 2025):
            continue
        if not (forest and ml):
            continue
        oc = in_corpus(title, corpus)
        score = 0
        score += 3 if FOREST_RE.search(title) else 0
        score += 3 if ML_RE.search(title) else 0
        score += 1 if FOREST_RE.search(ann) else 0
        score += 1 if ML_RE.search(ann) else 0
        score += 1 if method else 0
        score += 1 if y >= 2020 else 0
        score -= 2 if (agri and not FOREST_RE.search(title)) else 0
        score -= 5 if oc else 0
        rows.append({
            "score": score,
            "in_openalex": "да" if oc else "нет",
            "year": y,
            "title": title,
            "authors": a.get("authors", ""),
            "journal": a.get("journal", ""),
            "link": a.get("link", ""),
            "annotation": ann,
            "forest_in_title": "да" if FOREST_RE.search(title) else "нет",
            "ml_in_title": "да" if ML_RE.search(title) else "нет",
            "agri_or_soil": "да" if agri else "нет",
            "query": a.get("query", ""),
        })

    rows.sort(key=lambda r: (r["score"], r["year"]), reverse=True)
    csv_path = os.path.join(OUT, f"кандидаты_{today}.csv")
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["score"])
        w.writeheader()
        w.writerows(rows)

    short = [r for r in rows if r["in_openalex"] == "нет" and r["score"] >= 3]
    short_path = os.path.join(OUT, f"короткий_список_{today}.csv")
    with open(short_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(short[0].keys()) if short else ["score"])
        w.writeheader()
        w.writerows(short)

    log_path = os.path.join(OUT, f"лог_поиска_{today}.md")
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(f"# Поиск в «КиберЛенинке», {today}\n\n")
        f.write("API: `POST https://cyberleninka.ru/api/search`, `mode=articles`, `size=50`, `from=0`.\n\n")
        f.write("## Запросы\n\n")
        for p in per_query:
            f.write(f"- `{p['query']}` — найдено {p['found']}, получено {p['returned']}" + (f", ошибка: {p['error']}" if p["error"] else "") + "\n")
        f.write("\n## Отбор\n\n")
        f.write("- годы 2010–2025;\n")
        f.write("- в названии или аннотации есть лесные термины и термины ML;\n")
        f.write("- дубликаты по ссылке удалены;\n")
        f.write("- совпадения с корпусом OpenAlex помечены `in_openalex=да` и исключены из короткого списка;\n")
        f.write("- короткий список: `in_openalex=нет`, score ≥ 3.\n")
        f.write(f"\nВсего уникальных ссылок: {len(by_link)}; после фильтра: {len(rows)}; в коротком списке: {len(short)}.\n")

    print("\n=== ИТОГО ===")
    for p in per_query:
        print(f"{p['label']:14s} found={p['found']:>5} returned={p['returned']:>3} {p['error']}")
    print(f"уникальных ссылок: {len(by_link)}")
    print(f"после фильтра: {len(rows)}")
    print(f"в коротком списке: {len(short)}")
    print(f"CSV: {csv_path}")
    print(f"шортлист: {short_path}")
    print(f"лог: {log_path}")
    print("\n=== ТОП-25 КОРОТКОГО СПИСКА ===")
    for r in short[:25]:
        print(f"{r['score']:2d} | {r['year']} | {r['title'][:95]} | {r['journal'][:50]}")


if __name__ == "__main__":
    main()
