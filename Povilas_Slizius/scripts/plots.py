#!/usr/bin/env python3
"""Draw the figures for the report and slides into results/figures/.

fig01_calendar.png             HRV the night after every day of the year
fig02_every_night.png          every night by day type: HRV, lowest and average heart rate
fig03_weekend_slopes.png       every training weekend: Saturday -> Sunday (rest) -> Monday
fig04_sleep_diary.png          a typical night before each kind of morning
fig05_week_dumbbell.png        bedtime, wake-up and sleep before each weekday
fig06_illness_episodes.png     the illnesses: temperature, breathing, heart rate, HRV
fig07_temp_vs_heart_rate.png   skin temperature against lowest heart rate, ill nights marked
fig08_illness_fingerprint.png  which signal reacts most on ill nights
fig09_predicted_vs_actual.png  prediction model: predicted against actual HRV
fig10_what_moves_hrv.png       prediction model: how much each factor changes HRV

Numbered in the order of the story. Reads data/processed/ and results/, so it runs
after analyse.py and model.py: python3 scripts/plots.py
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from week import FULL, Week  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
FIG = RES / "figures"

# One colour per meaning, used in every figure.
TEXT, MUTED, GRID, SHADE = "#191919", "#666666", "#e6e6e6", "#f2f2f2"
BLUE, ORANGE, AQUA, RED = "#257de0", "#f47230", "#00b894", "#ec4647"
TYPE_C = {"hard": BLUE, "double": ORANGE, "rest": AQUA}
ORDER = ["hard", "double", "rest"]
WEEK = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
W = None                               # the training week (week.Week), set in main()
SUM = {}                               # results/summary.json, for titles that state the finding


def hm(hours):
    """1.38 -> '1 h 23 min'."""
    m = int(round(abs(hours) * 60))
    return f"{m // 60} h {m % 60:02d} min" if m >= 60 else f"{m} min"
DIV = LinearSegmentedColormap.from_list("blue_red", [RED, "#efefef", BLUE])   # below / normal / above

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 200, "font.size": 11,
    "axes.edgecolor": MUTED, "axes.labelcolor": TEXT, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.axisbelow": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.titleweight": "bold", "axes.titlesize": 13,
    "axes.titlelocation": "left", "legend.frameon": False,
})


def boolcol(s):
    return s.astype("boolean").fillna(False).astype(bool)


def save(fig, name, note=None):
    if note:
        fig.text(0.01, 0.012, note, fontsize=8, color=MUTED)
        fig.tight_layout(rect=(0, 0.04, 1, 1))
    else:
        fig.tight_layout()
    fig.savefig(FIG / f"{name}.png")
    plt.close(fig)


def hhmm(h):
    m = int(round((h % 24) * 60)) % 1440
    return f"{m // 60:02d}:{m % 60:02d}"


def clock_axis(ax, first, last):
    t = np.arange(first, last + 1)
    ax.set_xticks(t, [f"{x % 24:02d}:00" for x in t], fontsize=9)


# ------------------------------------------------------------------ figures


def fig_calendar(days):
    start = days.index.min() - pd.Timedelta(days=days.index.min().weekday())
    norm = TwoSlopeNorm(vmin=-15, vcenter=0, vmax=15)
    fig, ax = plt.subplots(figsize=(14, 3.7))
    for d, v in days["after_hrv_dev"].clip(-15, 15).items():
        w, wd = (d - start).days // 7, d.weekday()
        ax.add_patch(Rectangle((w, 6 - wd), 0.9, 0.9, lw=0, color="#ffffff" if pd.isna(v) else DIV(norm(v))))
        if days.loc[d, "after_ill"]:
            ax.add_patch(Rectangle((w, 6 - wd), 0.9, 0.9, fill=False, ec=TEXT, lw=1.6))
        if days.loc[d, "planned"] == "meet":
            ax.plot(w + 0.45, 6 - wd + 0.45, "o", ms=3, color=TEXT)
    brk = days.index[days["period"] == "break"]
    if len(brk):
        w0, w1 = (brk.min() - start).days // 7, (brk.max() - start).days // 7
        ax.plot([w0, w1 + 0.9], [7.25, 7.25], color=MUTED, lw=2)
        ax.text((w0 + w1) / 2, 7.45, "holiday, no training", ha="center", fontsize=9, color=MUTED)
    ax.set_xlim(-0.5, (days.index.max() - start).days // 7 + 1.5)
    ax.set_ylim(-0.2, 8.1)
    ax.grid(False)
    ax.set_yticks([6.45 - i for i in range(7)], WEEK, fontsize=9)
    months = pd.date_range(days.index.min(), days.index.max(), freq="MS")
    ax.set_xticks([(m - start).days / 7 for m in months], [m.strftime("%b") for m in months], fontsize=9)
    for side in ["left", "bottom"]:
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)
    d = SUM["q1"]["hrv_dev"]["training_minus_rest"]["diff"]
    ax.set_title(f"After training my HRV is {abs(d):.0f} ms {'below' if d < 0 else 'above'} the level after rest days "
                 "(blue = above my normal, red = below)")
    cb = fig.colorbar(plt.cm.ScalarMappable(cmap=DIV, norm=norm), ax=ax, fraction=0.015, pad=0.01, ticks=[-15, 0, 15])
    cb.ax.set_yticklabels(["−15 ms", "normal", "+15 ms"], fontsize=8)
    cb.outline.set_visible(False)
    by_day = days.loc[~days["after_ill"], "after_hrv_dev"].groupby(days["weekday"]).median()
    bluest = by_day.idxmax()
    why = ": the night after my rest day" if bluest in W.rest else ""
    save(fig, "fig01_calendar",
         f"Black outline: probably ill.   Dot: meet day.   The {FULL[bluest]} row is the bluest{why}.")


def fig_every_night(train, rng):
    panels = [("after_hrv_dev", "ms vs my normal", "HRV"),
              ("after_rhr_dev", "bpm vs my normal", "Lowest heart rate"),
              ("after_avg_hr_dev", "bpm vs my normal", "Average heart rate")]
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.8))
    for ax, (col, unit, title) in zip(axes, panels):
        ax.axhline(0, color=MUTED, lw=1)
        for i, t in enumerate(ORDER):
            x = train.loc[train["planned"] == t, col].dropna()
            ax.plot(i + rng.uniform(-0.3, 0.3, len(x)), x, "o", ms=4, color=TYPE_C[t], alpha=0.45, mec="none")
            ax.plot([i - 0.38, i + 0.38], [x.median()] * 2, color=TEXT, lw=3)
            ax.text(i + 0.42, x.median(), f"{x.median():+.0f}", va="center", fontsize=10, fontweight="bold")
        ax.set_xticks(range(3), [f"{t}\n({W.short(W.of(t))})" for t in ORDER], fontsize=9)
        ax.set_ylabel(unit)
        ax.set_title(f"{title}, the night after", fontsize=12)
        ax.grid(axis="x", visible=False)
    save(fig, "fig02_every_night", "One dot per night (training period). Black line: median. Ill nights and meets left out.")


def morning_groups(tr):
    seen = tr["swim_morning"]
    late = W.name(W.late) if W.late else "late"
    return [(f"Before a {W.early_time} practice\n({W.short(W.early, ' / ')})", tr["planned"].eq("double") & seen, ORANGE),
            (f"Before a {late}\nmorning practice ({W.late_time})",
             tr["planned"].eq("hard") & tr["weekday"].isin(W.late) & seen, BLUE),
            (f"No morning practice\n({W.short(W.no_morning, ' / ')})",
             tr["weekday"].isin(W.no_morning) & tr["planned"].ne("meet"), AQUA)]


def fig_sleep_diary(tr):
    fig, ax = plt.subplots(figsize=(13, 3.9))
    for i, (name, mask, color) in enumerate(morning_groups(tr)):
        g = tr[mask].dropna(subset=["before_bed_clock", "before_wake_clock", "before_sleep_h"])
        if g.empty:
            continue
        bq = g["before_bed_clock"].quantile([.25, .5, .75]) + 12      # hours after the previous midnight
        wq = g["before_wake_clock"].quantile([.25, .5, .75]) + 24
        y = 2 - i
        ax.barh(y, wq[.5] - bq[.5], left=bq[.5], height=0.46, color=color)
        for q in (bq, wq):
            ax.plot([q[.25], q[.75]], [y, y], color=TEXT, lw=1.2, alpha=0.6)
            for e in (q[.25], q[.75]):
                ax.plot([e, e], [y - .09, y + .09], color=TEXT, lw=1.2, alpha=0.6)
        ax.text(bq[.25] - 0.1, y, f"in bed {hhmm(bq[.5])}", ha="right", va="center", fontsize=9)
        ax.text(wq[.75] + 0.1, y, f"up {hhmm(wq[.5])}", ha="left", va="center", fontsize=9)
        h = g["before_sleep_h"].median()
        ax.text((bq[.5] + wq[.5]) / 2, y, f"{int(h)} h {int(round(h % 1 * 60)):02d} min asleep  (n = {len(g)})",
                ha="center", va="center", fontsize=10, color="white", fontweight="bold")
    ax.set_yticks([2, 1, 0], [g[0] for g in morning_groups(tr)], fontsize=10)
    clock_axis(ax, 21, 34)
    ax.set_xlim(20.3, 34.6)
    ax.grid(axis="y", visible=False)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_title(f"A {W.early_time} practice costs {hm(SUM['q2']['sleep_h']['diff'])} of sleep the night before")
    save(fig, "fig04_sleep_diary", "Bars: median bedtime to median wake-up. Whiskers: middle half of the nights. "
         "Practice mornings: only days Oura saw the swim.")


def fig_week_dumbbell(tr):
    fig, ax = plt.subplots(figsize=(12, 4.6))
    latest = 34                                  # 10:00 the next morning, or later if needed
    for i, wd in enumerate(WEEK):
        g = tr[(tr["weekday"] == wd) & tr["planned"].ne("meet")]
        if wd in W.early or wd in W.late:
            g = g[g["swim_morning"]]
        g = g.dropna(subset=["before_bed_clock", "before_wake_clock"])
        if g.empty:
            continue
        b, w = g["before_bed_clock"].median() + 12, g["before_wake_clock"].median() + 24
        latest = max(latest, int(np.ceil(w)))
        c = ORANGE if wd in W.early else (BLUE if wd in W.late else AQUA)
        y = 6 - i
        ax.plot([b, w], [y, y], color=c, lw=5, solid_capstyle="round")
        ax.plot([b, w], [y, y], "o", color=c, ms=11, mec="white", mew=2)
        ax.text(w + 0.2, y, f"{g['before_sleep_h'].median():.1f} h", va="center", fontsize=10, fontweight="bold")
    ax.set_yticks(range(7), [f"{d} morning" for d in WEEK[::-1]])
    clock_axis(ax, 22, latest)
    ax.set_xlim(right=latest + 0.9)              # room for the hours label
    ax.grid(axis="y", visible=False)
    q2 = SUM["q2"]
    ax.set_title(f"Before {W.early_time} practices I get up {hm(q2['wake_clock']['diff'])} earlier, "
                 f"but go to bed only {hm(q2['bed_clock']['diff'])} earlier")
    late = f"blue: {W.name(W.late)} practice, " if W.late else ""
    save(fig, "fig05_week_dumbbell", f"Orange: {W.early_time} practice mornings, {late}green: no morning practice. "
         "Practice mornings: only days Oura saw the swim.")


def fig_illness(nights):
    eps = [g for _, g in nights[nights["ill"]].groupby("ill_episode")]
    if not eps:
        return
    rows = [("temp_dev", "skin temp\n(°C vs normal)", MUTED), ("breath", "breathing\n(per min)", "#8c5cd1"),
            ("rhr", "lowest HR\n(bpm)", RED), ("avg_hr", "average HR\n(bpm)", ORANGE), ("hrv", "HRV\n(ms)", BLUE)]
    fig, axes = plt.subplots(len(rows), len(eps), figsize=(13, 9.5), sharey="row", squeeze=False)
    for j, g in enumerate(eps):
        a, b = g.index.min() - pd.Timedelta(days=7), g.index.max() + pd.Timedelta(days=7)
        w = nights.loc[a:b]
        for i, (col, unit, color) in enumerate(rows):
            ax = axes[i, j]
            ax.axvspan(g.index.min() - pd.Timedelta(hours=12), g.index.max() + pd.Timedelta(hours=12),
                       color=RED, alpha=0.12, lw=0)
            ax.plot(w.index, w[col], "-o", color=color, ms=4, lw=1.8)
            ax.xaxis.set_major_locator(mdates.DayLocator(interval=6))
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
            ax.tick_params(axis="x", labelsize=8)
            if j == 0:
                ax.set_ylabel(unit, fontsize=9)
        axes[0, j].set_title(f"{g.index.min():%d %b} – {g.index.max():%d %b %Y}", fontsize=11)
    save(fig, "fig06_illness_episodes", "Each illness, a week before and after. Red band: nights flagged as probably ill.")


def fig_temp_vs_hr(nights, threshold, merge_gap):
    n = nights.dropna(subset=["temp_dev", "rhr_dev"])
    fig, ax = plt.subplots(figsize=(8, 5.5))
    ax.plot(n.loc[~n["ill"], "temp_dev"], n.loc[~n["ill"], "rhr_dev"], "o", ms=5, color=MUTED, alpha=0.35,
            mec="none", label="normal night")
    ax.plot(n.loc[n["ill"], "temp_dev"], n.loc[n["ill"], "rhr_dev"], "o", ms=9, color=RED, mec="white", mew=1.5,
            label="probably ill")
    ax.axvline(threshold, color=RED, ls="--", lw=1)
    y0 = ax.get_ylim()[0]
    ax.text(threshold + 0.03, y0 + 0.5, f"+{threshold} °C", color=RED, fontsize=9, va="bottom")
    ax.set_xlabel("skin temperature (°C above my normal)")
    ax.set_ylabel("lowest heart rate (bpm above my normal)")
    ax.legend(fontsize=9, loc="upper left")
    ax.set_title("Warm nights come with a higher heart rate")
    below = int((n.loc[n["ill"], "temp_dev"] < threshold).sum())
    nights_word = "night" if merge_gap == 1 else "nights"
    note = (f"Red dots left of the line: {below} cooler {'night' if below == 1 else 'nights'} in the middle of an illness, "
            f"counted with it (gaps of up to {merge_gap} {nights_word} are joined).") if below else None
    save(fig, "fig07_temp_vs_heart_rate", note)


def fig_predicted(pr, ms):
    fig, ax = plt.subplots(figsize=(6.5, 6.2))
    lim = (min(pr[["actual", "model"]].min()) - 3, max(pr[["actual", "model"]].max()) + 3)
    ax.plot(lim, lim, color=MUTED, lw=1, ls="--")
    ax.text(lim[1] - 1, lim[1] - 3, "perfect", ha="right", fontsize=9, color=MUTED, rotation=45)
    ax.plot(pr["model"], pr["actual"], "o", ms=6, color=BLUE, alpha=0.6, mec="white", mew=1)
    ax.set_xlim(lim)
    ax.set_ylim(lim)
    ax.set_aspect("equal")
    ax.set_xlabel("predicted HRV (ms)")
    ax.set_ylabel("actual HRV (ms)")
    model, base = ms["model"]["mae"], ms["guess_baseline"]["mae"]
    verdict = "no better than" if model > base - 0.2 else "better than"
    ax.set_title(f"The model misses by {model:.1f} ms a night,\n{verdict} guessing my baseline ({base:.1f} ms)",
                 fontsize=12)
    save(fig, "fig09_predicted_vs_actual",
         f"Average error {ms['model']['mae']:.1f} ms; just guessing my baseline: {ms['guess_baseline']['mae']:.1f} ms.")


def fig_weekend_slopes(ok):
    hrv = ok.loc[ok["period"] == "training", "after_hrv"]
    lines = []
    for sat in ok.index[(ok["weekday"] == "Sat") & (ok["period"] == "training")]:
        v = [hrv.get(sat + pd.Timedelta(days=k)) for k in range(3)]
        if all(pd.notna(x) for x in v):
            lines.append(v)
    if not lines:
        return
    lines = np.array(lines)
    fig, ax = plt.subplots(figsize=(7, 5.2))
    for v in lines:
        ax.plot([0, 1, 2], v, color=MUTED, alpha=0.25, lw=1)
    m = lines.mean(0)
    ax.plot([0, 1, 2], m, "-o", color=AQUA, lw=3.5, ms=10, mec="white", mew=2)
    for i, v in enumerate(m):
        ax.text(i, v + 1.8, f"{v:.0f} ms", ha="center", fontsize=11, fontweight="bold")
    ax.set_xticks([0, 1, 2], ["after Saturday\n(hard)", "after Sunday\n(rest)", "after Monday\n(double)"])
    ax.set_ylabel("HRV (ms)")
    ax.grid(axis="x", visible=False)
    ax.set_xlim(-0.3, 2.3)
    ax.set_title("Every weekend: HRV jumps after the rest day")
    save(fig, "fig03_weekend_slopes", f"Grey: each of {len(lines)} training weekends (ill nights and meets left out). Green: average.")


def fig_fingerprint(fp):
    if fp.empty:
        return
    fig, ax = plt.subplots(figsize=(10, 4.4))
    for i, (_, r) in enumerate(fp.iloc[::-1].iterrows()):
        z = r["change_in_sd"]
        ax.barh(i, z, color=RED if z > 0 else BLUE, height=0.55)
        ax.text(z + (0.08 if z >= 0 else -0.08), i, f"{z:+.1f}", va="center", ha="left" if z >= 0 else "right",
                fontsize=10, fontweight="bold")
    ax.axvline(0, color=TEXT, lw=1)
    lo = fp["change_in_sd"].min()
    if lo < 0:                                   # room for the value left of a negative bar
        ax.set_xlim(left=lo - 0.45)
    ax.set_yticks(range(len(fp)), fp["measure"].iloc[::-1])
    ax.set_xlabel("change on ill nights, in typical night-to-night swings (standard deviations)")
    ax.grid(axis="y", visible=False)
    top = fp.reindex(fp["change_in_sd"].abs().sort_values(ascending=False).index)
    hrv = fp.loc[fp["measure"].str.contains("HRV"), "change_in_sd"]
    first, second = (m.split(" (")[0] for m in top["measure"].iloc[:2])
    ax.set_title(f"When ill, {first} and {second} react most"
                 + (f",\nHRV hardly moves ({hrv.iloc[0]:+.1f})" if len(hrv) and abs(hrv.iloc[0]) < 1 else ""))
    save(fig, "fig08_illness_fingerprint", "1 = one typical night-to-night swing of a healthy night. Bigger bar = clearer warning signal.")


def fig_what_moves(coef):
    items = [("hard", "hard training day", 1), ("double", "double training day", 1), ("meet", "meet day", 1),
             ("break", "holiday day", 1), ("before_temp_dev", "+1 °C skin temperature last night", 1),
             ("before_sleep_h", "+1 h sleep last night", 1), ("day_length_h", "+1 h of daylight", 1),
             ("before_hrv_dev", "+10 ms HRV last night", 10)]
    items = [it for it in items if it[0] in coef.index]
    fig, ax = plt.subplots(figsize=(11, 4.8))
    for i, (k, lab, sc) in enumerate(items[::-1]):
        e, lo, hi = coef.loc[k, "estimate"] * sc, coef.loc[k, "lo"] * sc, coef.loc[k, "hi"] * sc
        ax.barh(i, e, color=RED if hi < 0 else (BLUE if lo > 0 else MUTED), height=0.55)
        ax.plot([lo, hi], [i, i], color=TEXT, lw=1.2)
        ax.text(max(hi, 0) + 0.25, i, f"{e:+.1f} ms", ha="left", va="center", fontsize=9, fontweight="bold")
    ax.axvline(0, color=TEXT, lw=1)
    ax.set_xlim(right=ax.get_xlim()[1] + 1.2)
    ax.set_yticks(range(len(items)), [lab for _, lab, _ in items[::-1]], fontsize=10)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("change in tonight's HRV (ms): day types compared with a rest day, others holding everything else equal")
    h = coef.loc["hard"] if "hard" in coef.index else None
    d = coef.loc["double"] if "double" in coef.index else None
    if h is not None and d is not None and h["hi"] < 0 and d["hi"] < 0:
        ax.set_title(f"A training day lowers tonight's HRV by about {abs(h['estimate'] + d['estimate']) / 2:.0f} ms "
                     f"(hard {h['estimate']:+.1f}, double {d['estimate']:+.1f} ms)", fontsize=12)
    elif h is not None and h["hi"] < 0:
        ax.set_title(f"A hard training day lowers tonight's HRV by {abs(h['estimate']):.1f} ms", fontsize=12)
    else:
        ax.set_title("What moves tonight's HRV")
    save(fig, "fig10_what_moves_hrv", "Red: clearly lowers HRV. Blue: clearly raises it. Grey: not clear (the line crosses 0). "
         "Lines: 95% intervals.")


def main():
    global W, SUM
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    SUM = json.loads((RES / "summary.json").read_text(encoding="utf-8"))
    W = Week(cfg)
    rng = np.random.default_rng(cfg["analysis"]["seed"])     # same jitter on every run
    FIG.mkdir(parents=True, exist_ok=True)
    days = pd.read_csv(ROOT / "data/processed/days.csv", parse_dates=["date"], index_col="date")
    nights = pd.read_csv(ROOT / "data/processed/nights.csv", parse_dates=["wake_date"], index_col="wake_date")
    for c in ["after_ill", "before_ill", "rest_mode", "swim_morning"]:
        days[c] = boolcol(days[c])
    nights["ill"] = boolcol(nights["ill"])
    # The same days as in analyse.py: no day next to a probably-ill night, no Rest Mode, no meets.
    ok = days[~days["after_ill"] & ~days["before_ill"] & ~days["rest_mode"] & days["planned"].ne("meet")]
    train = ok[ok["period"] == "training"]
    tr = days[(days["period"] == "training") & ~days["after_ill"] & ~days["before_ill"] & ~days["rest_mode"]]
    t = RES / "tables"

    # In story order: overview, training, sleep, illness, model.
    fig_calendar(days)
    fig_every_night(train, rng)
    fig_weekend_slopes(ok)
    fig_sleep_diary(tr)
    fig_week_dumbbell(tr)
    fig_illness(nights)
    fig_temp_vs_hr(nights, cfg["illness"]["temp_threshold_c"], cfg["illness"]["merge_gap_nights"])
    fig_fingerprint(pd.read_csv(t / "illness_fingerprint.csv"))
    fig_predicted(pd.read_csv(t / "model_test_predictions_hrv.csv", parse_dates=["date"], index_col="date"),
                  json.loads((RES / "model_summary.json").read_text(encoding="utf-8"))["model"]["hrv"])
    fig_what_moves(pd.read_csv(t / "model_coefficients_hrv.csv").set_index("term"))
    print(f"Figures written to {FIG.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
