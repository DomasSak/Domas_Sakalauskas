"""The one-page report (report.pdf), drawn with matplotlib only.

Every number in the text is read from the result tables in results/ (or
recomputed with the same functions as Part 3), and the figures are the PNGs
that Parts 2 and 3 saved. So after a change in the data or the analysis,
python analysis/run_all.py rebuilds the report too.

Usage: python analysis/make_report.py   (after run_all.py has made results/)
Output: report.pdf in the project folder
"""
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch

from common import BLUE, CO2_OUTDOOR, MUTED, ORANGE, AQUA, RESULTS, ROOT, load
from part3_device_features import brightness_fit, end_delay

plt.rcParams["pdf.fonttype"] = 42   # embed TrueType fonts, so the text can be selected and searched

# Page geometry in points (1/72 inch), A4
PAGE_W, PAGE_H = 595.28, 841.89
LEFT, RIGHT, TOP, BOTTOM, GAP = 31, 31, 22, 18, 14
COL_W = (PAGE_W - LEFT - RIGHT - GAP) / 2
INK = "#191919"
SERIF, SANS = "DejaVu Serif", "DejaVu Sans"   # both ship with matplotlib
BODY = 6.8                                     # body text size (pt)


# ---------------------------------------------------------------- numbers
def numbers():
    """Every number the text uses, from the result tables."""
    t = lambda name, **kw: pd.read_csv(RESULTS / name, **kw)
    samp = t("part1_sampling.csv", index_col=0)["value"]
    noise = t("part1_noise.csv").set_index("signal")["noise_robust_sd"]
    light = t("part1_light.csv", index_col=0)["value"]
    days = t("part2_summary_by_day.csv", index_col=0)
    decay = t("part2_airing_decay.csv")
    trends = t("part2_closed_window_trends.csv")
    cost = t("part2_airing_heat_cost.csv")
    drops = t("part3_co2_drops.csv")

    rise = trends.rise_ppm_per_h.dropna()
    leak = trends.leak_rate_per_h.dropna()
    k = decay.exchange_rate_per_h
    k_open, k_closed, G = k.median(), leak.median(), rise.median()
    short = cost[cost.minutes_detected < 20]
    best = short.loc[short.co2_excess_removed_pct.idxmax()]
    missed = drops[~drops.detected_by_board]

    # Airing for 10 min every 3 h, steady state of the one-box model (leak ignored):
    # the excess before airing E rises by 3 h x G and 10 min of airing keeps exp(-k/6) of it.
    keep = np.exp(-k_open * 10 / 60)
    high = 3 * G / (1 - keep)
    r, airings = load()
    pts, slope, intercept, rmse = brightness_fit()
    return dict(
        readings=int(samp["readings"]), interval=float(samp["median_interval_s"]),
        interval_range=samp["interval_5_95_pct_s"], coverage=float(samp["coverage_pct"]),
        longest_gap=float(samp["longest_gap_min"]), removed=int(samp["rows_removed_by_cleaning"]),
        noise_co2=noise["co2_ppm"], noise_t=noise["temp_c"],
        dark=float(light["dark_under_1_lux_pct"]), corr=float(light["corr_log_lux_vs_temp"]),
        over1000=days.loc["All", "time_over_1000_pct"], over2000=days.loc["All", "time_over_2000_pct"],
        co2_mean=days.loc["All", "co2_mean_ppm"], co2_max=int(days.loc["All", "co2_max_ppm"]),
        G=G, G_n=len(rise), G_min=rise.min(), G_max=rise.max(),
        k_closed=k_closed, leak_n=len(leak), leak_min=leak.min(), leak_max=leak.max(),
        k_open=k_open, k_n=len(k), k_min=k.min(), k_max=k.max(),
        r2_min=decay.r2.min(), r2_max=decay.r2.max(),
        half=np.log(2) / k_open * 60, ratio=k_open / k_closed,
        to_1000=(1000 - 450) / G,
        best_pct=int(best.co2_excess_removed_pct), best_min=best.minutes_detected,
        best_dt=best.temp_drop_c, best_back=best.temp_back_within_0_3c_min,
        long_dt=cost[cost.minutes_detected >= 50].temp_drop_c.max(),
        cycle_low=CO2_OUTDOOR + high * keep, cycle_high=CO2_OUTDOOR + high,
        n_drops=len(drops), n_found=int(drops.detected_by_board.sum()), n_missed=len(missed),
        missed_no_cooling=int((missed.temp_change_c > -0.3).sum()),
        n_airings=len(airings), delay=end_delay(r, airings).median(),
        slope=slope, intercept=intercept, rmse=rmse, n_points=len(pts),
    )


