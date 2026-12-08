"""Analysis of one weekend of room air readings.

Question: how fast does CO2 build up in my room with the window closed,
and how well does opening the window (airing) bring it down?

Method: CO2 mass balance of a room, dC/dt = G - k (C - C_out), where G is the
CO2 added by people (ppm/h) and k the air exchange rate (1/h).

Input:  data/weekend.csv, data/airings_weekend.csv
Output: results/ (figures and tables)

Usage: python analysis/analyse_weekend.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # write files only, no window
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"

CO2_OUTDOOR = 420      # ppm, typical outdoor CO2 (the sensor was calibrated to it)
LIMITS = (1000, 2000)  # ppm, German UBA guidance: <1000 fine, 1000-2000 elevated, >2000 too high
OPEN_FIT_MIN = 10      # minutes after opening used for the open-window fit
TREND_MIN_H = 1.0      # shortest closed-window stretch (hours) used for rise/fall fits
DAY_START = {"Fri": 0, "Sat": 24, "Sun": 48}


def load():
    readings = pd.read_csv(DATA / "weekend.csv")
    airings = pd.read_csv(DATA / "airings_weekend.csv")

    # Cleaning: keep physically sensible CO2 values
    readings = readings[readings.co2_ppm.between(300, 10_000)].copy()
    # The first 2 readings after the board restarts (gap > 5 min) are unreliable
    gap = readings.t_h.diff() * 60 > 5
    after_gap = gap | gap.shift(1, fill_value=False)
    readings = readings[~after_gap].reset_index(drop=True)

    # Airing start and end as hours since Friday 00:00, like t_h in readings
    clock = pd.to_timedelta(airings.start_time).dt.total_seconds() / 3600
    airings["start_h"] = airings.day.map(DAY_START) + clock
    airings["end_h"] = airings.start_h + airings.duration_s / 3600
    return readings, airings


def summary_by_day(readings):
    g = readings.groupby("day", sort=False)
    table = pd.DataFrame({
        "co2_mean_ppm": g.co2_ppm.mean(),
        "co2_median_ppm": g.co2_ppm.median(),
        "co2_max_ppm": g.co2_ppm.max(),
        "time_over_1000_pct": g.co2_ppm.apply(lambda s: (s > LIMITS[0]).mean() * 100),
        "time_over_2000_pct": g.co2_ppm.apply(lambda s: (s > LIMITS[1]).mean() * 100),
        "temp_mean_c": g.temp_c.mean(),
        "rh_mean_pct": g.rh_pct.mean(),
    })
    whole = readings.co2_ppm
    table.loc["All"] = [whole.mean(), whole.median(), whole.max(),
                        (whole > LIMITS[0]).mean() * 100, (whole > LIMITS[1]).mean() * 100,
                        readings.temp_c.mean(), readings.rh_pct.mean()]
    return table.round(1)


def airing_decay(readings, airings):
    """Fit C(t) = C_out + (C0 - C_out) * exp(-k t) to the first minutes of each airing.

    k is the air exchange rate in 1/h: how many times per hour the room air is
    replaced by outdoor air while the window is open. Only the first
    OPEN_FIT_MIN minutes are used, because the window is often closed again
    before the detected end of the airing.
    """
    rows, curves = [], []
    for _, a in airings.iterrows():
        part = readings[(readings.t_h >= a.start_h) & (readings.t_h <= a.end_h)]
        part = part.loc[: part.co2_ppm.idxmin()]          # start to lowest CO2
        part = part[part.t_h <= a.start_h + OPEN_FIT_MIN / 60]
        excess = part.co2_ppm - CO2_OUTDOOR
        ok = excess > 20                                   # log needs positive values
        t = (part.t_h[ok] - a.start_h).to_numpy()
        y = np.log(excess[ok].to_numpy())
        if len(t) < 5:
            continue
        slope, intercept = np.polyfit(t, y, 1)
        r2 = np.corrcoef(t, y)[0, 1] ** 2
        rows.append({"day": a.day, "start_time": a.start_time,
                     "co2_start_ppm": int(part.co2_ppm.iloc[0]),
                     "co2_min_ppm": int(part.co2_ppm.min()),
                     "fit_minutes": round(t[-1] * 60, 1), "points": len(t),
                     "exchange_rate_per_h": round(-slope, 2),
                     "half_time_min": round(np.log(2) / -slope * 60, 1),
                     "r2": round(r2, 3)})
        curves.append((f"{a.day} {a.start_time[:5]}", t, y, slope, intercept))
    return pd.DataFrame(rows), curves


def closed_trends(readings, airings):
    """Find stretches with the window closed where CO2 steadily rises or falls.

    Rising: someone is in the room and breathes out CO2.
    Falling: the room is empty and CO2 leaks out slowly through the closed window.
    CO2 is smoothed with a 15 min rolling median, and the change over the next
    30 min decides the trend. Stretches near an airing or a data gap are skipped.
    """
    r = readings.copy()
    r["smooth"] = r.co2_ppm.rolling(31, center=True, min_periods=10).median()
    step = r.t_h.diff().median()                       # about 30 s in hours
    ahead = int(round(0.5 / step))                      # 30 min ahead
    rate = (r.smooth.shift(-ahead) - r.smooth) / 0.5    # ppm per hour
    near_airing = np.zeros(len(r), dtype=bool)
    for _, a in airings.iterrows():                     # skip airing +- 15 min
        near_airing |= r.t_h.between(a.start_h - 0.25, a.end_h + 0.25).to_numpy()
    gap = (r.t_h.diff() * 60 > 5).to_numpy()
    trend = np.where(rate > 40, 1, np.where(rate < -30, -1, 0))
    trend[near_airing] = 0

    rows, curves = [], []
    run_id = np.cumsum((np.diff(trend, prepend=0) != 0) | gap)
    for _, run in r.groupby(run_id):
        kind = trend[run.index[0]]
        hours = run.t_h.iloc[-1] - run.t_h.iloc[0]
        if kind == 0 or hours < TREND_MIN_H:
            continue
        t = (run.t_h - run.t_h.iloc[0]).to_numpy()
        c = run.co2_ppm.to_numpy()
        row = {"day": run.day.iloc[0], "start_time": run.time.iloc[0],
               "hours": round(hours, 1), "co2_start_ppm": int(c[0]), "co2_end_ppm": int(c[-1])}
        if kind == 1:
            slope, intercept = np.polyfit(t, c, 1)
            r2 = np.corrcoef(t, c)[0, 1] ** 2
            row.update(trend="rising", rise_ppm_per_h=round(slope), leak_rate_per_h=np.nan)
            curves.append((f"{row['day']} {row['start_time'][:5]}", t, c, slope, intercept))
        else:
            y = np.log(c - CO2_OUTDOOR)
            slope, intercept = np.polyfit(t, y, 1)
            r2 = np.corrcoef(t, y)[0, 1] ** 2
            row.update(trend="falling", rise_ppm_per_h=np.nan, leak_rate_per_h=round(-slope, 2))
        row["r2"] = round(r2, 3)
        rows.append(row)
    return pd.DataFrame(rows), curves


def plot_timeline(readings, airings):
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 6), sharex=True,
                                   gridspec_kw={"height_ratios": [2, 1]})
    for ax in (ax1, ax2):
        for _, a in airings.iterrows():
            ax.axvspan(a.start_h, a.end_h, color="tab:blue", alpha=0.15, lw=0)
    ax1.plot(readings.t_h, readings.co2_ppm, color="black", lw=0.8)
    for lim, col in zip(LIMITS, ("orange", "red")):
        ax1.axhline(lim, color=col, ls="--", lw=1, label=f"{lim} ppm")
    ax1.set_ylabel("CO$_2$ (ppm)")
    ax1.legend(loc="upper right")
    ax1.set_title("Room air over the weekend (blue: window open)")
    ax2.plot(readings.t_h, readings.temp_c, color="tab:red", lw=0.8)
    ax2.set_ylabel("Temperature (°C)", color="tab:red")
    ax3 = ax2.twinx()
    ax3.plot(readings.t_h, readings.rh_pct, color="tab:green", lw=0.8)
    ax3.set_ylabel("RH (%)", color="tab:green")
    ax2.set_xticks(range(0, 73, 6))
    ax2.set_xticklabels([f"{['Fri', 'Sat', 'Sun', ''][h // 24]} {h % 24:02d}h" if h % 24 == 0
                         else f"{h % 24:02d}h" for h in range(0, 73, 6)])
    ax2.set_xlim(0, 72)
    fig.tight_layout()
    fig.savefig(RESULTS / "fig1_weekend_timeline.png", dpi=150)
    plt.close(fig)


def plot_fits(curves, name, title, ylabel, log=False):
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.set_prop_cycle(color=plt.cm.tab20(np.linspace(0, 1, 20)))  # distinct colours
    for label, t, y, slope, intercept in curves:
        line, = ax.plot(t * 60, np.exp(y) if log else y, ".", ms=4, label=label)
        fit = slope * t + intercept
        ax.plot(t * 60, np.exp(fit) if log else fit, "-", color=line.get_color(), lw=1)
    if log:
        ax.set_yscale("log")
    ax.set_xlabel("Minutes")
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(RESULTS / name, dpi=150)
    plt.close(fig)


def main():
    RESULTS.mkdir(exist_ok=True)
    readings, airings = load()

    days = summary_by_day(readings)
    decay, decay_curves = airing_decay(readings, airings)
    trends, rise_curves = closed_trends(readings, airings)
    days.to_csv(RESULTS / "summary_by_day.csv")
    decay.to_csv(RESULTS / "airing_decay.csv", index=False)
    trends.to_csv(RESULTS / "closed_window_trends.csv", index=False)

    plot_timeline(readings, airings)
    plot_fits(decay_curves, "fig2_airing_decay.png",
              "CO$_2$ above outdoor level while the window is open",
              "CO$_2$ - 420 ppm (log scale)", log=True)
    plot_fits(rise_curves, "fig3_buildup.png",
              "CO$_2$ build-up with the window closed", "CO$_2$ (ppm)")

    pd.set_option("display.width", 120)
    print(f"{len(readings)} readings after cleaning\n")
    print(days.to_string(), "\n")
    print(decay.to_string(index=False), "\n")
    print(trends.to_string(index=False), "\n")
    print(f"Median air exchange rate with the window open: {decay.exchange_rate_per_h.median():.1f} /h "
          f"(half-time {decay.half_time_min.median():.0f} min)")
    print(f"Median CO2 rise with the window closed and the room in use: "
          f"{trends.rise_ppm_per_h.median():.0f} ppm/h")
    print(f"Median air exchange rate with the window closed (empty room): "
          f"{trends.leak_rate_per_h.median():.2f} /h")
    print(f"Results written to {RESULTS.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
