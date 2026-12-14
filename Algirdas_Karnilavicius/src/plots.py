"""Plots formatting, to save time"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from config import FIGURES_DIR

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


# same scientific format for all figures
def save_figure(filename, data_used=None):
    """Ticks inwards on all sides, bigger numbers, which data is shown written above the plot,
    then save into results/figures."""
    plt.tick_params(direction="in", top=True, right=True, labelsize=11)
    if data_used is not None:
        plt.title(data_used, loc="left", fontsize=10, color="0.3")
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    plt.savefig(FIGURES_DIR / filename, dpi=200, bbox_inches="tight")
    plt.close()


def hour_profile(weekday_rate, weekday_errors, weekend_rate, weekend_errors, peak, peak_error, filename, data_used):
    """Average crashes in each hour of one day, weekdays and weekends as two lines."""
    plt.figure(figsize=(8, 4.5))
    hours = np.arange(24) + 0.5           # 17:00-17:59 is drawn at 17.5
    plt.errorbar(hours, weekday_rate, yerr=weekday_errors, fmt="o-", color="black", label="Monday to Friday")
    plt.errorbar(hours, weekend_rate, yerr=weekend_errors, fmt="s--", color="0.55", mfc="white", label="Saturday and Sunday")
    # mark the busiest hour with its number
    top = np.argmax(weekday_rate)
    plt.text(hours[top] - 0.4, weekday_rate[top], f"{weekday_rate[top]:.1f}", ha="right", va="center", fontsize=11)
    # fitted evening peak
    minutes = round(peak % 1 * 60)
    plt.axvline(peak, color="tab:red", linestyle=":")
    plt.text(peak + 0.3, 2, f"evening peak\n{int(peak)}:{minutes:02d} ± {round(peak_error * 60)} min",
             color="tab:red", fontsize=11)
    plt.xticks(range(0, 25, 3), [f"{h:02d}:00" for h in range(0, 25, 3)])
    plt.xlim(0, 24)
    plt.ylim(0, max(weekday_rate) * 1.12)
    plt.grid(axis="y", color="0.9")      # light lines to read values off
    plt.xlabel("Time of day", fontsize=12)
    plt.ylabel("Crashes in that hour, per day", fontsize=12)
    plt.legend(frameon=False, fontsize=11, loc="upper left")
    save_figure(filename, data_used)


def bars(names, values, errors, ylabel, filename, data_used, average=None, average_label="", decimals=1):
    """Bar chart with error bars, the value on top of each bar and a dashed average line.
    The biggest bar is dark grey."""
    plt.figure(figsize=(7, 4.2))
    x = np.arange(len(values))
    colours = ["0.8"] * len(values)
    colours[np.argmax(values)] = "0.35"
    plt.bar(x, values, yerr=errors, capsize=4, color=colours, edgecolor="black")
    for i in range(len(values)):
        plt.text(x[i], values[i] + errors[i] + max(values) * 0.015, f"{values[i]:.{decimals}f}",
                 ha="center", va="bottom", fontsize=11,
                 bbox=dict(facecolor="white", edgecolor="none", pad=1))     # white box so the line does not cross the number
    if average is not None:
        plt.axhline(average, color="tab:red", linestyle="--", zorder=0, label=f"{average_label}: {average:.{decimals}f}")
        plt.legend(frameon=False, fontsize=11, loc="upper left")
    plt.xticks(x, names)
    plt.ylim(0, max(values) * 1.2)
    plt.ylabel(ylabel, fontsize=12)
    save_figure(filename, data_used)


def day_by_day(daily, filename, data_used):
    """One year day by day (left) and the same days stacked into a histogram (right).
    The blue band is how much days would differ by pure chance alone."""
    dates = pd.to_datetime(daily.index)
    mean = daily.mean()
    chance = np.sqrt(mean)                 # Poisson: chance alone spreads days by about sqrt(mean)
    plt.figure(figsize=(11, 4))
    # left: every day of the year
    plt.subplot(1, 4, (1, 3))
    plt.axhspan(mean - chance, mean + chance, color="tab:blue", alpha=0.2, label=f"chance alone (± {chance:.0f})")
    plt.plot(dates, daily.values, color="0.5", linewidth=0.8)
    fridays = dates.weekday == 4
    sundays = dates.weekday == 6
    plt.plot(dates[fridays], daily.values[fridays], "o", color="tab:red", markersize=4, label="Fridays")
    plt.plot(dates[sundays], daily.values[sundays], "o", color="black", markersize=4, label="Sundays")
    plt.axhline(mean, color="black", linestyle="--", linewidth=1, label=f"average {mean:.0f}")
    plt.xticks(pd.date_range(dates[0], periods=12, freq="MS"),
               ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
    plt.ylabel(f"Crashes per day, {dates[0].year}", fontsize=12)
    plt.legend(frameon=False, fontsize=10, loc="upper left", ncol=2)
    lowest, highest = daily.min() - 10, daily.max() + 25
    plt.ylim(lowest, highest)
    plt.tick_params(direction="in", top=True, right=True, labelsize=11)
    plt.title(data_used, loc="left", fontsize=10, color="0.3")
    # right: same days, stacked up
    plt.subplot(1, 4, 4)
    plt.hist(daily.values, bins=np.arange(lowest, highest, 10), orientation="horizontal",
             color="0.8", edgecolor="black")
    plt.axhspan(mean - chance, mean + chance, color="tab:blue", alpha=0.2)
    plt.ylim(lowest, highest)
    plt.xlabel("Number of days", fontsize=12)
    plt.tick_params(labelleft=False)
    save_figure(filename)


def season_plot(per_day, errors, single_years, function, params, chi2, ndf, filename, data_used):
    """Average crashes per day in each month, each single year as a thin line, and the cosine fit."""
    plt.figure(figsize=(8, 4.5))
    x = np.arange(12) + 0.5               # January is drawn at 0.5, its middle
    for i, (year, values) in enumerate(single_years.items()):
        plt.plot(x, values, "-", color="0.8", linewidth=1, label="single years" if i == 0 else None)
    plt.errorbar(x, per_day, yerr=errors, fmt="o", color="black", capsize=2, label="average, 2019-2025 without 2020")
    smooth_x = np.linspace(0, 12, 300)
    plt.plot(smooth_x, function(smooth_x, *params), color="tab:red",
             label=f"cosine fit, chi2/ndf = {chi2:.0f}/{ndf}")
    plt.annotate("August dip", xy=(x[7], per_day[7]), xytext=(x[7] - 2.5, per_day[7] - 12),
                 arrowprops=dict(arrowstyle="->"), fontsize=11)
    plt.xticks(x, MONTHS)
    plt.xlim(0, 12)
    plt.grid(axis="y", color="0.9")
    plt.ylabel("Crashes per day", fontsize=12)
    plt.legend(frameon=False, fontsize=10, loc="upper left")
    save_figure(filename, data_used)


def trend_plot(years, counts, errors, function, params, used, slope, slope_error, filename, data_used):
    """Crashes per year with the line fit. Years not used in the fit are open circles."""
    plt.figure(figsize=(6.4, 4.2))
    plt.errorbar(years[used], counts[used], yerr=errors[used], fmt="o", color="black", capsize=2, label="data")
    plt.errorbar(years[~used], counts[~used], yerr=errors[~used], fmt="o", color="black", mfc="white",
                 capsize=2, label="2020 lockdown, not in fit")
    smooth_x = np.linspace(years[0] - 0.3, years[-1] + 0.3, 100)
    plt.plot(smooth_x, function(smooth_x, *params), color="tab:red",
             label=f"line fit: {slope:.0f} ± {slope_error:.0f} per year")
    plt.xticks(years)
    plt.grid(axis="y", color="0.9")
    plt.xlabel("Year", fontsize=12)
    plt.ylabel("Crashes per year", fontsize=12)
    plt.legend(frameon=False, fontsize=10, loc="lower right")
    save_figure(filename, data_used)


def minute_plot(per_minute, filename, data_used):
    """Crashes at each minute of the day. Times written as :00 or :30 stand out, because
    police often round the time."""
    plt.figure(figsize=(8, 4.5))
    minutes = per_minute.index.values           # 0 = 00:00, 1 = 00:01 ... 1439 = 23:59
    hours = minutes / 60
    on_half_hour = minutes % 30 == 0
    on_five = (minutes % 5 == 0) & ~on_half_hour
    other = minutes % 5 != 0
    plt.plot(hours[other], per_minute.values[other], ".", color="0.6", markersize=4, label="other minutes")
    plt.plot(hours[on_five], per_minute.values[on_five], "o", color="tab:blue", markersize=3, label=":05, :10, :15 ...")
    plt.plot(hours[on_half_hour], per_minute.values[on_half_hour], "o", color="tab:red", markersize=4, label=":00 and :30")
    plt.yscale("log")
    plt.xticks(range(0, 25, 3), [f"{h:02d}:00" for h in range(0, 25, 3)])
    plt.xlim(0, 24)
    plt.xlabel("Time of day", fontsize=12)
    plt.ylabel("Crashes at that minute (log scale)", fontsize=12)
    plt.legend(frameon=False, fontsize=10, loc="upper left")
    save_figure(filename, data_used)