# ---------------------------------------------------------------- page layout
class Page:
    """A minimal text layout on a matplotlib figure, in points from the top left."""

    def __init__(self):
        self.fig = plt.figure(figsize=(PAGE_W / 72, PAGE_H / 72), dpi=72)
        self.renderer = self.fig.canvas.get_renderer()
        self.col, self.y, self.col_top = 0, TOP, TOP

    # coordinates and primitives
    def fx(self, x):
        return x / PAGE_W

    def fy(self, y):
        return 1 - y / PAGE_H

    def text(self, x, y, s, prop, color=INK, **kw):
        self.fig.text(self.fx(x), self.fy(y), s, fontproperties=prop, color=color, va="baseline", **kw)

    def hline(self, x0, x1, y, lw=0.6, color=INK):
        self.fig.add_artist(Line2D([self.fx(x0), self.fx(x1)], [self.fy(y)] * 2, lw=lw, color=color))

    def width(self, s, prop):
        return self.renderer.get_text_width_height_descent(s, prop, ismath=False)[0]

    # text with **bold** runs, wrapped and justified
    def wrap(self, markup, w, size, family, color):
        words = []
        for i, part in enumerate(markup.split("**")):
            prop = FontProperties(family=family, size=size, weight="bold" if i % 2 else "normal")
            for word in part.split():
                words.append((word, prop, self.width(word, prop), color if i % 2 == 0 else INK))
        space = self.width(" ", FontProperties(family=family, size=size))
        lines, line, used = [], [], 0.0
        for word in words:
            need = word[2] + (space if line else 0)
            if line and used + need > w:
                lines.append(line)
                line, used = [], 0.0
                need = word[2]
            line.append(word)
            used += need
        if line:
            lines.append(line)
        return lines, space

    def draw_line(self, line, x, y, w, space, justify):
        gaps = len(line) - 1
        extra = (w - sum(word[2] for word in line) - gaps * space) / gaps if justify and gaps else 0
        for word, prop, wid, color in line:
            self.text(x, y, word, prop, color)
            x += wid + space + extra

    def block(self, markup, x, y, w, size=BODY, family=SERIF, lead=1.28, color=INK, justify=True):
        """Draw a paragraph at a fixed place; return its height."""
        lines, space = self.wrap(markup, w, size, family, color)
        for i, line in enumerate(lines):
            self.draw_line(line, x, y + size * (0.85 + i * lead), w, space, justify and i < len(lines) - 1)
        return len(lines) * size * lead

    # flowing content in two columns
    @property
    def x(self):
        return LEFT + self.col * (COL_W + GAP)

    def need(self, h):
        if self.y + h > PAGE_H - BOTTOM and self.col == 0:
            self.col, self.y = 1, self.col_top

    def para(self, markup, size=BODY, family=SERIF, lead=1.28, color=INK, after=3.0, justify=True):
        lines, space = self.wrap(markup, COL_W, size, family, color)
        for i, line in enumerate(lines):
            self.need(size * lead)
            self.draw_line(line, self.x, self.y + size * 0.85, COL_W, space, justify and i < len(lines) - 1)
            self.y += size * lead
        self.y += after

    def heading(self, s):
        self.need(30)
        self.y += 2
        self.text(self.x, self.y + 7.5, s, FontProperties(family=SANS, size=8.2, weight="bold"))
        self.y += 11.5

    def caption(self, markup, x=None, w=None):
        x, w = (self.x, COL_W) if x is None else (x, w)
        return self.block(markup, x, self.y, w, size=5.9, family=SANS, lead=1.28, color=MUTED, justify=False)

    def image(self, img, x, y, w):
        h = w * img.shape[0] / img.shape[1]
        ax = self.fig.add_axes([self.fx(x), self.fy(y + h), w / PAGE_W, h / PAGE_H])
        ax.imshow(img, interpolation="none")  # embed the PNG pixels unchanged
        ax.set_axis_off()
        return h

    def figure(self, img, caption):
        h = COL_W * img.shape[0] / img.shape[1]
        self.need(h + 20)
        self.y += 1.5 + self.image(img, self.x, self.y + 1.5, COL_W) + 2.5
        self.y += self.caption(caption) + 4


