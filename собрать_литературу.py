#!/usr/bin/env python3
import csv
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from babel import Locale

BASE = Path(__file__).resolve().parent
DATA = BASE / "данные"
DATA.mkdir(exist_ok=True)
CACHE = DATA / "_кэш_openalex"
CACHE.mkdir(exist_ok=True)

MAILTO = "opencode@example.com"
API_KEY = os.environ.get("OPENALEX_API_KEY", "").strip()
START_YEAR = 2020
END_YEAR = 2026
PER_PAGE = 200
SLEEP = 1.0
MAX_PAGES = 60

QUERIES = {
    "forest_ml": '("remote sensing" OR "earth observation" OR satellite) AND ("machine learning" OR "deep learning" OR "artificial intelligence") AND (forest OR deforestation OR "forest cover")',
    "forest_carbon_ml": '(forest OR biomass) AND carbon AND ("remote sensing" OR satellite) AND ("machine learning" OR "deep learning")',
    "land_cover_ml": '("land cover" OR "land use") AND ("remote sensing" OR satellite) AND ("machine learning" OR "deep learning")',
    "rs_foundation": '("remote sensing" OR "earth observation") AND ("foundation model" OR transformer OR "self-supervised")',
    "russian_forest_rs": '(forest OR "forest cover" OR "land cover") AND ("remote sensing" OR satellite) AND (Russia OR Russian OR Siberia OR "Russian Federation")',
    "africa_forest_ml": '(forest OR deforestation OR "forest cover") AND ("remote sensing" OR satellite) AND ("machine learning" OR "deep learning") AND (Africa OR Kenya OR Ethiopia OR Nigeria OR Ghana OR Tanzania OR Uganda OR Cameroon OR "South Africa" OR Morocco OR Senegal OR "Côte d\'Ivoire" OR Zambia OR Zimbabwe OR Mozambique OR Madagascar)',
    "latin_america_forest_ml": '(forest OR deforestation OR "forest cover") AND ("remote sensing" OR satellite) AND ("machine learning" OR "deep learning") AND (Brazil OR Amazon OR Colombia OR Peru OR Mexico OR Chile OR Argentina OR Ecuador OR Bolivia OR Venezuela OR "Latin America")',
    "central_asia_forest_ml": '(forest OR deforestation OR "forest cover") AND ("remote sensing" OR satellite) AND ("machine learning" OR "deep learning") AND (Kazakhstan OR Uzbekistan OR Kyrgyzstan OR Tajikistan OR Turkmenistan OR "Central Asia")',
    "russian_language_forest_rs": '(forest OR "forest cover" OR deforestation OR "land cover") AND ("remote sensing" OR satellite)',
}

EXTRA_FILTERS = {
    "russian_language_forest_rs": "language:ru",
}

CORE_DOIS = {
    "10.1038/s41598-023-50863-1": "Aziz 2024",
    "10.1371/journal.pone.0310780": "Tigabu 2025",
    "10.1371/journal.pone.0320428": "Tiye 2025",
    "10.3389/fenvs.2025.1540140": "Bairwa 2025",
    "10.5194/isprs-archives-xlviii-5-w4-2025-143-2026": "Laag 2026",
}

FIELDS = ",".join([
    "id",
    "doi",
    "title",
    "publication_year",
    "publication_date",
    "type",
    "language",
    "primary_location",
    "authorships",
    "cited_by_count",
    "abstract_inverted_index",
    "primary_topic",
    "keywords",
    "open_access",
])

LOCALE = Locale("ru")


def country_name(code):
    if not code:
        return ""
    return LOCALE.territories.get(code, code)


def clean_doi(value):
    if not value:
        return ""
    value = value.strip()
    value = re.sub(r"^https?://(dx\.)?doi\.org/", "", value, flags=re.IGNORECASE)
    return value.lower()


def clean_openalex_id(value):
    if not value:
        return ""
    return value.rsplit("/", 1)[-1]


def unique(values):
    result = []
    seen = set()
    for value in values:
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result


