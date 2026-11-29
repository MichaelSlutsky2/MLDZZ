#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Расчёты для шаблона статьи: лесной ML в ДЗЗ, 2010-2025."""
import csv
import json
import math
import os
import re
from collections import Counter, OrderedDict

from babel import Locale

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "данные", "openalex_статьи_лес_ML_2010_2025.csv")
CORPUS = os.path.join(BASE, "данные", "openalex_статьи_2010_2025.csv")
OUT = os.path.join(BASE, "данные", "эволюция_2010_2025")
os.makedirs(OUT, exist_ok=True)

YEARS = [str(year) for year in range(2010, 2026)]
PERIODS = OrderedDict([
    ("2010-2014", [str(year) for year in range(2010, 2015)]),
    ("2015-2019", [str(year) for year in range(2015, 2020)]),
    ("2020-2025", [str(year) for year in range(2020, 2026)]),
])
LOCALE = Locale("ru")

FAMILIES = OrderedDict([
    ("RF", r"\brandom\s*forests?\b"),
    ("SVM", r"\bsvm\b|support vector"),
    ("GBM/XGBoost", r"xgboost|\bxgb\b|lightgbm|catboost|gradient boost|boosted regression"),
    ("kNN", r"\bknn\b|k-nearest|nearest neighbo"),
    ("регрессии", r"logistic regression|linear regression|multiple linear regression|ridge regression|lasso"),
    ("ANN/MLP", r"\bann\b|\bmlp\b|artificial neural|multilayer perceptron|backpropagation|feedforward|bp neural"),
    ("CNN", r"(?<![\w-])cnn\b|convolutional neural"),
    ("U-Net", r"u-?net"),
    ("DeepLab", r"deeplab"),
    ("YOLO/R-CNN (детекция)", r"\byolo|faster r-?cnn|mask r-?cnn|\br-?cnn\b|rcnn"),
    ("LSTM/RNN", r"lstm|\brnn\b|recurrent neural|\bgru\b|gated recurrent|bilstm"),
    ("перенос обучения", r"transfer learning|fine-tun|fine-tuning"),
    ("трансформеры", r"transformer"),
    ("фунд. модели", r"foundation model|satmae|prithvi|alphaearth"),
    ("GAN", r"\bgan\b|generative adversarial"),
    ("PointNet", r"pointnet"),
    ("ансамбли", r"ensemble|stacking|blending|bagging"),
])
CONTRAST = OrderedDict([
    ("CA-Markov/LCM", r"ca-?markov|cellular automata|\blcm\b|molusce|land change modeler"),
])
EXTRA = OrderedDict([
    ("углерод/биомасса", r"carbon|biomass"),
    ("прогноз/сценарии", r"forecast|projection|scenario|ca-ann|lcm|molusce|cnn-lstm"),
    ("валидация/неопределённость", r"validation|accuracy|uncertainty|conformal"),
    ("Google Earth Engine", r"google earth engine|\bgee\b"),
    ("SAR/LiDAR", r"lidar|\bsar\b|sentinel-1|radar|gedi|biomass mission"),
    ("временные ряды", r"time series|temporal|multi-temporal|landsat archive"),
    ("самоконтролируемое обучение", r"self-supervised"),
])
SUPER = OrderedDict([
    ("Классический ML", ["RF", "SVM", "GBM/XGBoost", "kNN", "регрессии"]),
    ("Классические нейросети", ["ANN/MLP"]),
    ("Глубокое обучение", ["CNN", "U-Net", "DeepLab", "YOLO/R-CNN (детекция)", "PointNet"]),
    ("Трансформеры и перенос", ["трансформеры", "фунд. модели", "перенос обучения"]),
    ("Ансамбли", ["ансамбли"]),
])
COVER = r"forest cover|land cover|land use|lulc"
TASKS = OrderedDict([
    ("покров/землепользование", COVER),
    ("классификация/mapping", r"classification|mapping"),
    ("биомасса/углерод", r"biomass|carbon|\bagb\b|aboveground|carbon stock"),
    ("пожары", r"\bfire|burn|wildfire"),
    ("повреждения", r"disturbance|damage|pest|disease|windthrow|bark beetle|mortality|insect"),
    ("детекция крон", r"crown|individual tree|tree detection|tree counting|tree count"),
    ("видовой состав", r"species"),
    ("прогноз", r"forecast|future|projection|scenario|simulat"),
])
DATA_SRC = OrderedDict([
    ("Sentinel", r"sentinel"),
    ("Landsat", r"landsat"),
    ("SAR", r"\bsar\b|radar|sentinel-1|palsar|radarsat|\balos\b"),
    ("LiDAR", r"lidar|gedi|icesat|laser scanning|\bals\b"),
    ("БПЛА", r"uav|drone|unmanned aerial"),
    ("GEE", r"google earth engine"),
])


def full_text(row):
    return " | ".join([row.get("title") or "", row.get("keywords") or "", row.get("abstract") or ""]).lower()


