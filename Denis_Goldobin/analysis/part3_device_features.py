"""Part 3: do the device's automatic features work?

1. Airing detection. The board marks an airing when CO2 drops by 80 ppm or
   more within about 1.5 min, starting from 650 ppm or more. Here the CO2
   curve is scanned independently with a looser rule (a drop of 60 ppm or more
   within about 3 min) and every drop is compared with the board's detections.
   A simultaneous temperature drop hints at the window rather than the door.

2. Automatic monitor brightness. The PC program learns my preferred monitor
   brightness from the room light: tools/brightness_points.json holds the
   (lux, brightness) points I set by hand. The program fits a straight line in
   log10(1 + lux), as perceived brightness is roughly logarithmic. Points at
   0 % or 100 % are treated as limits ("at least this dark / bright"), not as
   exact values, because the monitor cannot go below 0 % or above 100 %.
   Here that fit is checked against my settings, and the weekend's light
   readings (only while the room is lit, 1 lux or more) are run through it.

Output: results/part3_*.csv, results/fig3_brightness.png
"""
import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import AQUA, INK, ROOT, load, save, save_table

SCAN_DROP_PPM = 60   # looser than the board's 80 ppm, to find near misses
SCAN_READINGS = 6    # about 3.3 minutes at one reading per 33 s
BRIGHTNESS_POINTS = ROOT / "tools" / "brightness_points.json"


def scan_drops(r, airings):
    drop = r.co2_ppm.shift(-SCAN_READINGS) - r.co2_ppm
    temp = r.temp_c.shift(-SCAN_READINGS) - r.temp_c
    rows, last = [], -1.0
    for i in r.index[drop <= -SCAN_DROP_PPM]:
        if r.t_h[i] - last > 0.25:            # one event per 15 minutes
            near = airings[(airings.start_h - r.t_h[i]).abs() < 0.2]
            rows.append({"day": r.day[i], "time": r.time[i], "t_h": r.t_h[i],
                         "co2_ppm": r.co2_ppm[i], "co2_drop_ppm": int(-drop[i]),
                         "temp_change_c": round(temp[i], 2),
                         "detected_by_board": len(near) > 0})
        last = r.t_h[i]
    return pd.DataFrame(rows)


def end_delay(r, airings):
    """Minutes between the lowest CO2 of an airing and the end the board logged.

    After the window or door closes, CO2 starts rising again, so the lowest point is
    a good estimate of the closing time.
    """
    rows = []
    for _, a in airings[airings.end_reason == "co2 rising"].iterrows():
        part = r[(r.t_h >= a.start_h) & (r.t_h <= a.end_h)]
        if len(part):
            rows.append((a.end_h - part.t_h[part.co2_ppm.idxmin()]) * 60)
    return pd.Series(rows)


def censored_line(x, y, rounds=5):
    """The PC program's fit (tools/auto_brightness.py, fit()).

    Start with the points strictly between 0 and 100 %. A point at 0 % joins
    the fit only if the line predicts more than 0 % there, a point at 100 %
    only if the line predicts less than 100 %. Repeat until nothing changes.
    """
    use = (y > 0) & (y < 100)
    for _ in range(rounds):
        slope, intercept = np.polyfit(x[use], y[use], 1)
        line = slope * x + intercept
        new = use | ((y <= 0) & (line > 0)) | ((y >= 100) & (line < 100))
        if (new == use).all():
            break
        use = new
    return slope, intercept, use


def brightness_fit():
    pts = pd.DataFrame(json.loads(BRIGHTNESS_POINTS.read_text()), columns=["lux", "brightness_pct"])
    x = np.log10(1 + pts.lux.to_numpy())
    y = pts.brightness_pct.to_numpy(dtype=float)
    slope, intercept, used = censored_line(x, y)
    pred = np.clip(slope * x + intercept, 0, 100)
    pts["used_in_fit"] = used
    pts["fitted_pct"] = pred.round(1)
    inner = (y > 0) & (y < 100)
    rmse = float(np.sqrt(np.mean((y[inner] - pred[inner]) ** 2)))
    return pts, slope, intercept, rmse


def plot(pts, slope, intercept):
    fig, ax = plt.subplots(figsize=(7, 4.3))
    lux = np.logspace(0, np.log10(5000), 300)
    ax.plot(lux, np.clip(slope * np.log10(lux) + intercept, 0, 100), color=AQUA, lw=2.5, zorder=2)
    ax.scatter(pts.lux + 1, pts.brightness_pct, s=60, color=INK, edgecolor="white", linewidth=1.5, zorder=3)
    ax.text(150, 40, f"fitted line: +{slope:.0f} % per 10x more light", color=AQUA, ha="left", va="top")
    ax.set_xscale("log")
    ax.set_xticks([1, 10, 100, 1000])
    ax.set_xticklabels(["1", "10", "100", "1000"])
    ax.set_ylim(-3, 105)
    ax.set_xlabel("Room light, 1 + lux (log scale)")
    ax.set_ylabel("Monitor brightness (%)")
    ax.set_title("Learned monitor brightness curve (dots: my settings)")
    save(fig, "fig3_brightness.png")


def main():
    r, airings = load()
    drops = scan_drops(r, airings)
    delays = end_delay(r, airings)
    pts, slope, intercept, rmse = brightness_fit()
    lux = r.lux[r.lux >= 1]                  # room lit
    weekend_brightness = np.clip(slope * np.log10(1 + lux) + intercept, 0, 100)
    detected = sum(drops.detected_by_board)
    usage = pd.Series({
        "lit_readings_pct": round(len(lux) / r.lux.notna().sum() * 100, 1),
        "share_at_0_to_10_pct": round((weekend_brightness <= 10).mean() * 100, 1),
        "share_at_100_pct": round((weekend_brightness >= 100).mean() * 100, 1),
        "median_brightness_pct": round(float(np.median(weekend_brightness)), 1),
    })

    save_table(drops.drop(columns="t_h"), "part3_co2_drops.csv")
    save_table(pts, "part3_brightness_points.csv")
    save_table(usage.rename("value").to_frame(), "part3_brightness_weekend.csv", index=True)
    plot(pts, slope, intercept)

    print("PART 3  Device features\n")
    print(drops.drop(columns="t_h").to_string(index=False), "\n")
    print(f"Board airings: {len(airings)}, all found by the scan: "
          f"{detected == len(airings)}; drops the board did not mark: {len(drops) - detected}")
    print(f"End of airing logged {delays.median():.1f} min after the CO2 minimum "
          f"(range {delays.min():.1f} to {delays.max():.1f})\n")
    print(pts.to_string(index=False))
    print(f"Program's fit: brightness = {slope:.1f} x log10(1 + lux) {intercept:+.1f}, clamped to 0-100 %")
    print(f"  0 % below {10 ** (-intercept / slope) - 1:.0f} lux, 100 % from {10 ** ((100 - intercept) / slope) - 1:.0f} lux; "
          f"RMS error on the in-between points {rmse:.1f} %")
    print(usage.to_string(), "\n")


if __name__ == "__main__":
    main()
