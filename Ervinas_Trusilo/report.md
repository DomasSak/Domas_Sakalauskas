# Zero, Protein, Light: do food labels keep their promise?

**Ervinas Trusilo** · Best Research and Data Analysis Practices from CERN · Vilnius University, December 2026
Repository: `Ervinas_Trusilo/` in [2026_FF_Student_Projects](https://github.com/MindaugasSarpis/2026_FF_Student_Projects)

**Question.** Products named "zero", "protein" or "light" promise less sugar, more protein or less fat. Do they differ from ordinary products of the same category, and what do they give up in return?

**Data.** Open Food Facts, an open, volunteer-built database of food products (ODbL licence). For five categories (sodas, yogurts, breakfast cereals, cereal bars, protein bars) up to 1000 of the most scanned products were downloaded, plus every product found with the words *zero*, *protein* and *light*. The downloads (6378 rows, 7 December 2026) are kept unedited in `data/raw/`. After removing duplicates, products without nutrition values and impossible values (e.g. more sugar than carbohydrates), **N = 5674** products remain. A claim is recognised from the product name in four languages.

**Method.** Each claim group is compared with the ordinary products *of the same category*. For each nutrient: the median of both groups, the difference of the medians with a 95 % bootstrap interval (2000 resamples) and a Mann-Whitney U test. The median is used because a few extreme products would pull a mean. For "zero" and "light", the share of products under the EU limit for a "sugar-free" / "fat-free" claim (≤ 0.5 g per 100 g) is also counted.

**Results** (medians per 100 g or 100 ml; all differences p < 0.001 unless stated).

| Category | Claim (n regular / claim) | Nutrient | Ordinary | Claim | Difference [95 % CI] |
|---|---|---|---|---|---|
| Sodas | zero (740 / 872) | sugar | 7.9 g | 0.0 g | −7.9 [−8.2, −7.6] |
| Sodas | zero | energy | 34 kcal | 0.4 kcal | −33.6 [−35.6, −31.6] |
| Yogurts | zero (622 / 185) | sugar | 5.8 g | 4.7 g | −1.1 [−2.3, −0.4] |
| Yogurts | light (622 / 516) | fat | 2.5 g | 0.0 g | −2.5 [−2.7, −2.2] |
| Yogurts | light | sugar | 5.8 g | 5.9 g | +0.0 [−1.1, +0.7], p = 0.02 |
| Yogurts | protein (622 / 660) | protein | 4.1 g | 9.6 g | +5.5 [+5.3, +6.0] |
| Breakfast cereals | protein (541 / 581) | protein | 10.0 g | 21.9 g | +11.9 [+11.0, +12.3] |
| Breakfast cereals | protein | energy | 395 kcal | 406 kcal | +11 [+2, +20], p = 0.46 |
| Bars | protein (437 / 495) | protein | 7.2 g | 28.6 g | +21.4 [+19.7, +22.9] |
| Bars | protein | sugar | 24.3 g | 5.3 g | −19.0 [−20.7, −14.1] |

- **Zero sodas keep their promise**: 95 % meet the EU sugar-free limit. The sugar is replaced by acesulfame K (65 %), aspartame (48 %) and sucralose (26 %); 81 % of those with an ingredient list combine at least two sweeteners. Regular sodas are sweetened too (acesulfame K 22 %, sucralose 17 %).
- **"Zero" on a yogurt does not mean zero sugar**: only 10 % of zero yogurts meet the sugar-free limit, while 76 % are fat-free. The milk sugar stays.
- **Light yogurts** have no fat and a third fewer calories, and the fat is *not* replaced by sugar.
- **Protein products** have 2–4× more protein and less sugar than ordinary ones, but no fewer calories (protein cereals 406 kcal, protein bars 385 kcal).

**Conclusion.** The labels are mostly honest about the one nutrient they name, but the same word promises different things in different aisles: "zero" means no sugar on a soda and no fat on a yogurt, and "protein" means more protein, not a lighter product. Read the nutrition table, not the name.

**Limitations.** Crowd-sourced values contain errors (a "Coca-Cola Zero" entry with 10.6 g sugar); the products are not a random sample (most scanned first, a quarter sold in France); claims printed only on the package are missed; 19 % of zero sodas have no ingredient list, so sweetener shares are lower bounds.

**Reproducibility.** `conda env create -f environment.yml`, `conda activate food-claims`, `bash scripts/rebuild.sh`: deleting `data/processed/` and `results/` and running the command rebuilds every number and figure from the raw snapshot. Code written with the help of an AI assistant.
