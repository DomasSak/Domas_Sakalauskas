#!/usr/bin/env python3
"""Turn the reduced Oura tables (data/oura/) into data/processed/nights.csv and days.csv.

nights.csv  one row per night, dated by the morning I woke up: HRV, lowest and average
            heart rate, breathing, skin temperature, sleep, bed and wake time, and each
            value's personal baseline. Naps are not used.
days.csv    one row per day: planned training, the swims Oura saw, and the night
            before and after.

Run from the project folder: python3 scripts/clean.py
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from daylight import day_length_hours
from week import Week

ROOT = Path(__file__).resolve().parent.parent
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
NIGHT_COLS = ["hrv", "rhr", "sleep_h", "bed_clock", "wake_clock", "efficiency",
              "readiness", "temp_dev", "hrv_base", "rhr_base", "hrv_dev", "rhr_dev",
              "hrv_dev_pct", "ill", "avg_hr", "avg_hr_base", "avg_hr_dev",
              "breath", "breath_base", "breath_dev", "low_hr_hours", "low_hr_frac"]


def load_config():
    with open(ROOT / "config.json", encoding="utf-8") as f:
        return json.load(f)


def read_data(cfg, name):
    """One of the reduced Oura tables that reduce.py writes to data/oura/."""
    return pd.read_csv(ROOT / cfg["oura"]["data_dir"] / f"{name}.csv")


def local_time(series):
    """Keep the wall-clock time of Oura's timestamps (2026-03-29T23:12:00+03:00 -> 23:12)."""
    return pd.to_datetime(series.astype(str).str[:19], format="%Y-%m-%dT%H:%M:%S")


# ------------------------------------------------------------------- nights


def main_nights(sleep, min_hours):
    """One main sleep per wake-up date: Oura's 'long_sleep' if there is one,
    otherwise the longest sleep of at least min_hours."""
    s = sleep.copy()
    s = s[s["type"] != "deleted"]
    s["start"] = local_time(s["bedtime_start"])
    s["end"] = local_time(s["bedtime_end"])
    s["wake_date"] = s["end"].dt.normalize()
    s["sleep_h"] = s["total_sleep_duration"] / 3600
    s["is_long"] = s["type"] == "long_sleep"
    s = s[s["is_long"] | (s["sleep_h"] >= min_hours)]
    s = s.sort_values(["wake_date", "is_long", "sleep_h"]).groupby("wake_date").tail(1)

    out = pd.DataFrame({
        "wake_date": s["wake_date"],
        "hrv": s["average_hrv"].astype(float),
        "rhr": s["lowest_heart_rate"].astype(float),          # lowest heart rate of the night
        "avg_hr": s["average_heart_rate"].astype(float),      # average heart rate through the night
        "breath": s["average_breath"].astype(float),          # breaths per minute
        "low_hr_hours": s["low_hr_hours"].astype(float),      # hours after falling asleep (from reduce.py)
        "low_hr_frac": s["low_hr_frac"].astype(float),        # 0 = start of the night, 1 = end
        "sleep_h": s["sleep_h"],
        # bed time as hours after the previous noon: 23:30 -> 11.5, 00:30 -> 12.5
        "bed_clock": ((s["start"] - (s["wake_date"] - pd.Timedelta(hours=12)))
                      / pd.Timedelta(hours=1)),
        "wake_clock": s["end"].dt.hour + s["end"].dt.minute / 60,
        "efficiency": s["efficiency"].astype(float),
        "readiness": s["readiness_score"].astype(float),
        "temp_dev": s["temperature_deviation"].astype(float),
        "bed_start": s["start"],
        "wake_time": s["end"],
    })
    return out.set_index("wake_date").sort_index()


def flag_illness(nights, threshold, merge_gap, min_nights, strong_threshold):
    """Mark probably-ill nights from skin temperature (deg C above my normal).

    Warm nights (>= `threshold`) with gaps of up to `merge_gap` nights form one episode,
    which counts as illness if it lasts `min_nights` or reaches `strong_threshold`: one
    mildly warm night is more often a warm room than illness. Adds ill and ill_episode.
    """
    n = nights.asfreq("D")
    hot = (n["temp_dev"] >= threshold).astype(int)
    before = hot.shift(1).rolling(merge_gap, min_periods=1).max().fillna(0).astype(bool)
    after = hot[::-1].shift(1).rolling(merge_gap, min_periods=1).max()[::-1].fillna(0).astype(bool)
    warm = hot.astype(bool) | (before & after)
    episode = (warm & ~warm.shift(1, fill_value=False)).cumsum().where(warm)
    size = episode.map(episode.value_counts())
    peak = n["temp_dev"].groupby(episode).transform("max")
    n["ill"] = warm & ((size >= min_nights) | (peak >= strong_threshold))
    starts = n["ill"] & ~n["ill"].shift(1, fill_value=False)
    n["ill_episode"] = starts.cumsum().where(n["ill"])
    return n.dropna(how="all", subset=["hrv", "rhr", "sleep_h"])


def add_baselines(nights, window, min_nights):
    """Baseline = median of the previous `window` nights (not the night itself, not ill
    nights), with at least `min_nights` values."""
    n = nights.asfreq("D")
    n["ill"] = n["ill"].astype("boolean").fillna(False).astype(bool)
    for col in ["hrv", "rhr", "avg_hr", "breath"]:
        base = n[col].where(~n["ill"]).shift(1).rolling(window, min_periods=min_nights).median()
        n[f"{col}_base"] = base
        n[f"{col}_dev"] = n[col] - base
    n["hrv_dev_pct"] = 100 * n["hrv_dev"] / n["hrv_base"]
    return n.dropna(how="all", subset=["hrv", "rhr", "sleep_h"])