def title_text(row):
    return (row.get("title") or "").lower()


def hits(rows, pattern):
    return [row for row in rows if re.search(pattern, full_text(row))]


def wilson(k, n, z=1.96):
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - m) / d, (c + m) / d


def country_name(code):
    return LOCALE.territories.get(code, code) if code else ""


def primary_country(row):
    codes = [code for code in (row.get("first_country") or "").split(";") if code]
    if not codes:
        codes = [code for code in (row.get("country_codes") or "").split(";") if code]
    return codes[0] if codes else ""


def read_rows(path):
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def save_csv(name, fieldnames, rows):
    with open(os.path.join(OUT, name), "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    rows = read_rows(SRC)
    corpus = read_rows(CORPUS)
    by_year = {year: [row for row in rows if row["year"] == year] for year in YEARS}
    corpus_by_year = Counter(row["year"] for row in corpus)
    n_total = len(rows)
    print(f"Лесной ML 2010-2025: n = {n_total}")
    print("Годы:", {year: len(by_year[year]) for year in YEARS})

    # 1. Годовые ряды всех семейств
    annual = []
    for name, pattern in list(FAMILIES.items()) + list(CONTRAST.items()) + list(EXTRA.items()):
        for year in YEARS:
            n = len(by_year[year])
            k = sum(1 for row in by_year[year] if re.search(pattern, full_text(row)))
            lo, hi = wilson(k, n)
            annual.append({
                "семейство": name, "год": year, "k": k, "n": n,
                "доля_%": round(k / n * 100, 2) if n else "",
                "ci_lo_%": round(lo * 100, 2) if n else "",
                "ci_hi_%": round(hi * 100, 2) if n else "",
            })
    save_csv("годовые_ряды_семейств.csv", ["семейство", "год", "k", "n", "доля_%", "ci_lo_%", "ci_hi_%"], annual)

    # 2. Суперсемейства по годам
    super_annual = []
    for sname, members in SUPER.items():
        pattern = "(" + "|".join("(?:%s)" % FAMILIES[m] for m in members) + ")"
        for year in YEARS:
            n = len(by_year[year])
            k = sum(1 for row in by_year[year] if re.search(pattern, full_text(row)))
            lo, hi = wilson(k, n)
            super_annual.append({
                "суперсемейство": sname, "год": year, "k": k, "n": n,
                "доля_%": round(k / n * 100, 2) if n else "",
                "ci_lo_%": round(lo * 100, 2) if n else "",
                "ci_hi_%": round(hi * 100, 2) if n else "",
            })
    save_csv("суперсемейства_по_годам.csv", ["суперсемейство", "год", "k", "n", "доля_%", "ci_lo_%", "ci_hi_%"], super_annual)

    # 3. Периоды: устойчивые доли
    period_rows = []
    for pname, years in PERIODS.items():
        prows = [row for year in years for row in by_year[year]]
        n = len(prows)
        for name, pattern in list(FAMILIES.items()) + list(CONTRAST.items()) + list(EXTRA.items()):
            k = sum(1 for row in prows if re.search(pattern, full_text(row)))
            lo, hi = wilson(k, n)
            period_rows.append({
                "период": pname, "семейство": name, "k": k, "n": n,
                "доля_%": round(k / n * 100, 2),
                "ci_lo_%": round(lo * 100, 2), "ci_hi_%": round(hi * 100, 2),
            })
        for sname, members in SUPER.items():
            pattern = "(" + "|".join("(?:%s)" % FAMILIES[m] for m in members) + ")"
            k = sum(1 for row in prows if re.search(pattern, full_text(row)))
            lo, hi = wilson(k, n)
            period_rows.append({
                "период": pname, "семейство": sname, "k": k, "n": n,
                "доля_%": round(k / n * 100, 2),
                "ci_lo_%": round(lo * 100, 2), "ci_hi_%": round(hi * 100, 2),
            })
    save_csv("периоды_методы.csv", ["период", "семейство", "k", "n", "доля_%", "ci_lo_%", "ci_hi_%"], period_rows)

    # 4. Матрицы
    task_rows = []
    for tname, tpat in TASKS.items():
        tro = hits(rows, tpat)
        if tname == "классификация/mapping":
            tro = [row for row in tro if not re.search(COVER, full_text(row))]
        item = {"задача": tname, "n": len(tro)}
        for mname, mpat in FAMILIES.items():
            item[mname] = round(sum(1 for row in tro if re.search(mpat, full_text(row))) / len(tro) * 100, 1) if tro else 0.0
        task_rows.append(item)
    save_csv("матрица_задача_метод.csv", ["задача", "n", *FAMILIES.keys()], task_rows)

    data_rows = []
    for dname, dpat in DATA_SRC.items():
        dro = hits(rows, dpat)
        item = {"данные": dname, "n": len(dro)}
        for mname, mpat in FAMILIES.items():
            item[mname] = round(sum(1 for row in dro if re.search(mpat, full_text(row))) / len(dro) * 100, 1) if dro else ""
        data_rows.append(item)
    save_csv("матрица_данные_метод.csv", ["данные", "n", *FAMILIES.keys()], data_rows)

    # 5. Страны первого автора
    country_counts = Counter(primary_country(row) for row in rows if primary_country(row))
    country_total = sum(country_counts.values())
    country_rows = []
    for code, n in country_counts.most_common():
        country_rows.append({
            "код": code, "страна": country_name(code), "n": n,
            "доля_%": round(n / country_total * 100, 1),
        })
    save_csv("страны_2010_2025.csv", ["код", "страна", "n", "доля_%"], country_rows)

    # 6. Страна × суперсемейство, топ-9 (включая Индонезию при равенстве с Кореей)
    top9 = [code for code, _ in country_counts.most_common(9)]
    country_super = []
    for code in top9:
        cro = [row for row in rows if primary_country(row) == code]
        item = {"код": code, "страна": country_name(code), "n": len(cro)}
        for sname, members in SUPER.items():
            pattern = "(" + "|".join("(?:%s)" % FAMILIES[m] for m in members) + ")"
            item[sname] = round(sum(1 for row in cro if re.search(pattern, full_text(row))) / len(cro) * 100, 1) if cro else ""
        country_super.append(item)
    save_csv("страна_суперсемейство.csv", ["код", "страна", "n", *SUPER.keys()], country_super)

    # 7. Ключевые цифры для шаблона
    def share(pattern, subset):
        n = len(subset)
        k = sum(1 for row in subset if re.search(pattern, full_text(row)))
        return {"k": k, "n": n, "share": round(k / n * 100, 1) if n else None}

    early = [row for year in YEARS[:10] for row in by_year[year]]
    late = [row for year in YEARS[10:] for row in by_year[year]]
    key = {
        "corpus_2010_2025": len(corpus),
        "forest_ml_2010_2025": n_total,
        "forest_ml_2010_2019": len(early),
        "forest_ml_2020_2025": len(late),
        "forest_ml_2026": None,
        "annual": {year: len(by_year[year]) for year in YEARS},
        "corpus_annual": {year: corpus_by_year.get(year, 0) for year in YEARS},
        "growth_2010_2025": round(len(by_year["2025"]) / max(len(by_year["2010"]), 1), 1),
        "growth_2010s_to_2020s": round(len(late) / max(len(early), 1), 1),
        "with_doi": sum(1 for row in rows if row["doi"]),
        "with_country": sum(1 for row in rows if row["country_codes"]),
        "with_abstract": sum(1 for row in rows if row["abstract"]),
        "periods": {pname: len([row for year in years for row in by_year[year]]) for pname, years in PERIODS.items()},
        "key_methods": {
            name: {
                "2010_2014": share(pattern, [row for year in PERIODS["2010-2014"] for row in by_year[year]]),
                "2015_2019": share(pattern, [row for year in PERIODS["2015-2019"] for row in by_year[year]]),
                "2020_2025": share(pattern, [row for year in PERIODS["2020-2025"] for row in by_year[year]]),
            }
            for name, pattern in [
                ("RF", FAMILIES["RF"]), ("SVM", FAMILIES["SVM"]), ("GBM/XGBoost", FAMILIES["GBM/XGBoost"]),
                ("CNN", FAMILIES["CNN"]), ("U-Net", FAMILIES["U-Net"]), ("трансформеры", FAMILIES["трансформеры"]),
                ("фунд. модели", FAMILIES["фунд. модели"]), ("углерод/биомасса", EXTRA["углерод/биомасса"]),
                ("прогноз/сценарии", EXTRA["прогноз/сценарии"]), ("валидация/неопределённость", EXTRA["валидация/неопределённость"]),
                ("Google Earth Engine", EXTRA["Google Earth Engine"]), ("SAR/LiDAR", EXTRA["SAR/LiDAR"]),
            ]
        },
        "top_countries": country_rows[:12],
    }
    with open(os.path.join(OUT, "ключевые_цифры.json"), "w", encoding="utf-8") as handle:
        json.dump(key, handle, ensure_ascii=False, indent=2)

    print("")
    print("Ключевые методы по периодам:")
    for name, values in key["key_methods"].items():
        print(f"  {name}: " + "; ".join(f"{p}={v['share']}% ({v['k']}/{v['n']})" for p, v in values.items()))
    print("")
    print("Топ стран:")
    for item in country_rows[:12]:
        print(f"  {item['страна']}: {item['n']} ({item['доля_%']}%)")
    print("")
    print(f"Рост 2010->2025: x{key['growth_2010_2025']}")
    print(f"Рост 2010-е -> 2020-е: x{key['growth_2010s_to_2020s']}")
    print("Файлы в", OUT)


if __name__ == "__main__":
    main()
