#!/usr/bin/env python3
"""Reduce the raw Oura export to the columns the analysis uses, in data/oura/.

The raw export (data/raw/oura/*.json) holds heart rate and HRV every 5 minutes,
movement every 30 seconds and more; it stays on my computer (.gitignore). This keeps
only sleep.csv (one row per possible main night, 13 summary columns), workout.csv
(swim start times) and rest_mode.csv (Rest Mode periods). See "Data and privacy"
in the README.

Run after a new download: python3 scripts/reduce.py
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent

SLEEP_COLS = ["type", "bedtime_start", "bedtime_end", "total_sleep_duration", "average_hrv",
              "lowest_heart_rate", "average_heart_rate", "average_breath", "efficiency",
              "readiness_score", "temperature_deviation", "low_hr_hours", "low_hr_frac"]
WORKOUT_COLS = ["start_datetime", "activity"]
REST_COLS = ["start_day", "end_day", "start_time", "end_time"]


def read_raw(raw_dir, name):
    with open(raw_dir / f"{name}.json", encoding="utf-8") as f:
        return pd.DataFrame(json.load(f)["data"])


def lowest_hr_timing(sample, smooth=3):
    """When in the night was my heart rate lowest? Smoothed over `smooth` samples (15 min),
    so one odd reading is not taken as the lowest. Returns (hours after falling asleep,
    fraction of the night 0..1)."""
    if not isinstance(sample, dict) or not sample.get("items"):
        return np.nan, np.nan
    hr = pd.Series(sample["items"], dtype=float)
    if hr.notna().sum() < 6:
        return np.nan, np.nan
    sm = hr.rolling(smooth, center=True, min_periods=2).mean()
    i = int(sm.idxmin())
    return i * sample["interval"] / 3600, i / (len(hr) - 1)


def reduce_sleep(sleep, min_hours):
    s = sleep[sleep["type"] != "deleted"].copy()
    s = s[(s["type"] == "long_sleep") | (s["total_sleep_duration"] >= min_hours * 3600)]
    readiness = s["readiness"].apply(lambda r: r if isinstance(r, dict) else {}) if "readiness" in s \
        else pd.Series([{}] * len(s), index=s.index)
    s["readiness_score"] = readiness.apply(lambda r: r.get("score"))
    s["temperature_deviation"] = readiness.apply(lambda r: r.get("temperature_deviation"))
    timing = s["heart_rate"].apply(lowest_hr_timing) if "heart_rate" in s \
        else pd.Series([(np.nan, np.nan)] * len(s), index=s.index)
    s["low_hr_hours"], s["low_hr_frac"] = timing.str[0], timing.str[1]
    for c in SLEEP_COLS:
        if c not in s:
            s[c] = np.nan
    return s[SLEEP_COLS].sort_values("bedtime_start")


def pick(df, cols):
    df = df.copy()
    for c in cols:
        if c not in df:
            df[c] = np.nan
    return df[cols]


def main():
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    raw_dir, out = ROOT / cfg["oura"]["raw_dir"], ROOT / cfg["oura"]["data_dir"]
    out.mkdir(parents=True, exist_ok=True)
    sleep = reduce_sleep(read_raw(raw_dir, "sleep"), cfg["analysis"]["min_main_sleep_hours"])
    workout = pick(read_raw(raw_dir, "workout"), WORKOUT_COLS)
    workout = workout[workout["activity"] == cfg["training"]["swim_activity"]].sort_values("start_datetime")
    rest = pick(read_raw(raw_dir, "rest_mode_period"), REST_COLS)
    sleep.to_csv(out / "sleep.csv", index=False)
    workout.to_csv(out / "workout.csv", index=False)
    rest.to_csv(out / "rest_mode.csv", index=False)
    print(f"{out.relative_to(ROOT)}/: sleep.csv {len(sleep)} nights, workout.csv {len(workout)} swims, "
          f"rest_mode.csv {len(rest)} periods")


if __name__ == "__main__":
    main()