def reconstruct_abstract(inverted):
    if not inverted:
        return ""
    positioned = []
    for word, positions in inverted.items():
        for position in positions:
            positioned.append((position, word))
    positioned.sort()
    text = " ".join(word for _, word in positioned)
    text = re.sub(r"\s+([,.;:!?%)\\]])", r"\1", text)
    text = re.sub(r"([(\\[])\s+", r"\1", text)
    return text.strip()


def authorship_countries(authorship):
    codes = authorship.get("countries") or []
    if not codes:
        codes = [
            institution.get("country_code")
            for institution in authorship.get("institutions", [])
            if institution.get("country_code")
        ]
    return unique(codes)


def extract_geo(authorships):
    all_codes = []
    first_codes = []
    corresponding_codes = []
    for index, authorship in enumerate(authorships or []):
        codes = authorship_countries(authorship)
        all_codes.extend(codes)
        if index == 0:
            first_codes = codes
        if authorship.get("is_corresponding"):
            corresponding_codes.extend(codes)
    return unique(all_codes), first_codes, unique(corresponding_codes)


def build_row(work, query_name):
    authorships = work.get("authorships") or []
    all_codes, first_codes, corresponding_codes = extract_geo(authorships)
    location = work.get("primary_location") or {}
    source = location.get("source") or {}
    open_access = work.get("open_access") or {}
    topic = work.get("primary_topic") or {}
    keywords = [
        item.get("display_name", "")
        for item in sorted(work.get("keywords") or [], key=lambda item: item.get("score", 0), reverse=True)
        if item.get("display_name")
    ]
    abstract = reconstruct_abstract(work.get("abstract_inverted_index"))
    return {
        "openalex_id": clean_openalex_id(work.get("id")),
        "doi": clean_doi(work.get("doi")),
        "title": (work.get("title") or "").strip(),
        "year": work.get("publication_year") or "",
        "publication_date": work.get("publication_date") or "",
        "type": work.get("type") or "",
        "language": work.get("language") or "",
        "journal": source.get("display_name") or "",
        "publisher": source.get("host_organization_name") or "",
        "issn": source.get("issn_l") or "",
        "country_codes": ";".join(all_codes),
        "country_names": ";".join(country_name(code) for code in all_codes),
        "first_country": ";".join(first_codes),
        "corresponding_country": ";".join(corresponding_codes),
        "n_countries": len(all_codes),
        "n_authors": len(authorships),
        "cited_by_count": work.get("cited_by_count") or 0,
        "topic": topic.get("display_name") or "",
        "keywords": ";".join(keywords[:12]),
        "is_oa": bool(open_access.get("is_oa")),
        "oa_url": open_access.get("oa_url") or location.get("pdf_url") or "",
        "landing_url": location.get("landing_page_url") or "",
        "abstract": abstract[:6000],
        "queries": query_name,
        "_query_names": {query_name},
        "_country_list": all_codes,
        "_first_country_list": first_codes,
        "_corresponding_country_list": corresponding_codes,
    }


def request_json(url, tries=6):
    last_error = None
    for attempt in range(tries):
        try:
            request = urllib.request.Request(
                url,
                headers={
                    "User-Agent": f"opencode-literature-collector/1.0 (mailto:{MAILTO})",
                    "Accept": "application/json",
                },
            )
            with urllib.request.urlopen(request, timeout=90) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            last_error = error
            if error.code == 429:
                retry_after = error.headers.get("Retry-After")
                try:
                    wait = int(retry_after)
                except (TypeError, ValueError):
                    wait = 2 ** attempt
                if wait > 300:
                    raise RuntimeError(
                        "Дневной лимит OpenAlex исчерпан. Нужен бесплатный ключ: "
                        "задайте OPENALEX_API_KEY или подождите сброса в 00:00 UTC."
                    ) from error
                wait = min(60, max(1, wait))
                print(f"  HTTP 429, повтор через {wait} с")
                time.sleep(wait)
                continue
            if error.code in (500, 502, 503, 504):
                wait = min(60, 2 ** attempt)
                print(f"  HTTP {error.code}, повтор через {wait} с")
                time.sleep(wait)
                continue
            raise
        except Exception as error:
            last_error = error
            wait = min(60, 2 ** attempt)
            print(f"  Ошибка {type(error).__name__}: {error}; повтор через {wait} с")
            time.sleep(wait)
    raise RuntimeError(f"Не удалось получить {url}: {last_error}")


