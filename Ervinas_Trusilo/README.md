# Zero, Protein, Light: do food labels keep their promise?

Semester project for *Best Research and Data Analysis Practices from CERN* (Vilnius University, autumn 2026), Ervinas Trusilo.

## Question

Supermarket shelves are full of products whose name makes a promise: **"zero"** (no sugar), **"protein"** (more protein), **"light"** (less fat or fewer calories). Do these products really differ from ordinary products of the same kind, and what do they give up in return?

- Do *zero* and *diet* sodas really contain no sugar and no calories, and **which sweeteners replace the sugar**?
- Do *protein* yogurts, breakfast cereals and bars have more protein, and do they also have more sugar or more calories than ordinary ones?
- Do *light* yogurts have less fat, and is the fat replaced by sugar?

Every comparison is made **within one category** (protein yogurt against ordinary yogurt, never protein bar against chicken), so that a difference comes from the claim and not from the kind of food.

## Data

[Open Food Facts](https://world.openfoodfacts.org), a free, open database of food products filled in by volunteers, licensed under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/) (data) and [Database Contents License](https://opendatacommons.org/licenses/dbcl/1-0/).

- `scripts/download.py` asks the Open Food Facts search for each category in `config.json` (sodas, yogurts, breakfast cereals, cereal bars, protein bars), once for all products of the category and once for each claim word (`zero`, `protein`, `light`). The most scanned (most bought) products come first.
- The answers are saved **exactly as received** in `data/raw/` (one JSON file per query, about 1 MB each), with the date and address of every query in `data/raw/download_info.json`. This snapshot is committed, so the analysis always gives the same numbers, even if the database changes or the server is down.
- Limits of the source, found while building the project: the server gives an anonymous user **at most 1000 products per query**, often answers `503 Service Unavailable` when busy, and products sold in Lithuania alone were too sparsely documented (only 6 % had a category), so the project uses the whole database.

## How to run

You need [Miniforge](https://github.com/conda-forge/miniforge) (conda) and Git. On Windows use Git Bash (for example the Git Bash terminal of VS Code).

```bash
git clone https://github.com/MindaugasSarpis/2026_FF_Student_Projects.git
cd 2026_FF_Student_Projects/Ervinas_Trusilo

conda env create -f environment.yml     # once: Python 3.12, pandas, matplotlib, scipy, requests
conda activate food-claims              # every time (on Windows the scripts fail without it)

bash scripts/rebuild.sh                 # the one command
```

`rebuild.sh` runs the three steps in order:

| Step | Script | Reads | Writes |
|---|---|---|---|
| 1 | `scripts/download.py` | Open Food Facts (only for files missing in `data/raw/`) | `data/raw/*.json` |
| 2 | `scripts/clean.py` | `data/raw/` | `data/processed/products.csv`, `cleaning_log.json` |
| 3 | `scripts/analyze.py` | `data/processed/products.csv` | `results/` (figures and tables) |

**Reproducibility check:** delete `data/processed/` and `results/`, run `bash scripts/rebuild.sh`, and the same tables and figures come back. To refresh the raw snapshot itself, delete `data/raw/*.json` and run the same command (about an hour, because the server is slow).

All parameters (categories, claim words, the rules that recognise a claim in a product name) are in `config.json`.

## Method

1. **Cleaning** (`clean.py`): remove duplicate products (same barcode), products without a name or without energy, sugar, fat and protein values, and impossible values (negative, more than 100 g per 100 g, more sugar than carbohydrates, more than 900 kcal per 100 g). Every step is counted in `data/processed/cleaning_log.json`.
2. **Claim from the name**: a product is *zero*, *protein* or *light* if its name says so, in English, French, German or Spanish (rules in `config.json`). A "light" soda (Coca-Cola light) counts as *zero*. Every product of the protein-bar category counts as *protein*.
3. **Comparison** (`analyze.py`): for each category, claim and nutrient
   - the **median** of both groups (the middle product; unlike the mean it is not pulled by a few extreme products such as protein powders),
   - the difference of the medians with a **95 % bootstrap interval** (2000 resamples, fixed seed),
   - a **Mann-Whitney U test** (p-value: how likely a difference this large would be if the claim made no difference).
4. **Legal limit**: the share of products with at most 0.5 g sugar (or fat) per 100 g, the EU limit for a "sugar-free" ("fat-free") claim.

## Results

### Zero sodas

![Zero sodas against regular sodas](results/fig1_zero_sodas.png)

- The median regular soda has **7.9 g sugar and 34 kcal per 100 ml**; the median zero soda **0 g and 0.4 kcal**. The claim holds.
- A few "zero" products list several grams of sugar: most look like data-entry errors (one *Coca-Cola Zero* entry with 10.6 g), a reminder that crowd-sourced data has to be checked.

![Sweeteners in sodas](results/fig2_sweeteners.png)

- The sugar is replaced mostly by **acesulfame K (65 % of zero sodas)**, **aspartame (48 %)** and **sucralose (26 %)**. Of the zero sodas with an ingredient list, **81 % combine at least two sweeteners**.
- **Regular sodas contain sweeteners too**: acesulfame K is listed in 22 % of them, sucralose in 17 %. Many "regular" sodas replace part of their sugar without saying "zero".
- 19 % of zero sodas have no ingredient list in the database, so these shares are lower bounds.

- By the EU rule for a "sugar-free" claim (at most 0.5 g sugar per 100 ml, Regulation (EC) No 1924/2006), **95 % of zero sodas qualify**, against 13 % of regular sodas (`results/claim_thresholds.csv`).

### Zero and light yogurts: "zero" does not mean zero sugar

![Light and zero yogurts against regular yogurts](results/fig4_light_zero_yogurts.png)

- **Light yogurts** keep their promise on fat: median **0 g fat** against 2.5 g, and **53 kcal** against 80 kcal per 100 g. The fat is *not* replaced by sugar: the median sugar is the same (5.9 g against 5.8 g, difference +0.04 g, 95 % CI −1.1 to +0.7 g).
- **"Zero" yogurts** are mostly *zero fat* (76 % have at most 0.5 g fat), but **only 10 % would qualify as sugar-free**. Their median is 4.7 g sugar per 100 g, about 1 g less than regular yogurt. The word "zero" on a yogurt usually means 0 % fat, "zero added sugar" or "zero lactose", while the milk sugar (lactose, about 4–5 g per 100 g) stays. A buyer who reads "zero" as on a soda is misled.

### Protein products

![Protein products against regular products](results/fig3_protein.png)

| Category | Protein, regular → protein | Sugar, regular → protein | Energy, regular → protein |
|---|---|---|---|
| Yogurts (622 / 660) | 4.1 → **9.6 g** | 5.8 → 4.4 g | 80 → 68 kcal |
| Breakfast cereals (541 / 581) | 10.0 → **21.9 g** | 15.0 → 11.0 g | 395 → 406 kcal (no clear difference, p = 0.46) |
| Bars (437 / 495) | 7.2 → **28.6 g** | 24.3 → 5.3 g | 417 → 385 kcal |

Medians per 100 g; "bars" compares protein bars with cereal bars. Intervals and p-values for every row are in `results/summary.csv`.

- Protein products really do have **2 to 4 times more protein** than ordinary products of the same category.
- They do **not** pay for it with sugar: protein products have less sugar in every category, most of all bars (5 g against 24 g).
- But they are **not lighter**: protein cereals have the same calories as ordinary cereals, and a protein bar still has 385 kcal per 100 g, close to a chocolate bar. "Protein" means more protein, not fewer calories.

## Project structure

```
Ervinas_Trusilo/
├── README.md            this file
├── report.md            the one-page report
├── config.json          all parameters
├── environment.yml      the conda environment
├── data/
│   ├── raw/             downloads as received, never edited
│   └── processed/       written by clean.py
├── scripts/             download.py, clean.py, analyze.py, rebuild.sh
└── results/             figures (SVG and PNG) and tables (CSV), written by analyze.py
                         summary.csv, sweeteners.csv, claim_thresholds.csv, fig1–fig4
```

## Limitations

- Open Food Facts is filled in by volunteers: values can be wrong or missing, and the products are not a random sample of what is sold (the most scanned products come first, and a quarter of the products are sold in France).
- A claim is recognised from the product name; a claim printed only on the package front is missed, and a name can match by accident.
- Ingredient lists are often missing, so sweetener shares are lower bounds.

## Use of AI

The code was written with the help of an AI assistant (Claude); the question, the choices made and the interpretation of the results are mine, and I can explain every step.
