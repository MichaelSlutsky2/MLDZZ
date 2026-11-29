#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Строгий отбор кандидатов из сырых ответов «КиберЛенинки»."""
import csv
import glob
import json
import os
import re
from difflib import SequenceMatcher

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "данные")
RAW = os.path.join(DATA, "киберленинка_2026-11-28")
CORPUS = os.path.join(DATA, "openalex_статьи_лес_ML_2010_2025.csv")

FOREST_RE = re.compile(
    r"лес|древостой|древес|крон[аы]|биомасс|углерод|пожар|гарь|гари|"
    r"лесовосстанов|дешифрир|таксац|лесопользован|лесхоз|лесничеств|"
    r"обезлес|рубк|усыхание|поврежден|вредител",
    re.I,
)
STRONG_FOREST_RE = re.compile(
    r"лесной\s+покров|лесные\s+ресурсы|лесовосстанов|дешифрирован|таксац|"
    r"кроны\s+дерев|лесные\s+пожар|биомасс\w*\s+лес|углерод\w*\s+лес|"
    r"обезлес|рубк|древостой|лесн\w*\s+экосистем",
    re.I,
)
ML_RE = re.compile(
    r"машинн|нейросет|нейронн|глубок|случайн\w*\s+лес|опорных\s+вектор|"
    r"градиентн|бустинг|сверточн|свёрточн|трансформер|искусственн\w*\s+интеллект|"
    r"обучен|классификац|регресси|CNN|SVM|YOLO|U-Net|LSTM|Random\s+Forest|\bRF\b",
    re.I,
)
RS_RE = re.compile(
    r"дистанционн|спутников|космическ|снимк|зондирован|аэро|БПЛА|дрон|"
    r"LiDAR|Sentinel|Landsat|ГИС|картограф|мониторинг",
    re.I,
)
TASK_RE = re.compile(
    r"пожар|биомасс|углерод|лесной\s+покров|кроны|дешифрирован|таксац|"
    r"лесовосстанов|рубк|обезлес|поврежден|усыхание|вредител|классификац\w*\s+лес",
    re.I,
)
NONFOREST_RE = re.compile(
    r"медицин|пациент|экстракорпоральн|экономическ|безопасност|авиационн|"
    r"специалист|треск|рыб|почв|агро|сельск|трактор|урожай|полев|зерн|"
    r"пшениц|кукуруз|удобрен|мелиорац|пастбищ|сенокос|садовод|виноград|"
    r"картофел|свекл|грунт|транспорт|дорог",
    re.I,
)


def norm_title(s: str) -> str:
    s = (s or "").lower().replace("ё", "е")
    s = re.sub(r"[^\wа-я]+", " ", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip()


def strip_tags(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s or "").replace("&nbsp;", " ").strip()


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
    for ct in corpus:
        if abs(len(ct) - len(t)) > 30:
            continue
        if SequenceMatcher(None, t, ct).ratio() >= 0.95:
            return True
    return False


def main():
    corpus = load_corpus()
    by_link = {}
    for path in sorted(glob.glob(os.path.join(RAW, "raw_*.json"))):
        d = json.load(open(path, encoding="utf-8"))
        label = os.path.basename(path).replace("raw_", "").replace(".json", "")
        for a in d.get("articles", []):
            link = a.get("link", "")
            if not link or link in by_link:
                continue
            by_link[link] = {
                "query": label,
                "title": strip_tags(a.get("name", "")),
                "annotation": strip_tags(a.get("annotation", "")),
                "authors": "; ".join(a.get("authors") or []),
                "year": a.get("year", ""),
                "journal": a.get("journal", ""),
                "link": "https://cyberleninka.ru" + link,
            }

    rows = []
    for a in by_link.values():
        year = str(a.get("year", ""))
        try:
            y = int(year)
        except ValueError:
            y = 0
        if not (2010 <= y <= 2025):
            continue
        title = a["title"]
        ann = a["annotation"]
        text = title + " " + ann
        forest_text = re.sub(r"случайн\w*\s+лес\w*", " ", text, flags=re.I)
        forest_text = re.sub(r"random\s*forest", " ", forest_text, flags=re.I)
        forest = bool(FOREST_RE.search(forest_text))
        ml = bool(ML_RE.search(text))
        rs = bool(RS_RE.search(text))
        task = bool(TASK_RE.search(text))
        strong_title = bool(STRONG_FOREST_RE.search(title))
        nonforest_title = bool(NONFOREST_RE.search(title))
        if not forest or not ml:
            continue
        if not (rs or task):
            continue
        if nonforest_title and not strong_title:
            continue
        oc = in_corpus(title, corpus)
        score = 0
        score += 3 if FOREST_RE.search(forest_text[:len(title)]) else 0
        score += 3 if ML_RE.search(title) else 0
        score += 2 if RS_RE.search(title) else 0
        score += 2 if strong_title else 0
        score += 1 if FOREST_RE.search(ann) else 0
        score += 1 if ML_RE.search(ann) else 0
        score += 1 if y >= 2020 else 0
        score -= 5 if oc else 0
        rows.append({
            "score": score,
            "in_openalex": "да" if oc else "нет",
            "year": y,
            "title": title,
            "authors": a["authors"],
            "journal": a["journal"],
            "link": a["link"],
            "annotation": ann,
            "forest_in_title": "да" if FOREST_RE.search(forest_text[:len(title)]) else "нет",
            "ml_in_title": "да" if ML_RE.search(title) else "нет",
            "rs_or_task_in_title": "да" if (RS_RE.search(title) or TASK_RE.search(title)) else "нет",
            "nonforest_title": "да" if nonforest_title else "нет",
            "query": a["query"],
        })

    rows.sort(key=lambda r: (r["score"], r["year"]), reverse=True)
    csv_path = os.path.join(RAW, "кандидаты_строгие_2026-11-28.csv")
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["score"])
        w.writeheader()
        w.writerows(rows)

    short = [r for r in rows if r["in_openalex"] == "нет" and r["score"] >= 6]
    short_path = os.path.join(RAW, "короткий_список_строгий_2026-11-28.csv")
    with open(short_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(short[0].keys()) if short else ["score"])
        w.writeheader()
        w.writerows(short)

    print(f"уникальных ссылок: {len(by_link)}")
    print(f"после строгого фильтра: {len(rows)}")
    print(f"в коротком списке: {len(short)}")
    print(f"CSV: {csv_path}")
    print(f"шортлист: {short_path}")
    print("\n=== ТОП-40 ===")
    for r in short[:40]:
        print(f"{r['score']:2d} | {r['year']} | {r['title'][:105]} | {r['journal'][:45]}")


if __name__ == "__main__":
    main()