def fetch_query(name, query):
    page = 1
    total = None
    works = []
    cache_dir = CACHE / name
    cache_dir.mkdir(parents=True, exist_ok=True)
    while page <= MAX_PAGES:
        cache_file = cache_dir / f"page_{page:04d}.json"
        if cache_file.exists():
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            cached = True
        else:
            filter_value = (
                f"from_publication_date:{START_YEAR}-01-01,"
                f"to_publication_date:{END_YEAR}-12-31,"
                f"type:article|review,"
                f"title_and_abstract.search:{query}"
            )
            if name in EXTRA_FILTERS:
                filter_value += "," + EXTRA_FILTERS[name]
            params = {
                "filter": filter_value,
                "per-page": str(PER_PAGE),
                "page": str(page),
                "select": FIELDS,
                "mailto": MAILTO,
            }
            if API_KEY:
                params["api_key"] = API_KEY
            url = "https://api.openalex.org/works?" + urllib.parse.urlencode(params)
            data = request_json(url)
            cache_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            cached = False
        if total is None:
            total = data.get("meta", {}).get("count", 0)
            print(f"{name}: всего {total}")
        results = data.get("results") or []
        if not results:
            break
        works.extend(results)
        print(f"  {name}: страница {page}, получено {len(works)}{' (кэш)' if cached else ''}")
        if total is not None and len(works) >= total:
            break
        page += 1
        if not cached:
            time.sleep(SLEEP)
    return works, total


def median(values):
    if not values:
        return ""
    values = sorted(values)
    middle = len(values) // 2
    if len(values) % 2:
        return values[middle]
    return (values[middle - 1] + values[middle]) / 2


def save_csv(path, fieldnames, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def fetch_doi(doi):
    cache_file = CACHE / ("doi_" + re.sub(r"[^0-9A-Za-z]+", "_", doi) + ".json")
    if cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))
    params = {"select": FIELDS, "mailto": MAILTO}
    if API_KEY:
        params["api_key"] = API_KEY
    url = "https://api.openalex.org/works/https://doi.org/" + urllib.parse.quote(doi, safe="/:") + "?" + urllib.parse.urlencode(params)
    work = request_json(url)
    cache_file.write_text(json.dumps(work, ensure_ascii=False), encoding="utf-8")
    time.sleep(SLEEP)
    return work


