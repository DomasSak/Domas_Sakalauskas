#!/usr/bin/env python3
"""Write the one-page report, results/report.md.

Every number is read from results/, so the report always matches the latest rebuild.
Run from the project folder: python3 scripts/report.py
"""

import json
from pathlib import Path

import pandas as pd

from week import Week

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"


WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"}


def ci(r, unit="", k=1, key="diff"):
    v = r.get(key, r.get("value"))
    if v is None:
        return "not available (not enough data)"
    return f"{v:+.{k}f}{unit} [95% CI {r['lo']:+.{k}f} to {r['hi']:+.{k}f}]"


def clear(r, key="diff"):
    """-1 if the 95% interval is all below 0, +1 if all above, 0 if it includes 0 (or no data)."""
    if r.get(key) is None:
        return 0
    return -1 if r["hi"] < 0 else (1 if r["lo"] > 0 else 0)


def word(n):
    return WORDS.get(n, str(n))


def earlier(hours):
    return "earlier" if hours < 0 else "later"


def hm(hours):
    m = round(abs(hours) * 60)
    return f"{m // 60} h {m % 60:02d} min"


def main():
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    s = json.loads((RES / "summary.json").read_text(encoding="utf-8"))
    md = json.loads((RES / "model_summary.json").read_text(encoding="utf-8"))
    coef = pd.read_csv(RES / "tables/model_coefficients_hrv.csv").set_index("term")
    fp = pd.read_csv(RES / "tables/illness_fingerprint.csv").set_index("column")
    q1, q2, ill = s["q1"], s["q2"], s["illness"]
    m = md["model"]["hrv"]
    o = cfg["oura"]
    w = Week(cfg)
    rest = w.name(w.rest) if w.rest else "rest-day"

    # Meets and the holiday control, counted from the files, not typed in.
    meets_path = ROOT / cfg["training"]["meets_file"]
    n_meets = len(pd.read_csv(meets_path)) if meets_path.exists() else 0
    days = pd.date_range(o["start_date"], o["end_date"], freq="D")
    no_training = set()
    for r in cfg["training"]["no_training"]:
        no_training.update(pd.date_range(r["from"], r["to"], freq="D"))
    weeks = round(len(no_training.intersection(days)) / 7)
    has_control = weeks > 0 and q1["hrv_dev"]["did_training_vs_rest"].get("diff") is not None

    week_text = (f"hard {w.short(w.hard)}, double practice {w.short(w.double)}, rest {rest}")
    meets_text = f", {n_meets} meets" if n_meets else ""
    control_text = (f" and a {weeks}-week holiday without training, which serves as a control" if has_control else
                    ". There was no period without training, so there is no control for weekday effects")
    did = q1["hrv_dev"]["did_training_vs_rest"]
    check_text = ""
    if has_control:
        check_text = (f" Checked against the same weekdays in the holiday (no training), the training effect on HRV "
                      f"is {ci(did, ' ms')}, "
                      + ("so it is training, not the weekday." if clear(did) else
                         "so a weekday effect cannot be ruled out."))

    # Each sentence that states a conclusion follows the numbers, so a new download cannot
    # leave text that contradicts them.
    tr = q1["hrv_dev"]["training_minus_rest"]
    f1_head = {-1: "Training lowers HRV; the rest day restores it.",
               1: "HRV is higher after training than after rest.",
               0: "Training does not clearly change HRV."}[clear(tr)]
    hd = q1["hrv_dev"]["hard_minus_double"]
    hd_text = {0: "Hard and double days do not differ", -1: "HRV is lower after hard days than after double days",
               1: "HRV is higher after hard days than after double days"}[clear(hd)]
    sl = q2["sleep_h"]
    f2_head = (f"A {w.early_time} practice costs sleep." if clear(sl) == -1 else
               f"A {w.early_time} practice does not clearly cost sleep.")
    wk, bd = q2["wake_clock"]["diff"], q2["bed_clock"]["diff"]
    bed_join = "but go to bed only" if wk * bd > 0 and abs(bd) < abs(wk) else "and go to bed"
    sleep_words = f"**{hm(sl['diff'])} {'less' if sl['diff'] < 0 else 'more'}**"
    hrv_sd = fp.loc["hrv_dev", "change_in_sd"] if "hrv_dev" in fp.index else float("nan")
    f3_head = ("Illness is visible, but not in HRV." if abs(hrv_sd) < 1 else "Illness is visible, also in HRV.")
    no_better = m["model"]["mae"] > m["guess_baseline"]["mae"] - 0.2       # same rule as fig09's title
    hard = coef.loc["hard"]
    hard_words = (f"{'lowers' if hard['estimate'] < 0 else 'raises'} it by {abs(hard['estimate']):.1f} ms "
                  f"[95% CI {hard['lo']:+.1f} to {hard['hi']:+.1f}]")
    f4_text = (f"**Explaining is not predicting.** A model of tonight's HRV confirms a hard day {hard_words}, yet it "
               f"predicts single nights no better than my baseline (error {m['model']['mae']:.1f} vs "
               f"{m['guess_baseline']['mae']:.1f} ms): night-to-night noise is bigger than the effect."
               if no_better else
               f"**The model predicts better than my baseline.** A model of tonight's HRV finds a hard day {hard_words}, "
               f"and its error on single nights is {m['model']['mae']:.1f} ms against {m['guess_baseline']['mae']:.1f} ms "
               f"for guessing my baseline.")
    ill_cfg = cfg["illness"]
    limit_text = (f"The holiday control was also travel and lasted only {word(weeks)} weeks."
                  if has_control else "Without a period free of training, a weekday effect cannot be ruled out.")

    text = f"""# Does my training show up in my body?

*Swimmer, Oura Ring data {o['start_date']} to {o['end_date']}. Written by `scripts/report.py` from the results of the last rebuild.*

**Question.** Do hard swim sessions and early morning practices show up in my HRV, heart rate and sleep at night? And can the same data spot illness?

**Data.** {s['n_nights']} nights from my Oura Ring (HRV, lowest and average heart rate, breathing, skin temperature, sleep timing), downloaded through the Oura API by `scripts/oura_script.py`. My usual training week ({week_text}){meets_text}{control_text}. Day length in Vilnius is calculated from the sun's position.

**Method.** Each night is compared with my own baseline (median of the previous {cfg['analysis']['baseline_nights']} healthy nights). Means come with 95% bootstrap confidence intervals (fixed seed). Probably-ill nights (skin temperature at least +{ill_cfg['temp_threshold_c']} °C on {ill_cfg['min_episode_nights']}+ nights in a row, or +{ill_cfg['single_night_threshold_c']} °C on one night) are left out of the training comparisons.

## Findings

1. **{f1_head}** After a training day my HRV is {ci(q1['hrv_dev']['training_minus_rest'], ' ms')} and my lowest heart rate {ci(q1['rhr_dev']['training_minus_rest'], ' bpm')} compared with after {rest} rest. The average heart rate through the night agrees: {ci(q1['avg_hr_dev']['training_minus_rest'], ' bpm')}.{check_text} {hd_text}: {ci(q1['hrv_dev']['hard_minus_double'], ' ms')}. See `figures/fig03_weekend_slopes.png`.
2. **{f2_head}** The night before, I wake {hm(wk)} {earlier(wk)} {bed_join} {hm(bd)} {earlier(bd)}, so I sleep {sleep_words} {ci(q2['sleep_h'], ' h', 2)}. See `figures/fig04_sleep_diary.png`.
3. **{f3_head}** I found {ill['n_episodes']} illnesses ({ill['n_ill_nights']} nights). On those nights the lowest heart rate was {ci(ill['ill_minus_normal_rhr_dev'], ' bpm')} and breathing {ci(ill['ill_minus_normal_breath_dev'], ' per min', 2)}. Measured in typical night-to-night swings, skin temperature moved {fp.loc['temp_dev', 'change_in_sd']:+.1f}, average heart rate {fp.loc['avg_hr_dev', 'change_in_sd']:+.1f} and HRV {'only ' if abs(hrv_sd) < 1 else ''}{hrv_sd:+.1f}. See `figures/fig08_illness_fingerprint.png`.
4. {f4_text} See `figures/fig10_what_moves_hrv.png`.

## Limitations

Day types are my planned week; Oura saw the swim on only {s['coverage'].get('yes', 0)} of {s['coverage'].get('yes', 0) + s['coverage'].get('no', 0)} planned training days, and only mornings with a swim seen count as practice mornings. {limit_text} Every ± resamples whole weeks, because neighbouring nights are alike; with only {word(ill['n_episodes'])} {'illness' if ill['n_episodes'] == 1 else 'illnesses'}, the illness numbers are the least certain. The analysis reports many 95% intervals, so by chance about 1 in 20 could exclude 0 even without a real effect; a single interval that only just excludes 0 is a hint, not a finding. Ring measurements are estimates, not a medical ECG. One person, one year: the results describe me, not swimmers in general.

**Rebuild:** `python3 -m pip install -r requirements.txt` then `bash scripts/rebuild.sh` (details in `README.md`).
"""
    (RES / "report.md").write_text(text, encoding="utf-8")
    print(f"Report written to {(RES / 'report.md').relative_to(ROOT)} ({len(text.split())} words)")


if __name__ == "__main__":
    main()
