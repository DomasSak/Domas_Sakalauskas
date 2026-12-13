"""When do crashes happen? Hour, weekday and season patterns."""
import pandas as pd
from config import PROCESSED_DIR, RESULTS_DIR
import numpy as np
from plots import bar_with_errors, histogram_with_fit, points_with_fit
from stats import chi2_vs_flat, gaussian, parabola, fit, yearly_cycle

crashes = pd.read_csv(PROCESSED_DIR / "crashes.csv")
results = []      # every result line goes in here, saved to results/numbers.txt at the end

# --- Crashes per hour of the day ---
hours = crashes["hour"].value_counts().sort_index()
bar_with_errors(hours, "Hour of day", "Crashes peak in the evening rush hour",
                "crashes_per_hour.png")
print("Busiest hour:", hours.idxmax(), "with", hours.max(), "crashes")
results.append(f"Busiest hour: {hours.idxmax()}:00-{hours.idxmax()}:59 with {hours.max()} crashes")

# --- Crashes per day of the week (0 = Monday) ---
weekdays = crashes["weekday"].value_counts().sort_index()
bar_with_errors(weekdays, "Day of the week", "Friday has the most crashes, Sunday the fewest",
                "crashes_per_weekday.png", labels=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
print(weekdays)
results.append(f"Crashes Mon-Sun: {weekdays.values.tolist()}")

# --- Check if the pattern is by chance or real ---
for name, counts in [("hour", hours), ("weekday", weekdays)]:
    chi2, ndf, p = chi2_vs_flat(counts)
    print(f"{name}: chi2/ndf = {chi2:.0f}/{ndf}, p = {p:.3g}")
    results.append(f"Chi2 against equal {name}s: {chi2:.0f}/{ndf}")

# --- Evening rush-hour peak ---
# The fit only locates the top of the peak. Its true shape is unknown, so the error is how much the peak moves when the shape or the fit window changes.
TRIES = [(gaussian, 14, 21), (gaussian, 15, 20), (gaussian, 13, 22),
         (parabola, 15, 20), (parabola, 16, 19)]

for name, is_group in [("Weekdays", crashes["weekday"] <= 4), ("Weekends", crashes["weekday"] >= 5)]:
    counts = crashes[is_group]["hour"].value_counts().sort_index()
    peaks = []
    for shape, first, last in TRIES:
        window = counts[(counts.index >= first) & (counts.index <= last)]
        x = window.index.values + 0.5        # hour 17 = 17:00-17:59, middle 17.5
        y = window.values
        start = [y.max(), 17.5, 2] if shape == gaussian else [y.max(), 17.5, 1000]
        params, errors, chi2, ndf = fit(shape, x, y, np.sqrt(y), start)
        peaks.append(params[1])
        print(f"  {name} {shape.__name__} {first}-{last} h: peak {params[1]:.2f} h, chi2/ndf = {chi2:.0f}/{ndf}")
    peak = np.mean(peaks)
    spread = (max(peaks) - min(peaks)) / 2
    print(f"{name}: peak at {peak:.2f} ± {spread:.2f} h  (= {int(peak)}:{round(peak % 1 * 60):02d} ± {round(spread * 60)} min)")
    results.append(f"Evening peak, {name}: {peak:.2f} ± {spread:.2f} h")

# --- How random are crashes from day to day? ---
# Pure chance (Poisson) predicts a Gaussian with width = sqrt(mean)
# 2020 is left out: lockdown days would distort the spread
crashes["date"] = pd.to_datetime(crashes["datetime"]).dt.date
normal_years = crashes[crashes["year"] != 2020]
similar_days = normal_years[normal_years["weekday"].isin([1, 2, 3]) & (normal_years["month"] == 10)]

for name, group, filename in [("All days", normal_years, "crashes_per_day.png"),
                              ("Tue-Thu in October", similar_days, "crashes_per_day_october.png")]:
    daily = group.groupby("date").size()                   # number of crashes on each date
    edges = np.arange(daily.min(), daily.max() + 10, 10)   # bins 10 crashes wide
    counts, edges = np.histogram(daily, bins=edges)
    centres = (edges[:-1] + edges[1:]) / 2
    used = counts > 0                                      # empty bins have no error bar
    params, errors, chi2, ndf = fit(gaussian, centres[used], counts[used], np.sqrt(counts[used]),
                                    start=[counts.max(), daily.mean(), daily.std()])
    width = abs(params[2])
    print(f"{name}: {len(daily)} days, centre {params[1]:.1f} ± {errors[1]:.1f}, "
          f"width {width:.1f} ± {errors[2]:.1f}, chance alone: {np.sqrt(params[1]):.1f}, "
          f"chi2/ndf = {chi2:.0f}/{ndf}")
    results.append(f"Crashes per day, {name}: {params[1]:.1f} ± {errors[1]:.1f}, width {width:.1f} ± {errors[2]:.1f} "
                   f"(chance alone {np.sqrt(params[1]):.1f}), chi2/ndf = {chi2:.0f}/{ndf}")
    histogram_with_fit(counts, edges, gaussian, params, "Crashes per day",
                       f"{name}: spread {width / np.sqrt(params[1]):.1f}x wider than chance", filename)

# --- Season: crashes per day in each month, cosine fit (2020 left out) ---
crashes_per_month = normal_years.groupby("month").size()
days_per_month = normal_years.groupby("month")["date"].nunique()
per_day = crashes_per_month / days_per_month                    # average crashes per day
per_day_errors = np.sqrt(crashes_per_month) / days_per_month    # √n error, scaled the same way

x = per_day.index.values - 0.5        # month 1 = January, its middle is 0.5 on the year scale
params, errors, chi2, ndf = fit(yearly_cycle, x, per_day.values, per_day_errors.values,
                                start=[per_day.mean(), 10, 6])
peak_day = params[2] / 12 * 365.25                     # months after 1 January -> days
peak_date = pd.Timestamp("2001-01-01") + pd.Timedelta(days=peak_day)
print(f"Season: {params[0]:.1f} ± {errors[0]:.1f} crashes/day, swing ± {params[1]:.1f} ± {errors[1]:.1f}, "
      f"peak around {peak_date:%d %B} ± {errors[2] / 12 * 365.25:.0f} days, chi2/ndf = {chi2:.0f}/{ndf}")
results.append(f"Season: {params[0]:.1f} ± {errors[0]:.1f} crashes/day, swing ± {params[1]:.1f} ± {errors[1]:.1f}, "
               f"chi2/ndf = {chi2:.0f}/{ndf}")
points_with_fit(x, per_day.values, per_day_errors.values, yearly_cycle, params,
                "Month", "Crashes per day (2019-2025 without 2020)",
                "Fewer crashes in winter, but August breaks the simple cycle", "season.png",
                labels=["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])

# --- Save every result line to a text file ---
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
with open(RESULTS_DIR / "numbers.txt", "w", encoding="utf-8") as f:
    for line in results:
        f.write(line + "\n")
print("Saved", len(results), "results to", RESULTS_DIR / "numbers.txt")