# ---------------------------------------------------------------- content
def diagram(page, x, y, w):
    """System overview: sensors, board, PC program, monitor (drawn in 400 x 112 units)."""
    h = w * 112 / 400
    ax = page.fig.add_axes([page.fx(x), page.fy(y + h), w / PAGE_W, h / PAGE_H])
    ax.set_xlim(0, 400)
    ax.set_ylim(112, 0)
    ax.set_axis_off()
    s = w / 400                      # points per unit
    sans = lambda size, bold=False: FontProperties(family=SANS, size=size * s, weight="bold" if bold else "normal")

    def box(x0, y0, bw, bh, edge, face, title, lines):
        ax.add_patch(FancyBboxPatch((x0, y0), bw, bh, boxstyle="round,pad=0,rounding_size=4",
                                    ec=edge, fc=face, lw=0.8))
        ax.text(x0 + bw / 2, y0 + 15, title, ha="center", va="baseline", fontproperties=sans(8.4, True), color=INK)
        for i, line in enumerate(lines):
            ax.text(x0 + bw / 2, y0 + 27 + i * 12, line, ha="center", va="baseline", fontproperties=sans(7.2), color=MUTED)

    box(2, 8, 78, 40, BLUE, "#eef4fc", "SCD30", ["CO₂ · T · RH"])
    box(2, 62, 78, 40, BLUE, "#eef4fc", "BH1750", ["light (lux)"])
    box(128, 8, 112, 94, INK, "white", "ESP32-S3 board",
        ["touchscreen 480×320", "airing detector", "microSD: CSV logs", "themes, GIFs, config", "WiFi → forecast"])
    box(290, 8, 108, 40, ORANGE, "#fdf1ea", "PC program", ["brightness · FPS · backup"])
    box(290, 62, 108, 40, AQUA, "#e9f8f4", "Monitor", ["brightness 0–100 %"])
    arrow = dict(arrowstyle="-|>", color="#555555", lw=0.8, mutation_scale=6, shrinkA=0, shrinkB=0)
    for (x0, y0), (x1, y1) in [((80, 28), (128, 28)), ((80, 82), (128, 82)), ((344, 48), (344, 62))]:
        ax.annotate("", (x1, y1), (x0, y0), arrowprops=arrow)
    ax.annotate("", (290, 28), (240, 28), arrowprops=dict(arrow, arrowstyle="<|-|>"))
    for tx, ty, label in [(104, 24, "I²C"), (104, 78, "I²C"), (265, 24, "USB"), (265, 40, "lux ↔ FPS")]:
        ax.text(tx, ty, label, ha="center", va="baseline", fontproperties=sans(6.6), color=MUTED)
    ax.text(349, 57, "DDC/CI", va="baseline", fontproperties=sans(6.6), color=MUTED)
    return h


def table(page, rows):
    """Booktabs-style table: quantity | value (right-aligned) | note."""
    size, lead = 6.0, 9.6
    page.need(lead * (len(rows) + 1) + 6)
    x, w = page.x, COL_W
    cols = [x + 2, x + w * 0.66, x + w * 0.69]
    bold = FontProperties(family=SANS, size=size, weight="bold")
    norm = FontProperties(family=SANS, size=size)
    page.hline(x, x + w, page.y, lw=0.8)
    y = page.y + lead - 2.6
    for i, (a, b, c) in enumerate([("Quantity", "Value", "Note")] + rows):
        prop = bold if i == 0 else norm
        page.text(cols[0], y, a, prop)
        page.text(cols[1], y, b, prop, ha="right")
        page.text(cols[2], y, c, prop, color=INK if i == 0 else MUTED)
        if i == 0:
            page.hline(x, x + w, y + 3, lw=0.5)
        y += lead
    page.hline(x, x + w, y - lead + 3, lw=0.8)
    page.y = y - lead + 7


