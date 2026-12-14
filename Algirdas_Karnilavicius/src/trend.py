"""Are crashes going up or down? Crashes per year 2019-2025 with a straight-line fit."""
import numpy as np
import pandas as pd
from config import PROCESSED_DIR, RESULTS_DIR
from plots import trend_plot
from stats import fit, straight_line

crashes = pd.read_csv(PROCESSED_DIR / "crashes.csv")
results = []      # every result line goes in here, saved to results/trend.txt at the end

per_year = crashes["year"].value_counts().sort_index()
years = per_year.index.values
counts = per_year.values
errors = np.sqrt(counts)        # √n error on each year

# fit once with all years and once without 2020 (lockdown year)
for name, use in [("All years", years > 0), ("Without 2020", years != 2020)]:
    params, perr, chi2, ndf = fit(straight_line, years[use], counts[use], errors[use],
                                  start=[counts[0], 0])
    # if chi2/ndf is much more than 1, the points scatter more than √n, so the slope error is too small
    scale = max(1, np.sqrt(chi2 / ndf))
    line = (f"{name}: {params[1]:.0f} ± {perr[1] * scale:.0f} crashes per year "
            f"(2019 value {params[0]:.0f}), chi2/ndf = {chi2:.0f}/{ndf}")
    print(line)
    results.append(line)

# pulls: how many error bars each year is away from the line without 2020
pulls = (counts - straight_line(years, *params)) / errors
for year, pull in zip(years, pulls):
    print(f"  {year}: pull {pull:+.1f}")
    results.append(f"Pull {year}: {pull:+.1f}")

# Crashes per year, line fitted without 2020
trend_plot(years, counts, errors, straight_line, params, use, params[1], perr[1] * scale,
           "crashes_per_year.png", f"France 2019-2025, all {counts.sum():,} crashes, counted per year")

# --- Save every result line to a text file ---
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
with open(RESULTS_DIR / "trend.txt", "w", encoding="utf-8") as f:
    for line in results:
        f.write(line + "\n")
print("Saved", len(results), "results to", RESULTS_DIR / "trend.txt")
