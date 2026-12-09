"""Export one weekend of the board logs to data/.

Keeps the sensor columns only and replaces dates with day names (Fri, Sat, Sun).
Input:  tools/logs/board/YYYY-MM-DD.csv and tools/logs/board/airings.csv
Output: data/weekend.csv and data/airings_weekend.csv

Usage: python tools/export_weekend.py
"""
from pathlib import Path

import pandas as pd

# The exported weekend (local dates), Friday to Sunday
DATES = ["2026-11-13", "2026-11-14", "2026-11-15"]
DAY_NAMES = ["Fri", "Sat", "Sun"]

ROOT = Path(__file__).resolve().parent.parent
BOARD = ROOT / "tools" / "logs" / "board"
OUT = ROOT / "data"


def read_raw(path):
    # Read as text so every value is written back exactly as logged
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def local_clock(iso):
    """'2026-11-13T00:00:22+0200' -> date '2026-11-13', time '00:00:22'."""
    return iso.str[:10], iso.str[11:19]


def main():
    OUT.mkdir(exist_ok=True)
    day_of = dict(zip(DATES, DAY_NAMES))
    t0 = pd.Timestamp(DATES[0])  # Friday 00:00 local

    # Sensor readings: every row as logged, no cleaning
    parts = []
    for d in DATES:
        df = read_raw(BOARD / f"{d}.csv")
        date, clock = local_clock(df["time"])
        local = pd.to_datetime(date + " " + clock)
        parts.append(pd.DataFrame({
            "day": date.map(day_of),
            "time": clock,
            "t_h": ((local - t0).dt.total_seconds() / 3600).map("{:.4f}".format),
            "co2_ppm": df["co2_ppm"],
            "temp_c": df["temp_c"],
            "rh_pct": df["rh_pct"],
            "lux": df["lux"],
        }))
    weekend = pd.concat(parts, ignore_index=True)
    weekend.to_csv(OUT / "weekend.csv", index=False, lineterminator="\n")

    # Window airings that started during the weekend
    air = read_raw(BOARD / "airings.csv")
    date, clock = local_clock(air["start_time"])
    keep = date.isin(DATES)
    cols = ["duration_s", "co2_start_ppm", "co2_min_ppm", "co2_end_ppm",
            "temp_start_c", "temp_min_c", "rh_start_pct", "rh_min_pct",
            "cue", "cue_after_s", "end_reason"]
    airings = pd.concat([
        pd.DataFrame({"day": date[keep].map(day_of), "start_time": clock[keep]}),
        air.loc[keep, cols],
    ], axis=1)
    airings.to_csv(OUT / "airings_weekend.csv", index=False, lineterminator="\n")

    print(f"weekend.csv: {len(weekend)} rows, airings_weekend.csv: {len(airings)} rows")


if __name__ == "__main__":
    main()
