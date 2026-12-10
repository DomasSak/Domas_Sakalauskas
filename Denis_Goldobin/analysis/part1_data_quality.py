"""Part 1: can the measurements be trusted?

Checks sampling regularity, gaps and restarts, short-term sensor noise and
how the light sensor behaves, before any conclusions are drawn from the data.

Output: results/part1_*.csv (tables only, no figure)
"""
import numpy as np
import pandas as pd

from common import clean, load_raw, save_table


def sampling(r):
    interval_s = r.t_h.diff() * 3600
    gaps = r.loc[interval_s > 60, ["day", "time"]].assign(gap_min=(interval_s[interval_s > 60] / 60).round(1))
    expected = 72 * 3600 / interval_s.median()
    summary = pd.Series({
        "readings": len(r),
        "median_interval_s": round(interval_s.median(), 1),
        "interval_5_95_pct_s": f"{interval_s.quantile(0.05):.1f}-{interval_s.quantile(0.95):.1f}",
        "coverage_pct": round(len(r) / expected * 100, 1),
        "gaps_over_1_min": len(gaps),
        "gaps_over_5_min": int((gaps.gap_min > 5).sum()),
        "longest_gap_min": gaps.gap_min.max(),
        "readings_back_in_time": int((interval_s < 0).sum()),
    })
    return summary, gaps, interval_s


def noise(r):
    """Short-term noise: scatter of each reading around a 10-minute rolling median.

    The robust spread (1.4826 x median absolute deviation) ignores real jumps
    such as airings, so it measures the sensor, not the room.
    """
    rows, residuals = [], {}
    for col, unit, spec in [("co2_ppm", "ppm", "±(30 ppm + 3 %)"),
                            ("temp_c", "°C", "±(0.4 °C + 0.023 x (T - 25 °C))"),
                            ("rh_pct", "%", "±3 %")]:
        x = r[col]
        res = x - x.rolling(21, center=True).median()
        steps = np.abs(x.diff())
        rows.append({"signal": col, "unit": unit,
                     "noise_robust_sd": round(1.4826 * res.abs().median(), 3),
                     "smallest_step": steps[steps > 0].min(),
                     "datasheet_accuracy": spec})
        residuals[col] = res.dropna()
    return pd.DataFrame(rows), residuals


def light(r):
    lux = r.lux.dropna()
    return pd.Series({
        "dark_under_1_lux_pct": round((lux < 1).mean() * 100, 1),
        "dim_1_to_100_lux_pct": round(lux.between(1, 100).mean() * 100, 1),
        "bright_over_100_lux_pct": round((lux > 100).mean() * 100, 1),
        "median_lux": lux.median(),
        "max_lux": lux.max(),
    })


def main():
    raw, _ = load_raw()
    cleaned = clean(raw)
    summary, gaps, _ = sampling(raw)
    summary["rows_removed_by_cleaning"] = len(raw) - len(cleaned)
    noise_table, _ = noise(raw)
    light_table = light(raw)
    corr = raw[["lux", "temp_c"]].assign(lux=np.log10(raw.lux.clip(lower=0.1))).corr().iloc[0, 1]
    light_table["corr_log_lux_vs_temp"] = round(corr, 2)

    save_table(summary.rename("value").to_frame(), "part1_sampling.csv", index=True)
    save_table(gaps, "part1_gaps.csv")
    save_table(noise_table, "part1_noise.csv")
    save_table(light_table.rename("value").to_frame(), "part1_light.csv", index=True)

    print("PART 1  Data quality\n")
    print(summary.to_string(), "\n")
    print(gaps.to_string(index=False), "\n")
    print(noise_table.to_string(index=False), "\n")
    print(light_table.to_string(), "\n")


if __name__ == "__main__":
    main()
