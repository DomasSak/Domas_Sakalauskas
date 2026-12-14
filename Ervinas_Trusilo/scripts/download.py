"""Step 1: download product data from Open Food Facts into data/raw/.

For every query in config.json (a category, optionally with a search word such
as "zero" or "protein") the script asks the Open Food Facts search for up to
max_pages x page_size products and saves the answer exactly as received, one
JSON file per query, plus data/raw/download_info.json (date and URLs).

A file that already exists is NOT downloaded again: the raw data is a fixed
snapshot, so the analysis gives the same numbers every time. To refresh the
snapshot, delete data/raw/*.json and run this script again.

Why slow: the server answers anonymous users with at most 1000 products per
query, often returns 503 when busy, and asks for few requests per minute.
"""
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))

FIELDS = ",".join([
    "code", "product_name", "product_name_en", "generic_name", "brands",
    "countries_tags", "categories_tags", "labels_tags", "additives_tags",
    "nutriscore_grade", "nova_group",
    "energy-kcal_100g", "sugars_100g", "fat_100g", "saturated-fat_100g",
    "proteins_100g", "salt_100g", "carbohydrates_100g",
])
HEADERS = {"User-Agent": "student-data-analysis-project/1.0 (university course)"}


def query_name(q):
    """File name of one query, e.g. 'sodas__zero' or 'sodas__all'."""
    return f"{q['category']}__{q['term'] or 'all'}"


def get_page(q, page):
    """One page of search results; retries when the server is busy."""
    params = {
        "action": "process", "json": 1, "fields": FIELDS,
        "page_size": CONFIG["page_size"], "page": page,
        "tagtype_0": "categories", "tag_contains_0": "contains", "tag_0": q["category"],
        "sort_by": "unique_scans_n",          # most scanned = most bought products first
    }
    if q["term"]:
        params["search_terms"] = q["term"]
    for attempt in range(10):
        try:
            r = requests.get(CONFIG["source"], params=params, headers=HEADERS, timeout=90)
            if r.status_code == 200:
                return r.json(), r.url
            print(f"    HTTP {r.status_code}", end="")
        except (requests.RequestException, ValueError) as e:
            print(f"    {type(e).__name__}", end="")
        wait = min(30 * (attempt + 1), 300)
        print(f", retry in {wait} s", flush=True)
        time.sleep(wait)
    raise RuntimeError(f"{query_name(q)} page {page}: server did not answer")


def download(q):
    out = RAW / f"{query_name(q)}.json"
    if out.exists():
        print(f"{out.name}: already downloaded, kept")
        return None
    products, urls = [], []
    for page in range(1, q.get("max_pages", CONFIG["max_pages"]) + 1):
        data, url = get_page(q, page)
        batch = data.get("products", [])
        products += batch
        urls.append(url)
        print(f"{query_name(q)}: page {page}, {len(products)} of {data.get('count')} products", flush=True)
        time.sleep(CONFIG["pause_seconds"])
        if len(batch) < CONFIG["page_size"]:
            break
    out.write_text(json.dumps({"count_on_server": data.get("count"), "products": products},
                              ensure_ascii=False), encoding="utf-8")
    return {"file": out.name, "n_products": len(products),
            "count_on_server": data.get("count"), "first_url": urls[0]}


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    info_file = RAW / "download_info.json"
    info = json.loads(info_file.read_text(encoding="utf-8")) if info_file.exists() else {"queries": {}}
    for q in CONFIG["queries"]:
        result = download(q)
        if result:
            result["downloaded_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            info["queries"][query_name(q)] = result
            info_file.write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Raw data ready in", RAW)


if __name__ == "__main__":
    main()