def build():
    n = numbers()
    page = Page()
    full_w = PAGE_W - LEFT - RIGHT

    # Title, byline, abstract
    page.text(PAGE_W / 2, 40, "A desk CO₂ monitor built on an ESP32: design, and a weekend of room-air data",
              FontProperties(family=SANS, size=12.6, weight="bold"), ha="center")
    page.text(PAGE_W / 2, 53, "Denis Goldobin · Course project, “Best Research and Data Analysis Practices from CERN” "
              "· December 2026", FontProperties(family=SANS, size=7.4), color=MUTED, ha="center")
    page.hline(LEFT, PAGE_W - RIGHT, 61)
    h = page.block(
        f"**ABSTRACT.** I built a desk display from an ESP32-S3 touchscreen board with an NDIR CO₂ sensor "
        f"(Sensirion SCD30) and a light sensor (BH1750). It shows the room air, a forecast and game statistics, "
        f"logs a reading about every 30 s to an SD card, detects airings, and lets a PC program set the monitor "
        f"brightness from the room light. From one weekend of logs ({n['readings']:,} readings, November 2026) I "
        f"checked the data quality, measured the room's ventilation with a one-box CO₂ mass balance and tested two "
        f"of the device's features. The readings are precise (CO₂ noise ≈ {n['noise_co2']:.1f} ppm) and cover "
        f"{n['coverage']:.0f} % of the time. CO₂ was above 1000 ppm for {n['over1000']:.0f} % of the weekend. With "
        f"one person in the closed room it rose by a median of {n['G']:.0f} ppm h⁻¹. The closed room exchanged "
        f"{n['k_closed']:.2f} air changes h⁻¹, and airing raised this about {n['ratio']:.0f}-fold to "
        f"{n['k_open']:.1f} h⁻¹, so the extra CO₂ halved in about {n['half']:.0f} min. The on-board detector "
        f"caught all {n['n_found']} fast airings but missed {n['n_missed']} slower drops, and it logged airing ends "
        f"about {n['delay']:.0f} min late. The learned brightness curve gives +{n['slope']:.0f} % monitor brightness "
        f"per tenfold increase in light, with a {n['rmse']:.1f} % RMS scatter around the fit.",
        LEFT, 65, full_w, size=7.2)
    page.hline(LEFT, PAGE_W - RIGHT, 65 + h + 3)
    page.y = page.col_top = 65 + h + 11

    # Left column
    page.heading("1. Introduction")
    page.para("People breathe out CO₂, so indoor CO₂ is a common stand-in for how well a room is ventilated. The "
              "German Environment Agency (UBA) rates levels below 1000 ppm as fine, 1000–2000 ppm as elevated and "
              "above 2000 ppm as too high. I wanted a device on my desk that makes this visible, logs it, and is "
              "useful enough to keep running. This report asks three questions. (i) Can its data be trusted? "
              "(ii) How fast does the room's air go stale, and how fast does airing fix it? (iii) Do the device's "
              "own features, airing detection and auto-brightness, work?")
    page.heading("2. The device")
    page.para("**Hardware.** An ESP32-S3 board (8 MB PSRAM, 16 MB flash) with a 3.5″ 480×320 ST77922 capacitive "
              "touchscreen and a microSD slot. The SCD30 (CO₂, temperature, humidity; 30 s interval, automatic "
              "self-calibration on) and the BH1750 (illuminance) share the I²C bus. **Firmware** (Arduino): the "
              "screen shows CO₂ as the mean of the last four readings with a trend graph, temperature, humidity "
              "and light. It also shows a GIF, a three-view Windguru forecast and 14 visual themes (Fig. 1). It "
              "warns at 1200 ppm and predicts when that level will be reached. A reading is written to the SD card "
              "about every 30 s. An airing (window or door opened) is flagged when CO₂ falls by ≥ 80 ppm within "
              "~1.5 min from ≥ 650 ppm. **PC program** (Python): reads the lux value over USB and sets the monitor "
              "brightness over DDC/CI along a curve learned from my manual settings. It also sends game FPS "
              "(RivaTuner on Windows, MangoHud on Linux) to the screen and backs up the logs every 12 h (Fig. 2).")
    screens = mpimg.imread(ROOT / "docs" / "images" / "themes_1.png")
    page.figure(screens[320:640], "**Fig. 1.** The screen, rendered from the real firmware code. Left: normal layout "
                "(GIF and clock, air card with CO₂ trend, next-hours forecast). Right: game layout (FPS with 1 % / "
                "0.1 % lows, session timer, mouse battery, weekly play time). Shown in the Disco theme, one of 14.")
    page.need(COL_W * 112 / 400 + 20)
    page.y += diagram(page, page.x, page.y, COL_W) + 2.5
    page.y += page.caption("**Fig. 2.** System overview: sensors → board (display, logging, airing detection) ↔ "
                           "PC program → monitor brightness.") + 4

    page.heading("3. Data and methods")
    page.para(f"**Data.** One weekend (Fri 00:00 to Sun 24:00, November 2026) of the board's logs: "
              f"{n['readings']:,} rows of CO₂, temperature, humidity and lux, plus the {n['n_airings']} airings the "
              f"board logged. Dates were removed for privacy. {n['removed']} rows were removed during cleaning: "
              f"readings outside 300–10,000 ppm and a reading whose clock went backwards after a restart. "
              f"**Quality.** Sampling intervals and gaps were counted. Noise is the robust SD (1.4826 × MAD) of each "
              f"signal minus its 10-min rolling median. **Ventilation.** The room is treated as one well-mixed box:",
              after=1)
    page.need(16)
    page.text(page.x + COL_W / 2, page.y + 9, r"$dC/dt = G - k\,(C - C_\mathrm{out}),\quad C_\mathrm{out} = 420$ ppm",
              FontProperties(family=SERIF, size=8), ha="center")
    page.y += 15
    page.para("G is the CO₂ source (ppm h⁻¹) and k the air-exchange rate (h⁻¹). Rising closed-room periods (≥ 1 h) "
              "were fitted with a line, whose slope ≈ G. Falling periods with nobody in the room (G = 0) were "
              "fitted with an exponential of C − 420 ppm to get the leak rate k. The first 10 min of each airing were "
              "fitted the same way, giving the half-time ln 2 / k. **Feature checks.** Every CO₂ drop of ≥ 60 ppm "
              "within ~3 min was found independently and compared with the board's airing log. The brightness "
              "points were fitted by least squares to b = a·log₁₀(1 + lux) + c, clipped to 0–100 %.")
    page.heading("4. Results")
    page.para(f"**Data quality.** The SCD30 reported every {n['interval']:.0f} s instead of the set 30 s, most "
              f"likely because its internal clock runs slow. The noise is far below the absolute accuracy, so "
              f"changes over time can be trusted more than the exact level. The room was darker than 1 lux "
              f"{n['dark']:.0f} % of the time, and light and temperature were not correlated (r = {n['corr']:.2f})".replace("= -", "= −") + f", "
              f"so sunlight did not noticeably heat the sensor.")

    page.figure(mpimg.imread(RESULTS / "fig1_weekend.png"),
                "**Fig. 3.** CO₂ (top) and temperature (bottom) over the weekend; airings detected by the board "
                "are shaded blue, dashed lines mark the UBA limits.")
    page.y += page.caption("**Table 1.** Main results (medians; n = periods or events, with range).") + 1
    table(page, [
        ("Sampling interval / coverage", f"{n['interval']:.1f} s / {n['coverage']:.1f} %",
         f"longest gap {n['longest_gap']:.0f} min"),
        ("Noise, CO₂ / temperature", f"{n['noise_co2']:.1f} ppm / {n['noise_t']:.3f} °C", "robust SD"),
        ("Time above 1000 / 2000 ppm", f"{n['over1000']:.0f} % / {n['over2000']:.1f} %", f"max {n['co2_max']} ppm"),
        ("Rise, closed + occupied (G)", f"{n['G']:.0f} ppm h⁻¹",
         f"n = {n['G_n']}, {n['G_min']:.0f}–{n['G_max']:.0f}"),
        ("Leak, closed + empty (k)", f"{n['k_closed']:.2f} h⁻¹",
         f"n = {n['leak_n']}, {n['leak_min']:.2f}–{n['leak_max']:.2f}"),
        ("Airing (k) / half-time", f"{n['k_open']:.1f} h⁻¹ / {n['half']:.1f} min",
         f"n = {n['k_n']}, k {n['k_min']:.1f}–{n['k_max']:.1f}"),
        ("Drops logged by the board", f"{n['n_found']} of {n['n_drops']}", f"end ~{n['delay']:.1f} min late"),
        ("Brightness slope / RMS", f"{n['slope']:.1f} %/dec. / {n['rmse']:.1f} %", f"n = {n['n_points']} points"),
    ])
    page.para(f"**Room air.** Closed and occupied, the room climbs from fresh air to 1000 ppm in about "
              f"{n['to_1000']:.0f} h. Airing replaced the air {n['ratio']:.0f} times faster than the closed-room "
              f"leak (Fig. 4, left). The best short airing removed {n['best_pct']} % of the excess CO₂ in "
              f"{n['best_min']:.0f} min for {n['best_dt']:.1f} °C (back within {n['best_back']:.0f} min); the "
              f"hour-long ones cost up to {n['long_dt']:.1f} °C, though most CO₂ was gone after ~15 min (Fig. 4, "
              f"right). By the model, 10 min of airing every 3 h keeps CO₂ at about "
              f"{round(n['cycle_low'], -1):.0f}–{round(n['cycle_high'], -1):.0f} ppm.")
    page.figure(mpimg.imread(RESULTS / "fig2_airings.png"),
                "**Fig. 4.** Left: excess CO₂ left after each airing started (grey) and the median-rate exponential "
                "(blue). Right: CO₂ removed vs. temperature drop per airing.")

    # Fig. 5 beside the device-features paragraph
    img_w = COL_W * 0.48
    fig5 = mpimg.imread(RESULTS / "fig3_brightness.png")
    page.need(img_w * fig5.shape[0] / fig5.shape[1] + 30)
    y0 = page.y
    ih = page.image(fig5, page.x, y0, img_w)
    page.y = y0 + ih + 2
    left_h = ih + 2 + page.caption("**Fig. 5.** My manual monitor settings (dots) and the fitted brightness curve.",
                                   page.x, img_w)
    right_h = page.block(
        f"**Device features.** All {n['n_found']} airings the board logged were real. The {n['n_missed']} missed "
        f"drops were slower, and {n['missed_no_cooling']} had no temperature drop, which points to the door rather "
        f"than the window. Logged ends lag, as the board waits for CO₂ to rise again. The brightness curve follows my settings, but they scatter widely in the dark.",
        page.x + img_w + 7, y0, COL_W - img_w - 7)
    page.y = y0 + max(left_h, right_h) + 4

    page.heading("5. Limitations and conclusion")
    page.para("One weekend, one room, November. The one-box model overestimates airing rates, as outdoor air can "
              "reach the sensor first. Without a reference instrument the checks show precision, not accuracy, and "
              "the 60 ppm / 3 min drop threshold is my own choice. Still, the low-cost monitor is consistent enough "
              "to measure ventilation: the room goes stale within hours, and short, wide-open airings clear it "
              "fastest for the least heat. The airing detector needs a slower second rule for door openings.", after=2)
    page.hline(page.x, page.x + COL_W, page.y, lw=0.4, color="#bbbbbb")
    page.y += 2
    page.y += page.caption("Code, data, run steps: github.com/MindaugasSarpis/2026_FF_Student_Projects, folder "
                           "Denis_Goldobin. python analysis/run_all.py rebuilds all figures, tables and this "
                           "report (analysis/make_report.py). Written with help from an AI assistant (Claude).")
    if page.y > PAGE_H - BOTTOM + 1:
        print(f"Warning: the report runs {page.y - (PAGE_H - BOTTOM):.0f} pt past the bottom margin")

    # No dates or tool versions in the file, so the same results give the same PDF
    page.fig.savefig(ROOT / "report.pdf", metadata={"CreationDate": None, "Creator": None, "Producer": None,
                                                    "Title": "Desk CO2 monitor report", "Author": "Denis Goldobin"})
    plt.close(page.fig)


def main():
    build()
    print(f"Report written to {(ROOT / 'report.pdf').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