def main():
    started = time.time()
    records = {}
    query_totals = {}
    for name, query in QUERIES.items():
        works, total = fetch_query(name, query)
        query_totals[name] = total
        for work in works:
            key = clean_doi(work.get("doi")) or clean_openalex_id(work.get("id"))
            if not key:
                continue
            if key not in records:
                records[key] = build_row(work, name)
            else:
                records[key]["_query_names"].add(name)
        print(f"{name}: получено {len(works)}, уникальных всего {len(records)}")

    for doi, label in CORE_DOIS.items():
        key = clean_doi(doi)
        if key in records:
            records[key]["_query_names"].add("core_cases")
            print(f"core: {label} уже в корпусе")
            continue
        try:
            work = fetch_doi(doi)
        except Exception as error:
            print(f"core: {label} не получен: {error}")
            continue
        records[key] = build_row(work, "core_cases")
        print(f"core: {label} добавлен")

    rows = list(records.values())
    for row in rows:
        row["queries"] = ";".join(sorted(row["_query_names"]))

    articles_path = DATA / "openalex_статьи.csv"
    article_fields = [
        "openalex_id", "doi", "title", "year", "publication_date", "type", "language",
        "journal", "publisher", "issn", "country_codes", "country_names",
        "first_country", "corresponding_country", "n_countries", "n_authors",
        "cited_by_count", "topic", "keywords", "is_oa", "oa_url", "landing_url",
        "abstract", "queries",
    ]
    save_csv(articles_path, article_fields, rows)

    year_rows = []
    for year in range(START_YEAR, END_YEAR + 1):
        year_rows.append({
            "year": year,
            "total_unique": sum(1 for row in rows if row["year"] == year),
            **{
                name: sum(1 for row in rows if row["year"] == year and name in row["_query_names"])
                for name in QUERIES
            },
        })
    save_csv(
        DATA / "openalex_сводка_по_годам.csv",
        ["year", "total_unique", *QUERIES.keys()],
        year_rows,
    )

    country_stats = defaultdict(lambda: {
        "works": 0,
        "fractional_works": 0.0,
        "first_author_works": 0,
        "corresponding_works": 0,
        "works_2020_2025": 0,
        "works_2026": 0,
    })
    for row in rows:
        codes = row["_country_list"]
        if not codes:
            continue
        fraction = 1.0 / len(codes)
        for code in codes:
            stats = country_stats[code]
            stats["works"] += 1
            stats["fractional_works"] += fraction
            if code in row["_first_country_list"]:
                stats["first_author_works"] += 1
            if code in row["_corresponding_country_list"]:
                stats["corresponding_works"] += 1
            if row["year"] == 2026:
                stats["works_2026"] += 1
            else:
                stats["works_2020_2025"] += 1

    country_rows = []
    for code, stats in country_stats.items():
        country_rows.append({
            "country_code": code,
            "country_name": country_name(code),
            "works": stats["works"],
            "fractional_works": round(stats["fractional_works"], 3),
            "first_author_works": stats["first_author_works"],
            "corresponding_works": stats["corresponding_works"],
            "works_2020_2025": stats["works_2020_2025"],
            "works_2026": stats["works_2026"],
        })
    country_rows.sort(key=lambda row: (row["works"], row["fractional_works"]), reverse=True)
    save_csv(
        DATA / "openalex_сводка_по_странам.csv",
        [
            "country_code", "country_name", "works", "fractional_works",
            "first_author_works", "corresponding_works", "works_2020_2025", "works_2026",
        ],
        country_rows,
    )

    journal_stats = defaultdict(lambda: {"works": 0, "oa": 0, "cited": []})
    for row in rows:
        journal = row["journal"] or "Без журнала"
        journal_stats[journal]["works"] += 1
        journal_stats[journal]["oa"] += int(bool(row["is_oa"]))
        journal_stats[journal]["cited"].append(int(row["cited_by_count"] or 0))
    journal_rows = []
    for journal, stats in journal_stats.items():
        journal_rows.append({
            "journal": journal,
            "works": stats["works"],
            "oa_share": round(stats["oa"] / stats["works"], 3),
            "median_citations": median(stats["cited"]),
        })
    journal_rows.sort(key=lambda row: row["works"], reverse=True)
    save_csv(
        DATA / "openalex_сводка_по_журналам.csv",
        ["journal", "works", "oa_share", "median_citations"],
        journal_rows,
    )

    keyword_stats = Counter()
    for row in rows:
        for keyword in (row["keywords"] or "").split(";"):
            keyword = keyword.strip().lower()
            if keyword:
                keyword_stats[keyword] += 1
    keyword_rows = [
        {"keyword": keyword, "works": count}
        for keyword, count in keyword_stats.most_common()
    ]
    save_csv(
        DATA / "openalex_сводка_по_ключевым_словам.csv",
        ["keyword", "works"],
        keyword_rows,
    )

    meta = {
        "created": datetime.now().isoformat(timespec="seconds"),
        "source": "OpenAlex Works API",
        "start_year": START_YEAR,
        "end_year": END_YEAR,
        "type_filter": "article|review",
        "queries": QUERIES,
        "query_totals": query_totals,
        "unique_records": len(rows),
        "with_doi": sum(1 for row in rows if row["doi"]),
        "with_abstract": sum(1 for row in rows if row["abstract"]),
        "with_country": sum(1 for row in rows if row["country_codes"]),
        "russian_affiliation": sum(1 for row in rows if "RU" in row["_country_list"]),
        "elapsed_seconds": round(time.time() - started, 1),
    }
    (DATA / "openalex_метаданные.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("")
    print(f"Уникальных работ: {len(rows)}")
    print(f"С DOI: {meta['with_doi']}")
    print(f"С аннотацией: {meta['with_abstract']}")
    print(f"С аффилиацией: {meta['with_country']}")
    print(f"С российской аффилиацией: {meta['russian_affiliation']}")
    print(f"Файл: {articles_path}")
    print(f"Время: {meta['elapsed_seconds']} с")


if __name__ == "__main__":
    main()
