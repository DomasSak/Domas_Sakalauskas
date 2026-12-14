#!/usr/bin/env python3
"""Answer Q1 (training -> recovery), Q2 (morning practice -> sleep) and the illness check.

Each night is compared with my own 28-night baseline; the holiday weeks without
training are the control for weekday effects. Every ± is a 95% bootstrap interval
over whole weeks (see Stats). Reads data/processed/; writes results/summary.json,
results/numbers.md and results/tables/.

Run from the project folder: python3 scripts/analyse.py
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from week import Week

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results"


class Stats:
    """95% bootstrap intervals that redraw whole weeks (Monday to Sunday), not single nights.

    Neighbouring nights are alike, so they are not independent measurements: a drawn
    week keeps all its nights. "bootstrap_unit": "night" in config.json draws single
    nights instead, for comparison. Values must be pandas Series indexed by date.
    Every comparison starts from the same fixed seed, so adding or reordering
    comparisons does not change the others' intervals.
    """

    def __init__(self, n_boot, seed, unit="week"):
        self.n_boot = n_boot
        self.seed = seed
        self.unit = unit

    def _block(self, index):
        """The block each night belongs to: the Monday of its week (or the night itself)."""
        dates = pd.DatetimeIndex(index).normalize()               # drop the time of day
        if self.unit != "week":
            return dates                                          # "night": every night is its own block
        days_since_monday = pd.to_timedelta(dates.weekday, unit="D")   # Monday 0 ... Sunday 6
        return dates - days_since_monday                          # the Monday of that week

    def _boot(self, *series, stream=0):
        """Bootstrap means of each series, all drawn from the same weeks. `stream` gives
        independent draws for a second, separate period (see did_ci)."""
        series = [pd.Series(x).dropna().astype(float) for x in series]
        if any(len(x) < 3 for x in series):
            return None
        blocks = sorted(set().union(*(set(self._block(x.index)) for x in series)))
        pos = {k: i for i, k in enumerate(blocks)}
        rng = np.random.default_rng([self.seed, stream])
        draws = rng.integers(0, len(blocks), (self.n_boot, len(blocks)))
        out = []
        for x in series:
            k = np.array([pos[v] for v in self._block(x.index)])
            sums = np.bincount(k, weights=x.to_numpy(), minlength=len(blocks))
            counts = np.bincount(k, minlength=len(blocks)).astype(float)
            with np.errstate(invalid="ignore", divide="ignore"):
                out.append(sums[draws].sum(axis=1) / counts[draws].sum(axis=1))   # nan if a draw has none
        return out

    @staticmethod
    def _ci(point, boots, key):
        return {key: float(point), "lo": float(np.nanpercentile(boots, 2.5)),
                "hi": float(np.nanpercentile(boots, 97.5))}

    def mean_ci(self, x):
        x = pd.Series(x).dropna()
        bs = self._boot(x)
        if bs is None:
            return {"n": int(len(x)), "mean": None, "lo": None, "hi": None}
        return {"n": int(len(x)), **self._ci(x.mean(), bs[0], "mean")}

    def diff_ci(self, a, b):
        """Mean of a minus mean of b; both from the same drawn weeks."""
        bs = self._boot(a, b)
        if bs is None:
            return {"diff": None, "lo": None, "hi": None}
        return self._ci(pd.Series(a).mean() - pd.Series(b).mean(), bs[0] - bs[1], "diff")

    def did_ci(self, a1, b1, a0, b0):
        """Difference in differences: (a1 - b1) - (a0 - b0). The two periods are drawn separately."""
        b_1, b_0 = self._boot(a1, b1), self._boot(a0, b0, stream=1)
        if b_1 is None or b_0 is None:
            return {"diff": None, "lo": None, "hi": None}
        point = (pd.Series(a1).mean() - pd.Series(b1).mean()) - (pd.Series(a0).mean() - pd.Series(b0).mean())
        return self._ci(point, (b_1[0] - b_1[1]) - (b_0[0] - b_0[1]), "diff")


def group_table(st, days, group_col, metrics, prefix):
    rows = []
    for g, sub in days.groupby(group_col):
        for m in metrics:
            r = st.mean_ci(sub[prefix + m])
            rows.append({"group": g, "metric": m, **r})
    return pd.DataFrame(rows)


def fmt(r, unit="", digits=1):
    v = r.get("mean", r.get("diff"))
    if v is None or pd.isna(v):          # None from Stats, NaN once it has been in a table
        return "not enough data"
    return f"{v:+.{digits}f}{unit} (95% CI {r['lo']:+.{digits}f} to {r['hi']:+.{digits}f})"


def rounded(x, digits=6):
    """Round floats before saving: pip and conda builds of numpy can differ in the 16th digit."""
    if isinstance(x, float):
        return round(x, digits)
    if isinstance(x, dict):
        return {k: rounded(v, digits) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [rounded(v, digits) for v in x]
    return x


def main():
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    a = cfg["analysis"]
    st = Stats(a["bootstrap_samples"], a["seed"], a.get("bootstrap_unit", "week"))
    days = pd.read_csv(ROOT / "data/processed/days.csv", parse_dates=["date"], index_col="date")
    nights = pd.read_csv(ROOT / "data/processed/nights.csv", parse_dates=["wake_date"], index_col="wake_date")
    (OUT / "tables").mkdir(parents=True, exist_ok=True)

    for c in ["after_ill", "before_ill"]:
        days[c] = days[c].astype("boolean").fillna(False).astype(bool)
    nights["ill"] = nights["ill"].astype("boolean").fillna(False).astype(bool)
    with_ill = days[~days["rest_mode"]]
    # Days next to a night when I was probably ill are left out: illness, not training.
    usable = with_ill[~with_ill["after_ill"] & ~with_ill["before_ill"]]
    train = usable[usable["period"] == "training"].copy()
    brk = usable[(usable["period"] == "break") & (usable["planned"] == "break")].copy()
    week = Week(cfg)
    brk["would_be"] = brk["weekday"].map(week.usual)   # what the day would have been in the usual week
    summary = {"n_nights": int(nights["hrv"].notna().sum()),
               "n_days_training": int(len(train)), "n_days_break": int(len(brk)),
               "baseline_hrv_median": float(nights["hrv"].median()),
               "baseline_rhr_median": float(nights["rhr"].median()),
               "n_days_left_out_ill": int(len(with_ill) - len(usable))}

    # ---- Q1: the night after each kind of day
    m1 = ["hrv_dev", "hrv_dev_pct", "rhr_dev", "avg_hr_dev", "low_hr_frac", "low_hr_hours", "sleep_h", "bed_clock"]
    t_train = group_table(st, train, "planned", m1, "after_")
    t_break = group_table(st, brk, "would_be", m1, "after_")
    t_conf = group_table(st, train[train["confirmed"].isin(["yes", "not_planned"])], "planned", m1, "after_")
    t_train.to_csv(OUT / "tables/night_after_training.csv", index=False)
    t_break.to_csv(OUT / "tables/night_after_break_same_weekdays.csv", index=False)
    t_conf.to_csv(OUT / "tables/night_after_training_confirmed_only.csv", index=False)

    def col(df, group, m, key="planned"):
        return df.loc[df[key] == group, "after_" + m]

    def trained(df, m, key="planned"):
        return df.loc[df[key].isin(["hard", "double"]), "after_" + m]

    q1 = {}
    # HRV, lowest heart rate, average heart rate (a check), and when the lowest point came
    for m in ["hrv_dev", "rhr_dev", "avg_hr_dev", "low_hr_frac"]:
        q1[m] = {
            "training_minus_rest": st.diff_ci(trained(train, m), col(train, "rest", m)),
            "break_mon_to_sat_minus_sun": st.diff_ci(trained(brk, m, "would_be"), col(brk, "rest", m, "would_be")),
            "did_training_vs_rest": st.did_ci(trained(train, m), col(train, "rest", m),
                                              trained(brk, m, "would_be"), col(brk, "rest", m, "would_be")),
            "hard_minus_rest": st.diff_ci(col(train, "hard", m), col(train, "rest", m)),
            "hard_minus_double": st.diff_ci(col(train, "hard", m), col(train, "double", m)),
            "double_minus_rest": st.diff_ci(col(train, "double", m), col(train, "rest", m)),
            "break_tue_thu_sat_minus_sun": st.diff_ci(col(brk, "hard", m, "would_be"), col(brk, "rest", m, "would_be")),
            "break_tue_thu_sat_minus_mon_wed_fri": st.diff_ci(col(brk, "hard", m, "would_be"), col(brk, "double", m, "would_be")),
            # Training effect after removing what the same weekdays do without training.
            "did_hard_vs_double": st.did_ci(col(train, "hard", m), col(train, "double", m),
                                            col(brk, "hard", m, "would_be"), col(brk, "double", m, "would_be")),
            "break_minus_training_all_days": st.diff_ci(brk["after_" + m], train["after_" + m]),
        }
    summary["q1"] = q1

    # ---- the same main comparisons with the probably-ill days kept in
    train_ill = with_ill[with_ill["period"] == "training"]
    summary["q1_with_ill_days"] = {m: {
        "training_minus_rest": st.diff_ci(trained(train_ill, m), col(train_ill, "rest", m)),
        "hard_minus_double": st.diff_ci(col(train_ill, "hard", m), col(train_ill, "double", m)),
    } for m in ["hrv_dev", "rhr_dev", "avg_hr_dev"]}

    # ---- illness: episodes, and does the detector catch nights that really differ?
    ill_n = nights[nights["ill"]]
    episodes = ill_n.groupby("ill_episode").agg(
        start=("hrv", lambda x: x.index.min().date().isoformat()),
        end=("hrv", lambda x: x.index.max().date().isoformat()),
        nights=("hrv", "size"), max_temp_dev=("temp_dev", "max"),
        mean_hrv_dev=("hrv_dev", "mean"), mean_rhr_dev=("rhr_dev", "mean"),
        mean_breath_dev=("breath_dev", "mean"), mean_low_hr_frac=("low_hr_frac", "mean")).round(2)
    episodes.to_csv(OUT / "tables/illness_episodes.csv", index=False)
    summary["illness"] = {
        "n_ill_nights": int(nights["ill"].sum()), "n_episodes": int(len(episodes)),
        "longest_episode_nights": int(episodes["nights"].max()) if len(episodes) else 0,
        **{f"ill_minus_normal_{m}": st.diff_ci(nights.loc[nights["ill"], m], nights.loc[~nights["ill"], m])
           for m in ["hrv_dev", "rhr_dev", "avg_hr_dev", "breath_dev", "low_hr_frac", "sleep_h"]},
    }

    # ---- illness fingerprint: change on ill nights, in standard deviations of healthy nights
    fp = []
    for m, name in [("temp_dev", "skin temperature"), ("breath_dev", "breathing rate"),
                    ("rhr_dev", "lowest heart rate"), ("avg_hr_dev", "average heart rate"),
                    ("hrv_dev", "HRV"), ("low_hr_frac", "time of lowest heart rate")]:
        normal, ill = nights.loc[~nights["ill"], m].dropna(), nights.loc[nights["ill"], m].dropna()
        if len(ill) and normal.std() > 0:
            fp.append({"measure": name, "column": m, "change_in_sd": (ill.mean() - normal.mean()) / normal.std()})
    pd.DataFrame(fp).round(3).to_csv(OUT / "tables/illness_fingerprint.csv", index=False)

    # ---- Q1b: recovery over the following nights (lag 0 = night right after)
    lag_rows = []
    for kind in ["hard", "double", "rest"]:
        d = train.index[train["planned"] == kind]
        for lag in a["lags"]:
            wake = d + pd.Timedelta(days=1 + lag)
            for m in ["hrv_dev", "rhr_dev"]:
                lag_rows.append({"day_type": kind, "lag": lag, "metric": m,
                                 **st.mean_ci(nights[m].reindex(wake))})
    lags = pd.DataFrame(lag_rows)
    lags.to_csv(OUT / "tables/recovery_lags.csv", index=False)

    # ---- Q2: morning practice and sleep
    # Only mornings when Oura saw the swim count as practice mornings: on planned
    # 06:00 days with no swim seen I usually woke around 08:00, so I probably skipped.
    seen = train["swim_morning"].astype("boolean").fillna(False).astype(bool)
    is_early = train["planned"].eq("double")
    is_late = train["planned"].eq("hard") & train["weekday"].isin(week.late)
    early_lbl = f"early ({week.short(week.early)} {week.early_time})"
    late_lbl = f"late ({week.short(week.late)} {week.late_time})"
    none_lbl = f"none ({week.short(week.no_morning)})"
    # Meet days are racing (often with an early warm-up), so they are their own group,
    # not "no morning practice".
    is_meet = train["planned"].eq("meet")
    train["morning_group"] = np.select(
        [is_meet, is_early & seen, is_late & seen, is_early | is_late],
        ["meet", early_lbl, late_lbl, "planned but not seen"], default=none_lbl)
    train["morning_group_plan"] = np.select([is_meet, is_early, is_late], ["meet", early_lbl, late_lbl],
                                            default=none_lbl)
    m2 = ["wake_clock", "sleep_h", "bed_clock", "hrv_dev", "rhr_dev"]
    t_before = group_table(st, train, "morning_group", m2, "before_")
    t_before_plan = group_table(st, train, "morning_group_plan", m2, "before_")
    t_before.to_csv(OUT / "tables/night_before_morning_practice.csv", index=False)
    t_before_plan.to_csv(OUT / "tables/night_before_morning_practice_as_planned.csv", index=False)

    early = train["morning_group"].str.startswith("early")
    none = train["morning_group"].str.startswith("none")
    q2 = {m: st.diff_ci(train.loc[early, "before_" + m], train.loc[none, "before_" + m]) for m in m2}
    q2["after_double_minus_hard"] = {m: st.diff_ci(col(train, "double", m), col(train, "hard", m))
                                     for m in ["sleep_h", "bed_clock", "hrv_dev", "rhr_dev"]}
    summary["q2"] = q2

    # Planned training days only: meet days are their own day type, not training.
    summary["coverage"] = {k: int(v) for k, v in train.loc[~is_meet, "confirmed"].value_counts().items()}

    # ---- what was left out, and why (the counts go into the README)
    planned = summary["coverage"].get("yes", 0) + summary["coverage"].get("no", 0)
    summary["left_out"] = {
        "days_in_range": int(len(days)),
        "days_without_a_night_after": int(days["after_hrv"].isna().sum()),
        "rest_mode_days": int(days["rest_mode"].sum()),
        "ill_nights": int(nights["ill"].sum()),
        "days_next_to_ill_nights": summary["n_days_left_out_ill"],
        "meet_days": int(days["planned"].eq("meet").sum()),
        "planned_training_days": int(planned),
        "planned_training_days_swim_seen": int(summary["coverage"].get("yes", 0)),
        "planned_early_mornings": int(is_early.sum()),
        "early_mornings_counted": int(early.sum()),
    }
    (OUT / "summary.json").write_text(json.dumps(rounded(summary), indent=2), encoding="utf-8")

    # ---- numbers for the report and slides
    def mean_of(t, g, m):
        r = t[(t["group"] == g) & (t["metric"] == m)]
        return r.iloc[0].to_dict() if len(r) else {"mean": None}

    lines = ["# Key numbers", "",
             f"{summary['n_nights']} nights with HRV; {summary['n_days_training']} training-period days, "
             f"{summary['n_days_break']} break days. Typical night: HRV {summary['baseline_hrv_median']:.0f} ms, "
             f"RHR {summary['baseline_rhr_median']:.0f} bpm.", "",
             "## Q1: the night after (difference from my 28-night baseline)", ""]
    for g in ["hard", "double", "rest"]:
        lines.append(f"- **{g}** days: HRV {fmt(mean_of(t_train, g, 'hrv_dev'), ' ms')}, "
                     f"RHR {fmt(mean_of(t_train, g, 'rhr_dev'), ' bpm')} "
                     f"(n = {mean_of(t_train, g, 'hrv_dev').get('n')})")
    lines += ["", "Differences (training period):", "",
              f"- any training day (hard or double) minus rest: HRV {fmt(q1['hrv_dev']['training_minus_rest'], ' ms')}, "
              f"RHR {fmt(q1['rhr_dev']['training_minus_rest'], ' bpm')}",
              f"- hard minus rest: HRV {fmt(q1['hrv_dev']['hard_minus_rest'], ' ms')}, RHR {fmt(q1['rhr_dev']['hard_minus_rest'], ' bpm')}",
              f"- hard minus double: HRV {fmt(q1['hrv_dev']['hard_minus_double'], ' ms')}, RHR {fmt(q1['rhr_dev']['hard_minus_double'], ' bpm')}",
              f"- check with the average heart rate through the night: training minus rest "
              f"{fmt(q1['avg_hr_dev']['training_minus_rest'], ' bpm')}, hard minus double {fmt(q1['avg_hr_dev']['hard_minus_double'], ' bpm')}",
              f"- when the lowest heart rate came (0 = start of night, 1 = end): training minus rest "
              f"{fmt(q1['low_hr_frac']['training_minus_rest'], '', 2)}, hard minus double {fmt(q1['low_hr_frac']['hard_minus_double'], '', 2)}",
              "", "Control, same weekdays in the holiday break (should be near 0 if the effect is training):", "",
              f"- {week.short(week.training)} minus {week.short(week.rest)}: HRV {fmt(q1['hrv_dev']['break_mon_to_sat_minus_sun'], ' ms')}, "
              f"RHR {fmt(q1['rhr_dev']['break_mon_to_sat_minus_sun'], ' bpm')} "
              f"(only {int(brk['would_be'].eq('rest').sum())} holiday {week.plural(week.rest, 'rest days')})",
              f"- training effect vs rest, weekday effect removed: HRV {fmt(q1['hrv_dev']['did_training_vs_rest'], ' ms')}, "
              f"RHR {fmt(q1['rhr_dev']['did_training_vs_rest'], ' bpm')}",
              f"- {week.short(week.hard)} minus {week.short(week.double)}: HRV {fmt(q1['hrv_dev']['break_tue_thu_sat_minus_mon_wed_fri'], ' ms')}, "
              f"RHR {fmt(q1['rhr_dev']['break_tue_thu_sat_minus_mon_wed_fri'], ' bpm')}",
              f"- training effect hard vs double, weekday effect removed: HRV {fmt(q1['hrv_dev']['did_hard_vs_double'], ' ms')}, "
              f"RHR {fmt(q1['rhr_dev']['did_hard_vs_double'], ' bpm')}",
              "", "Same comparisons with the probably-ill days kept in (robustness check):", "",
              f"- any training day minus rest: HRV {fmt(summary['q1_with_ill_days']['hrv_dev']['training_minus_rest'], ' ms')}, "
              f"RHR {fmt(summary['q1_with_ill_days']['rhr_dev']['training_minus_rest'], ' bpm')}",
              f"- hard minus double: HRV {fmt(summary['q1_with_ill_days']['hrv_dev']['hard_minus_double'], ' ms')}, "
              f"RHR {fmt(summary['q1_with_ill_days']['rhr_dev']['hard_minus_double'], ' bpm')}",
              "", "## Q1b: recovery after hard days (HRV vs baseline, ms)", ""]
    for _, r in lags[(lags["day_type"] == "hard") & (lags["metric"] == "hrv_dev")].iterrows():
        lines.append(f"- night {int(r['lag']) + 1} after: {fmt(r.to_dict(), ' ms')}")
    lines += ["", "## Q2: morning practice", "",
              "Night before an early (06:00) practice that Oura saw minus night before a day without morning practice:", "",
              f"- wake time: {fmt(q2['wake_clock'], ' h', 2)}",
              f"- sleep length: {fmt(q2['sleep_h'], ' h', 2)}",
              f"- bed time: {fmt(q2['bed_clock'], ' h', 2)}",
              f"- HRV: {fmt(q2['hrv_dev'], ' ms')}, RHR: {fmt(q2['rhr_dev'], ' bpm')}",
              "", "Night after a double day minus night after a hard day:", "",
              f"- sleep length: {fmt(q2['after_double_minus_hard']['sleep_h'], ' h', 2)}, "
              f"bed time: {fmt(q2['after_double_minus_hard']['bed_clock'], ' h', 2)}",
              f"- HRV: {fmt(q2['after_double_minus_hard']['hrv_dev'], ' ms')}, "
              f"RHR: {fmt(q2['after_double_minus_hard']['rhr_dev'], ' bpm')}",
              "", f"## Illness detection (skin temperature +{cfg['illness']['temp_threshold_c']} deg C on "
              f"{cfg['illness']['min_episode_nights']}+ nights in a row, or +{cfg['illness']['single_night_threshold_c']} deg C once)", "",
              f"- {summary['illness']['n_ill_nights']} probably-ill nights in {summary['illness']['n_episodes']} episodes "
              f"(longest {summary['illness']['longest_episode_nights']} nights); "
              f"{summary['n_days_left_out_ill']} days next to them left out of Q1 and Q2",
              f"- ill nights minus normal nights: HRV {fmt(summary['illness']['ill_minus_normal_hrv_dev'], ' ms')}, "
              f"RHR {fmt(summary['illness']['ill_minus_normal_rhr_dev'], ' bpm')}, "
              f"sleep {fmt(summary['illness']['ill_minus_normal_sleep_h'], ' h', 2)}",
              f"- breathing rate: {fmt(summary['illness']['ill_minus_normal_breath_dev'], ' breaths/min', 2)}; "
              f"average heart rate: {fmt(summary['illness']['ill_minus_normal_avg_hr_dev'], ' bpm')}; "
              f"lowest heart rate came later in the night by {fmt(summary['illness']['ill_minus_normal_low_hr_frac'], '', 2)} (fraction of the night)",
              "- episodes: results/tables/illness_episodes.csv",
              "", "## Data coverage", "",
              "Planned practice seen by Oura: " + ", ".join(f"{k} {v}" for k, v in summary["coverage"].items()),
              "Tables with `confirmed_only` in the name repeat the analysis on confirmed days only.",
              "", "## Left out, and why", ""]
    lo_ = summary["left_out"]
    lines += [f"- {lo_['days_in_range']} days in the date range; {lo_['days_without_a_night_after']} have no night "
              "recorded after them (ring not worn or not charged) and drop out of every comparison",
              f"- {lo_['rest_mode_days']} days in Oura's Rest Mode: left out",
              f"- {lo_['ill_nights']} probably-ill nights, and the {lo_['days_next_to_ill_nights']} days next to them: "
              "left out of the training and morning comparisons (kept in once as a check)",
              f"- {lo_['meet_days']} meet days: their own day type, not counted as training or rest",
              f"- {lo_['planned_training_days_swim_seen']} of {lo_['planned_training_days']} planned training days "
              "had a swim seen by Oura; the main tables use the plan, the `confirmed_only` tables the seen days",
              f"- {lo_['early_mornings_counted']} of {lo_['planned_early_mornings']} planned early mornings count as "
              "practice mornings: only those with the swim seen"]
    (OUT / "numbers.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
