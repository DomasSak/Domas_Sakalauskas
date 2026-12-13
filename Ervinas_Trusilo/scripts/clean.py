"""Step 2: turn the raw downloads into one clean table, data/processed/products.csv.

What it does, in order (every step is counted in data/processed/cleaning_log.json):
1. reads every data/raw/<category>__<term>.json file;
2. puts the two bar categories together as "bars" (cereal bars + protein bars);
3. drops products that appear twice in the same category (same barcode);
4. labels each product from its NAME: does the name make a "zero", "protein"
   or "light" claim? (rules in config.json); every protein bar counts as "protein";
5. drops products without a name or without the nutrition values we compare;
6. drops impossible values (negative, more than 100 g per 100 g,
   more sugar than carbohydrates, more than 900 kcal per 100 g).
"""
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))

NUTRIENTS = ["energy-kcal_100g", "sugars_100g", "fat_100g", "proteins_100g"]
EXTRA = ["saturated-fat_100g", "salt_100g", "carbohydrates_100g"]
GROUP_OF = {"cereal-bars": "bars", "protein-bars": "bars"}   # categories put together


def load_raw():
    rows = []
    for f in sorted(RAW.glob("*__*.json")):
        category, term = f.stem.split("__")
        for p in json.loads(f.read_text(encoding="utf-8"))["products"]:
            row = {k: p.get(k) for k in ["code", "brands", "nutriscore_grade", "nova_group"] + NUTRIENTS + EXTRA}
            row["name"] = (p.get("product_name") or p.get("product_name_en") or "").strip()
            row["category"] = GROUP_OF.get(category, category)
            row["source_category"] = category
            row["query_term"] = term
            row["countries"] = ",".join(p.get("countries_tags") or [])
            row["additives"] = ",".join(p.get("additives_tags") or [])
            rows.append(row)
    return pd.DataFrame(rows)


def label_claims(df):
    name = df["name"].str.lower()
    for claim, rule in CONFIG["claims"].items():
        df[f"claim_{claim}"] = name.str.contains(rule, regex=True, na=False)
    df.loc[df["source_category"] == "protein-bars", "claim_protein"] = True
    # a "light" soda (Coca-Cola light, Pepsi light) is a sugar-free diet soda, so it counts as "zero"
    df.loc[(df["category"] == "sodas") & df["claim_light"], "claim_zero"] = True
    # one group per product for the comparison; a name with two claims keeps the first in this order
    df["group"] = "regular"
    for claim in ["light", "protein", "zero"]:          # last one wins: zero > protein > light
        df.loc[df[f"claim_{claim}"], "group"] = claim
    return df


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    log = {}
    df = load_raw()
    log["1_rows_downloaded"] = len(df)

    # a protein bar found in both bar categories is one product: keep the protein-bars row
    df = df.sort_values("source_category", ascending=False)
    df = df.drop_duplicates(subset=["category", "code"]).copy()
    log["2_after_removing_duplicates"] = len(df)

    df = label_claims(df)

    for col in NUTRIENTS + EXTRA:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df[df["name"] != ""]
    log["3_with_a_name"] = len(df)
    df = df.dropna(subset=NUTRIENTS)
    log["4_with_kcal_sugar_fat_protein"] = len(df)

    grams = ["sugars_100g", "fat_100g", "proteins_100g", "carbohydrates_100g", "saturated-fat_100g", "salt_100g"]
    bad = (df[NUTRIENTS] < 0).any(axis=1) | (df[grams] > 100).any(axis=1) \
        | (df["energy-kcal_100g"] > 900) \
        | (df["sugars_100g"] > df["carbohydrates_100g"].fillna(100) + 0.5)
    log["5_impossible_values_removed"] = int(bad.sum())
    df = df[~bad]
    log["6_final_products"] = len(df)
    log["final_by_category_and_group"] = (
        df.groupby(["category", "group"]).size().unstack(fill_value=0).to_dict(orient="index"))

    cols = ["code", "name", "brands", "category", "group", "claim_zero", "claim_protein", "claim_light",
            *NUTRIENTS, *EXTRA, "nutriscore_grade", "nova_group", "additives", "countries",
            "source_category", "query_term"]
    df[cols].sort_values(["category", "group", "code"]).to_csv(OUT / "products.csv", index=False)
    (OUT / "cleaning_log.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
    print(json.dumps(log, indent=2))


if __name__ == "__main__":
    main()
