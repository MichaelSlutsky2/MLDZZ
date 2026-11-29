#!/usr/bin/env python3
import csv
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA = BASE / "данные"

AFRICA = set("DZ AO BJ BW BF BI CV CM CF TD KM CD CG CI DJ EG GQ ER SZ ET GA GM GH GN GW KE LS LR LY MG MW ML MR MU MA MZ NA NE NG RW ST SN SC SL SO ZA SS SD TZ TG TN UG ZM ZW".split())
LATAM = set("AR BO BR CL CO CR CU DO EC SV GT HT HN JM MX NI PA PY PE PR UY VE".split())
CENTRAL_ASIA = set("KZ KG TJ TM UZ".split())
SE_ASIA = set("BN KH ID LA MY MM PH SG TH TL VN".split())
SOUTH_ASIA = set("AF BD BT IN MV NP PK LK".split())
EUROPE = set("AL AD AT BY BE BA BG HR CY CZ DK EE FI FR DE GR HU IS IE IT XK LV LI LT LU MT MD MC ME NL MK NO PL PT RO RU SM RS SK SI ES SE CH UA GB VA".split())

FOREST_CORE = re.compile(
    r"\b(forest|forests|deforestation|afforestation|reforestation|woodland|"
    r"tree cover|mangrove|silviculture|boreal forest|tropical forest|"
    r"forest cover|forest inventory|forest fire|forest canopy|forest biomass)\b",
    re.IGNORECASE,
)

EXCLUDE = re.compile(
    r"crop|cropland|agricultur|irrigat|urban|soil salin|saline|"
    r"electron content|green space|banana|yield|PM2|NO 2|"
    r"biodiversity|species distribution|land surface temperature|"
    r"black carbon|mortality burden|wheat|fertiliz|nitrogen|"
    r"plant traits|wildland fire",
    re.IGNORECASE,
)

ML_TERMS = re.compile(
    r"machine learning|deep learning|random forest|neural network|"
    r"support vector|xgboost|convolutional|\bcnn\b|u-net|transformer|"
    r"artificial intelligence|classifier|gradient boosting|lstm|"
    r"foundation model|regression tree",
    re.IGNORECASE,
)

RANDOM_FOREST = re.compile(r"\brandom\s+forests?\b", re.IGNORECASE)

METHODS = [
    ("foundation", r"foundation model|transformer|self-supervised|satmae|prithvi"),
    ("forecast", r"forecast|projection|scenario|ca-ann|lcm|molusce|cnn-lstm"),
    ("carbon", r"carbon|biomass"),
    ("lidar_sar", r"lidar|sar|sentinel-1|radar|gedi|biomass mission"),
    ("deep", r"u-net|unet|convolutional|cnn|semantic segmentation|deep learning"),
    ("ml", r"random forest|xgboost|support vector|svm|gradient boosting|machine learning"),
    ("time", r"time series|temporal|multi-temporal|landsat archive"),
    ("validation", r"validation|accuracy|uncertainty|conformal"),
]

TARGETS = {
    "Китай": 10,
    "США": 8,
    "Индия": 6,
    "Бразилия": 6,
    "Россия": 6,
    "Европа": 8,
    "Африка": 6,
    "Латинская Америка": 5,
    "Центральная Азия": 4,
    "Юго-Восточная Азия": 5,
    "Южная Азия": 4,
    "Другие": 3,
}

REVIEW_TARGET = 8


def full_text(row):
    return " ".join([row["title"], row["abstract"], row["keywords"]]).lower()


def without_random_forest(value):
    return RANDOM_FOREST.sub(" ", value or "")


def is_forest(row):
    title = without_random_forest(row["title"])
    text = without_random_forest(full_text(row))
    if FOREST_CORE.search(title):
        return True
    if len(FOREST_CORE.findall(text)) >= 3 and not EXCLUDE.search(title):
        return True
    return False


def is_relevant(row):
    return is_forest(row) and bool(ML_TERMS.search(full_text(row)))


def primary_country(row):
    codes = [code for code in row["first_country"].split(";") if code]
    if not codes:
        codes = [code for code in row["country_codes"].split(";") if code]
    return codes[0] if codes else ""


def bucket_for(code):
    if code == "CN":
        return "Китай"
    if code == "US":
        return "США"
    if code == "IN":
        return "Индия"
    if code == "BR":
        return "Бразилия"
    if code == "RU":
        return "Россия"
    if code in CENTRAL_ASIA:
        return "Центральная Азия"
    if code in AFRICA:
        return "Африка"
    if code in LATAM:
        return "Латинская Америка"
    if code in SE_ASIA:
        return "Юго-Восточная Азия"
    if code in SOUTH_ASIA:
        return "Южная Азия"
    if code in EUROPE:
        return "Европа"
    return "Другие"