# --------------------------------------------------------------------- days


def swims_per_day(workout, tcfg):
    w = workout[workout["activity"] == tcfg["swim_activity"]].copy()
    if w.empty:
        return pd.DataFrame(columns=["swim_morning", "swim_evening", "swims"])
    w["start"] = local_time(w["start_datetime"])
    w["date"] = w["start"].dt.normalize()
    w["hour"] = w["start"].dt.hour
    g = w.groupby("date")
    return pd.DataFrame({
        "swim_morning": g["hour"].apply(lambda h: bool((h < tcfg["morning_before_hour"]).any())),
        "swim_evening": g["hour"].apply(lambda h: bool((h >= tcfg["evening_from_hour"]).any())),
        "swims": g.size(),
    })


def date_ranges(rows, start_key, end_key, last_day):
    days = set()
    for r in rows:
        end = r.get(end_key) or last_day
        days.update(pd.date_range(r[start_key], end, freq="D"))
    return days


def build_days(cfg, nights, swims, rest_mode):
    o, t = cfg["oura"], cfg["training"]
    days = pd.DataFrame(index=pd.date_range(o["start_date"], o["end_date"], freq="D", name="date"))
    days["weekday"] = [WEEKDAYS[d.weekday()] for d in days.index]
    days["planned"] = days["weekday"].map(t["usual_week"])

    breaks = date_ranges(t["no_training"], "from", "to", o["end_date"])
    days["period"] = np.where(days.index.isin(list(breaks)), "break", "training")
    days.loc[days["period"] == "break", "planned"] = "break"

    # Meet days are racing, not the usual training (also a meet inside the holiday).
    meets_path = ROOT / t["meets_file"]
    days["meet"] = False
    if meets_path.exists():
        for m in pd.read_csv(meets_path).to_dict("records"):
            days.loc[m["start"]:m["end"], "meet"] = True
        days.loc[days["meet"], "planned"] = "meet"

    days["day_length_h"] = day_length_hours(days.index, cfg["location"]["latitude"]).values

    exceptions = ROOT / t["exceptions_file"]
    days["exception"] = False
    if exceptions.exists():
        ex = pd.read_csv(exceptions, parse_dates=["date"]).set_index("date")
        hit = ex.index.intersection(days.index)
        days.loc[hit, "planned"] = ex.loc[hit, "day_type"]
        days.loc[hit, "exception"] = True

    days = days.join(swims)
    days["swims"] = days["swims"].fillna(0).astype(int)
    for c in ["swim_morning", "swim_evening"]:
        days[c] = days[c].astype("boolean").fillna(False).astype(bool)

    # Did Oura see the practice the plan says happened?
    expect_morning = days["planned"].eq("double") | (days["planned"].eq("hard") & days["weekday"].isin(Week(cfg).late))
    days["confirmed"] = np.select(
        [days["planned"].isin(["rest", "break"]),
         expect_morning & days["swim_morning"],
         ~expect_morning & days["swims"].gt(0)],
        ["not_planned", "yes", "yes"], default="no")

    days["rest_mode"] = days.index.isin(list(date_ranges(rest_mode, "start_day", "end_day", o["end_date"])))

    # Night after day D ends on the morning of D+1; night before D ends on D.
    after = nights.reindex(days.index + pd.Timedelta(days=1))[NIGHT_COLS]
    after.index = days.index
    before = nights.reindex(days.index)[NIGHT_COLS]
    days = days.join(after.add_prefix("after_")).join(before.add_prefix("before_"))
    return days


def main():
    cfg = load_config()
    a = cfg["analysis"]
    nights = main_nights(read_data(cfg, "sleep"), a["min_main_sleep_hours"])
    ill = cfg["illness"]
    nights = flag_illness(nights, ill["temp_threshold_c"], ill["merge_gap_nights"],
                          ill["min_episode_nights"], ill["single_night_threshold_c"])
    nights = add_baselines(nights, a["baseline_nights"], a["baseline_min_nights"])
    swims = swims_per_day(read_data(cfg, "workout"), cfg["training"])
    # A Rest Mode period that ends the moment it starts was switched on by mistake.
    periods = read_data(cfg, "rest_mode")
    periods = periods.astype(object).where(periods.notna(), None)        # empty cells -> None
    rest = [r for r in periods.to_dict("records")
            if not (r.get("end_time") and r.get("end_time") == r.get("start_time"))]
    days = build_days(cfg, nights, swims, rest)

    out = ROOT / "data" / "processed"
    out.mkdir(parents=True, exist_ok=True)
    nights.round(3).to_csv(out / "nights.csv", index_label="wake_date")
    days.round(3).to_csv(out / "days.csv")
    print(f"nights.csv: {len(nights)} nights, {nights['hrv'].notna().sum()} with HRV, "
          f"{int(nights['ill'].sum())} probably ill ({int(nights['ill_episode'].nunique())} episodes)")
    print(f"days.csv: {len(days)} days; planned: " +
          ", ".join(f"{k} {v}" for k, v in days["planned"].value_counts().items()))
    print("practice seen by Oura on planned days: " +
          ", ".join(f"{k} {v}" for k, v in days["confirmed"].value_counts().items()))


if __name__ == "__main__":
    main()
