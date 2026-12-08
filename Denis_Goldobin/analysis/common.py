"""Shared loading, cleaning and plotting helpers for the analysis scripts."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # write image files only, no windows
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"

CO2_OUTDOOR = 420          # ppm, outdoor CO2 (the sensor was calibrated to 420 ppm outdoors)
CO2_LIMITS = (1000, 2000)  # ppm, German UBA guidance: fine / elevated / too high
DAY_START = {"Fri": 0, "Sat": 24, "Sun": 48}  # hours since Friday 00:00

# Plot colours and style
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
plt.rcParams.update({
    "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.edgecolor": MUTED, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.axisbelow": True, "legend.frameon": False,
})


def load_raw():
    """Readings exactly as logged, plus the airings the board detected."""
    readings = pd.read_csv(DATA / "weekend.csv")
    airings = pd.read_csv(DATA / "airings_weekend.csv")
    clock = pd.to_timedelta(airings.start_time).dt.total_seconds() / 3600
    airings["start_h"] = airings.day.map(DAY_START) + clock
    airings["end_h"] = airings.start_h + airings.duration_s / 3600
    return readings, airings


def clean(readings):
    """Drop impossible CO2 values, readings that go back in time, and the
    first 2 readings after a restart.

    A restart shows up as a gap of more than 5 minutes between readings.
    Right after a reboot the board can log one reading with a clock that is
    still a little behind. Part 1 (data quality) explains why these rows go.
    """
    r = readings[readings.co2_ppm.between(300, 10_000)]
    r = r[r.t_h >= r.t_h.cummax()]
    gap = r.t_h.diff() * 60 > 5
    after_gap = gap | gap.shift(1, fill_value=False)
    return r[~after_gap].reset_index(drop=True)


def load():
    readings, airings = load_raw()
    return clean(readings), airings


def shade_airings(ax, airings):
    for h in (24, 48):                     # midnight lines
        ax.axvline(h, color=GRID, lw=1.2, zorder=0)
    for _, a in airings.iterrows():
        ax.axvspan(a.start_h, a.end_h, color=BLUE, alpha=0.18, lw=0)


def weekend_axis(ax):
    """X axis in hours since Friday 00:00, labelled with day and hour."""
    ticks = range(0, 73, 6)
    ax.set_xticks(ticks)
    ax.set_xticklabels([["Fri", "Sat", "Sun", ""][h // 24] if h % 24 == 0 else f"{h % 24}:00"
                        for h in ticks])
    ax.set_xlim(0, 72)


def save(fig, name):
    RESULTS.mkdir(exist_ok=True)
    fig.tight_layout()
    fig.savefig(RESULTS / name, dpi=150, facecolor="white")
    plt.close(fig)


def save_table(df, name, index=False):
    RESULTS.mkdir(exist_ok=True)
    df.to_csv(RESULTS / name, index=index)

