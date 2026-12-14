# Leader fates in Archigos

Semester project for "Best Research and Data Analysis Practices from CERN" (Autumn 2026).

## Question

Differences in irregular entries and exits of leadership posts across continents by decade in the 20th century.

## Data

- **Dataset:** Archigos 4.1, a database of political leaders (1875–2015)
- **Source:** http://ksgleditsch.com/data/1March_Archigos_4.1.txt (page: ksgleditsch.com/archigos.html)
- **Downloaded:** 11 November 2026
- **File:** `data/raw/Archigos_4.1.txt`, 672,850 bytes
- **MD5:** 9cb7d50e8dc52f8d0740c04bda8f370c
- **Format:** tab-separated text, one row per leader term
- **Licence:** no licence statement found; check the Archigos page before redistributing
- **Citation:** Goemans, H. E., Gleditsch, K. S., & Chiozza, G. (2009). Introducing Archigos: A Dataset of Political Leaders. *Journal of Peace Research*, 46(2), 269–283.

## Folders

- `data/raw/`: the original download, never edited
- `data/processed/`: tables written by scripts
- `scripts/`: one script per step
- `results/`: tables (CSV) and figures (PNG) of irregular entry and exit shares by continent and decade, written by `scripts/3_analyze.py`

## Pre-registration (decisions made before the analysis)

**Period and decades.** The decade analysis covers 1900-1999 (the 20th century), decided before looking at any decade results. Earlier decades are left out because several continents have almost no independent states in the data before 1900 (Oceania has none before 1901). The 2000s and 2010s are left out to keep the question to one closed century. An entry is placed in the decade the term started (`decadestart`) and an exit in the decade it ended (`decadeend`), so one term can count in two different decades.

**Small cells.** There is no minimum N. Every continent-decade cell is shown with its N and a standard error, sqrt(share * (1 - share) / N), so small cells are visible as uncertain instead of being hidden.

**Continents.** Archigos has no continent column, so I derive one from the
country code (`ccode`) using the number blocks of the dataset: North America
(0-99), South America (100-199), Europe (200-399), Africa (400-629),
Middle East (630-699), Asia (700-899), Oceania (900+).

**Rule.** Continents follow geography, not politics or culture, in line with the UN's standard regional scheme. A few countries fall in a block that contradicts this, so they are assigned by hand:

| ccode | Country | Block says | Assigned |
|---|---|---|---|
| 651 | Egypt | Middle East | Africa |
| 640 | Turkey | Middle East | Asia |
| 352 | Cyprus | Europe | Asia |
| 371, 372, 373 | Armenia, Georgia, Azerbaijan | Europe | Asia |

**Borderline case kept as is.** Russia (365) spans two continents. It stays in Europe, which is also where the UN scheme places it

**Sensitivity analysis:**
I will repeat the analysis with Russia in Asia and the Middle East outside of Asia and report both results.

**Definitions.**
- Irregular entry: `entry` is "Irregular" or "Foreign Imposition".
- Irregular exit: `exit` is "Irregular" or "Foreign".
- Excluded from exit shares: "Still in Office" and "Unknown" (the leader's
  exit is not known). Excluded from entry shares: "Unknown".
- "Natural Death" and "Retired Due to Ill Health" stay in the denominator as
  not irregular. The data is taken at face value.

## How to rebuild

From this folder, written and tested with Python 3.14:

```zsh
pip install -r requirements.txt
python scripts/1_txt_to_csv.py   # raw txt -> data/processed/Archigos_4.1.csv
python scripts/2_clean_data.py   # adds continent, flags, decades -> data/processed/Archigos_4.1_clean.csv
python scripts/3_analyze.py      # shares by continent and decade -> results/by_decade.csv
python scripts/4_sensitivity_analysis.py   # Middle East separate, Russia in Asia -> results/sensitivity_by_decade.csv
```

`scripts/explore.py` is for exploration only and is not part of the rebuild.

To check the raw file is untouched: `md5 data/raw/Archigos_4.1.txt` (macOS) or `certutil -hashfile data\raw\Archigos_4.1.txt MD5` (Windows)
should print 9cb7d50e8dc52f8d0740c04bda8f370c.

## Limitations

- The unit is a leader term (spell), not a person, so a leader with several terms counts several times.
- Archigos covers independent states only, so Africa, the Middle East and Oceania have very few terms before the 1950s and their early decade shares rest on small N.
- The standard error formula is an approximation. It gives 0 when a share is exactly 0 or 1, even for tiny N, so such cells should be read together with their N.
- Terms of the same country or leader are not fully independent, so the standard errors are likely somewhat too small.
- Exit shares exclude leaders still in office, who mostly entered regularly, which pushes exit shares up slightly.
