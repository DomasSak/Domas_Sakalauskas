"""Part 2: what does the monitor show about the room?

Room CO2 follows the mass balance of a well-mixed room:

    dC/dt = G - k (C - C_out)

C is the CO2 concentration, C_out the outdoor level, G the CO2 that people
add (ppm/h) and k the air exchange rate (1/h): how many times per hour the
room air is replaced by outdoor air.

- Airing (window or door open): k is large, so C - C_out decays exponentially. Fitting
  ln(C - C_out) against time gives k.
- Room closed, nobody inside: G = 0, so the same fit gives the leak rate.
- Room closed, someone inside: CO2 rises; a straight-line fit gives ppm/h.
- Every airing also costs heat: the temperature drop shows how much.

Output: results/part2_*.csv, results/fig1_weekend.png, results/fig2_airings.png
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import (BLUE, CO2_LIMITS, CO2_OUTDOOR, INK, MUTED, ORANGE, load, save, save_table,
                    shade_airings, weekend_axis)

OPEN_FIT_MIN = 10   # minutes after opening used for the open-window fit
TREND_MIN_H = 1.0   # shortest closed-window stretch (hours) used for rise/fall fits


def summary_by_day(r):
    g = r.groupby("day", sort=False)
    over = lambda limit: g.co2_ppm.apply(lambda s: (s > limit).mean() * 100)
    table = pd.DataFrame({
        "co2_mean_ppm": g.co2_ppm.mean(), "co2_median_ppm": g.co2_ppm.median(),
        "co2_max_ppm": g.co2_ppm.max(),
        "time_over_1000_pct": over(CO2_LIMITS[0]), "time_over_2000_pct": over(CO2_LIMITS[1]),
        "temp_mean_c": g.temp_c.mean(), "rh_mean_pct": g.rh_pct.mean(),
    })
    c = r.co2_ppm
    table.loc["All"] = [c.mean(), c.median(), c.max(), (c > CO2_LIMITS[0]).mean() * 100,
                        (c > CO2_LIMITS[1]).mean() * 100, r.temp_c.mean(), r.rh_pct.mean()]
    table = table.round(1)
    table["co2_max_ppm"] = table.co2_max_ppm.astype(int)  # same text on every pandas version
    return table


def airing_decay(r, airings):
    """Air exchange rate k from the first OPEN_FIT_MIN minutes of each airing.

    Only the start is used because the room is often closed again well
    before the board detects the end of the airing.
    """
    rows, curves = [], []
    for _, a in airings.iterrows():
        part = r[(r.t_h >= a.start_h) & (r.t_h <= a.end_h)]
        part = part.loc[: part.co2_ppm.idxmin()]
        part = part[part.t_h <= a.start_h + OPEN_FIT_MIN / 60]
        excess = part.co2_ppm - CO2_OUTDOOR
        ok = excess > 20                       # the logarithm needs positive values
        t = (part.t_h[ok] - a.start_h).to_numpy()
        y = np.log(excess[ok].to_numpy())
        if len(t) < 5:
            continue                           # too short to fit
        slope, intercept = np.polyfit(t, y, 1)
        rows.append({"day": a.day, "start_time": a.start_time,
                     "co2_start_ppm": int(part.co2_ppm.iloc[0]), "fit_minutes": round(t[-1] * 60, 1),
                     "points": len(t), "exchange_rate_per_h": round(-slope, 2),
                     "half_time_min": round(np.log(2) / -slope * 60, 1),
                     "r2": round(np.corrcoef(t, y)[0, 1] ** 2, 3)})
        curves.append((f"{a.day} {a.start_time[:5]}", t, y, slope, intercept))
    return pd.DataFrame(rows), curves


def closed_trends(r, airings):
    """Stretches with the room closed where CO2 steadily rises or falls.

    CO2 is smoothed with a 15-minute rolling median; its change over the next
    30 minutes decides the trend (rising > 40 ppm/h, falling < -30 ppm/h).
    Stretches within 15 minutes of an airing or across a data gap are skipped.
    """
    r = r.copy()
    r["smooth"] = r.co2_ppm.rolling(31, center=True, min_periods=10).median()
    ahead = int(round(0.5 / r.t_h.diff().median()))
    rate = (r.smooth.shift(-ahead) - r.smooth) / 0.5
    near_airing = np.zeros(len(r), dtype=bool)
    for _, a in airings.iterrows():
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
        row = {"day": run.day.iloc[0], "start_time": run.time.iloc[0], "hours": round(hours, 1),
               "co2_start_ppm": int(c[0]), "co2_end_ppm": int(c[-1])}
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


def heat_cost(r, airings):
    """What each airing gained in air quality and lost in heat.

    Values come from the readings: from the opening to the lowest CO2 and
    lowest temperature within the airing, and how long the temperature
    took to come back to within 0.3 °C of where it started (empty if not
    within 3 hours). The board logs the airing start as the last reading
    before the drop, so the time window starts 1 minute earlier to include it.
    """
    rows = []
    for _, a in airings.iterrows():
        part = r[(r.t_h >= a.start_h - 1 / 60) & (r.t_h <= a.end_h)]
        if len(part) < 3:
            continue
        c0, t0, h0 = part.co2_ppm.iloc[0], part.temp_c.iloc[0], part.rh_pct.iloc[0]
        removed = (c0 - part.co2_ppm.min()) / (c0 - CO2_OUTDOOR) * 100
        after = r[r.t_h > part.t_h[part.temp_c.idxmin()]]
        back = after[(after.temp_c >= t0 - 0.3) & (after.t_h <= a.start_h + 3)]
        recovery_min = (back.t_h.iloc[0] - a.start_h) * 60 if len(back) else np.nan
        rows.append({"day": a.day, "start_time": a.start_time,
                     "minutes_detected": round(a.duration_s / 60, 1),
                     "co2_excess_removed_pct": round(removed),
                     "temp_drop_c": round(t0 - part.temp_c.min(), 2),
                     "rh_drop_pct": round(h0 - part.rh_pct.min(), 1),
                     "temp_back_within_0_3c_min": round(recovery_min, 0)})
    return pd.DataFrame(rows)


def plot_timeline(r, airings):
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 5.5), sharex=True,
                                   gridspec_kw={"height_ratios": [2.2, 1]})
    for ax in (ax1, ax2):
        shade_airings(ax, airings)
    ax1.plot(r.t_h, r.co2_ppm, color=INK, lw=1)
    for lim in CO2_LIMITS:
        ax1.axhline(lim, color=MUTED, ls=(0, (4, 3)), lw=0.9)
        ax1.text(72.3, lim, f"{lim}", color=MUTED, va="center", fontsize=9)
    ax1.set_ylim(400, 2200)
    ax1.set_ylabel("CO$_2$ (ppm)")
    ax1.set_title("CO$_2$ over the weekend (blue: airing, window or door open)")
    ax2.plot(r.t_h, r.temp_c, color=ORANGE, lw=1)
    ax2.set_ylabel("Temperature (°C)")
    ax2.set_title("Temperature")
    weekend_axis(ax2)
    save(fig, "fig1_weekend.png")


def plot_airings(decay_curves, k_open, cost):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.3))
    # Left: every airing scaled to 100 % excess CO2 at the start, with the median rate
    for _, t, y, slope, intercept in decay_curves:
        ax1.plot(t * 60, np.exp(y - y[0]) * 100, color=MUTED, lw=1, alpha=0.6)
    minutes = np.linspace(0, 10, 100)
    ax1.plot(minutes, 100 * np.exp(-k_open * minutes / 60), color=BLUE, lw=2.5)
    half = np.log(2) / k_open * 60
    ax1.plot([0, half, half], [50, 50, 0], color=BLUE, lw=0.9, ls=(0, (3, 2)))
    ax1.text(half + 0.15, 3, f"half gone: {half:.0f} min", color=BLUE)
    ax1.text(0.2, 12, f"blue: median, {k_open:.1f} air changes per hour", color=BLUE)
    ax1.set_xlim(0, 10.2)
    ax1.set_ylim(0, 105)
    ax1.set_xlabel("Minutes after the airing started")
    ax1.set_ylabel("Extra CO$_2$ left (%)")
    ax1.set_title("Airing: how fast the extra CO$_2$ goes (grey: each airing)")

    # Right: what each airing removed against how much it cooled the room
    ax2.scatter(cost.temp_drop_c, cost.co2_excess_removed_pct, s=70, color=BLUE,
                edgecolor="white", linewidth=1.5, zorder=3)
    for _, c in cost.iterrows():
        ax2.annotate(f"{c.minutes_detected:.0f} min", (c.temp_drop_c, c.co2_excess_removed_pct),
                     xytext=(7, -3), textcoords="offset points", color=MUTED, fontsize=9)
    ax2.set_xlim(-0.1, 3.6)
    ax2.set_ylim(0, 100)
    ax2.set_xlabel("Temperature drop (°C)")
    ax2.set_ylabel("Extra CO$_2$ removed (%)")
    ax2.set_title("Each airing: fresh air gained vs heat lost")
    save(fig, "fig2_airings.png")


def main():
    r, airings = load()
    days = summary_by_day(r)
    decay, decay_curves = airing_decay(r, airings)
    trends, _ = closed_trends(r, airings)
    cost = heat_cost(r, airings)

    save_table(days, "part2_summary_by_day.csv", index=True)
    save_table(decay, "part2_airing_decay.csv")
    save_table(trends, "part2_closed_window_trends.csv")
    save_table(cost, "part2_airing_heat_cost.csv")
    k_open = decay.exchange_rate_per_h.median()
    plot_timeline(r, airings)
    plot_airings(decay_curves, k_open, cost)

    k_closed = trends.leak_rate_per_h.median()
    print("PART 2  Room air\n")
    print(days.to_string(), "\n")
    print(decay.to_string(index=False), "\n")
    print(trends.to_string(index=False), "\n")
    print(cost.to_string(index=False), "\n")
    print(f"Airing:        k = {k_open:.1f} /h (half-time {np.log(2) / k_open * 60:.0f} min)")
    print(f"Room closed:   k = {k_closed:.2f} /h (empty room), "
          f"CO2 rise {trends.rise_ppm_per_h.median():.0f} ppm/h (room in use)")
    print(f"Airing exchanges air {k_open / k_closed:.0f} times faster\n")


if __name__ == "__main__":
    main()