def method_for(row):
    text = full_text(row)
    for name, pattern in METHODS:
        if re.search(pattern, text):
            return name
    return "other"


def score(row):
    cited = int(row["cited_by_count"] or 0)
    value = math.log1p(cited) * 1.5
    if row["is_oa"] == "True":
        value += 2.0
    try:
        value += max(0, int(row["year"]) - 2020) * 0.25
    except ValueError:
        pass
    if row["type"] == "review":
        value += 1.0
    if FOREST_CORE.search(without_random_forest(row["title"])):
        value += 2.0
    if row["abstract"]:
        value += 0.5
    return value


def main():
    with (DATA / "openalex_статьи.csv").open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    candidates = []
    for row in rows:
        is_core = "core_cases" in row["queries"]
        if not is_core and row["year"] == "2026":
            continue
        if not is_core and not row["abstract"]:
            continue
        if not is_core and not is_relevant(row):
            continue
        code = primary_country(row)
        row["_bucket"] = bucket_for(code)
        row["_method"] = method_for(row)
        row["_score"] = round(score(row), 3)
        row["_code"] = code
        candidates.append(row)

    by_bucket = defaultdict(list)
    for row in candidates:
        by_bucket[row["_bucket"]].append(row)

    selected = []
    selected_ids = set()
    for bucket, target in TARGETS.items():
        items = sorted(by_bucket.get(bucket, []), key=lambda row: row["_score"], reverse=True)
        chosen = []
        method_counts = Counter()
        for row in items:
            if len(chosen) >= target:
                break
            if method_counts[row["_method"]] >= 3:
                continue
            chosen.append(row)
            method_counts[row["_method"]] += 1
        if len(chosen) < target:
            for row in items:
                if len(chosen) >= target:
                    break
                if row in chosen:
                    continue
                if method_counts[row["_method"]] >= 4:
                    continue
                chosen.append(row)
                method_counts[row["_method"]] += 1
        for row in chosen:
            key = row["doi"] or row["openalex_id"]
            if key in selected_ids:
                continue
            selected_ids.add(key)
            selected.append(row)
        print(bucket, len(chosen), dict(method_counts))

    reviews = sorted(
        [row for row in candidates if row["type"] == "review"],
        key=lambda row: row["_score"],
        reverse=True,
    )
    added_reviews = 0
    for row in reviews:
        if added_reviews >= REVIEW_TARGET:
            break
        key = row["doi"] or row["openalex_id"]
        if key in selected_ids:
            continue
        selected_ids.add(key)
        selected.append(row)
        added_reviews += 1
    print("reviews", added_reviews)

    core_rows = [row for row in candidates if "core_cases" in row["queries"]]
    added_core = 0
    for row in core_rows:
        key = row["doi"] or row["openalex_id"]
        if key in selected_ids:
            continue
        selected_ids.add(key)
        selected.append(row)
        added_core += 1
    print("core_cases", added_core)

    selected.sort(key=lambda row: (list(TARGETS).index(row["_bucket"]), -row["_score"]))
    fields = [
        "bucket", "method", "score", "title", "year", "journal", "country_codes",
        "first_country", "n_authors", "cited_by_count", "type", "is_oa", "doi",
        "oa_url", "landing_url", "queries", "abstract",
    ]
    output = DATA / "шортлист_для_чтения.csv"
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in selected:
            writer.writerow({
                "bucket": row["_bucket"],
                "method": row["_method"],
                "score": row["_score"],
                "title": row["title"],
                "year": row["year"],
                "journal": row["journal"],
                "country_codes": row["country_codes"],
                "first_country": row["first_country"],
                "n_authors": row["n_authors"],
                "cited_by_count": row["cited_by_count"],
                "type": row["type"],
                "is_oa": row["is_oa"],
                "doi": row["doi"],
                "oa_url": row["oa_url"],
                "landing_url": row["landing_url"],
                "queries": row["queries"],
                "abstract": row["abstract"][:2500],
            })

    print("")
    print("Всего кандидатов:", len(candidates))
    print("В шортлисте:", len(selected))
    print("С OA:", sum(1 for row in selected if row["is_oa"] == "True"))
    print("Файл:", output)


if __name__ == "__main__":
    main()
