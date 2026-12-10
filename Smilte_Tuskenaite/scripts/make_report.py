"""Write the one-page project report from the results.

The numbers in the report are read from results/fit_summary.csv, so when the
data or the analysis changes, the report changes with it.

Reads:  results/fit_summary.csv, results/cff_vs_mass.png
Writes: results/report.md and results/report.pdf
Run from the project folder:  python scripts/make_report.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw without opening a window
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import pandas as pd

# Paths are built from this file's location, so the script works from any folder.
ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "results"
FIT_FILE = RESULTS_DIR / "fit_summary.csv"
PLOT_FILE = RESULTS_DIR / "cff_vs_mass.png"
MD_FILE = RESULTS_DIR / "report.md"
PDF_FILE = RESULTS_DIR / "report.pdf"

TITLE = 'Do smaller animals see "faster"?'
AUTHOR = "Smilte Tuskenaite - CERN lessons on data analysis"

# Keep real text in the PDF (so it can be selected and searched)
plt.rcParams["pdf.fonttype"] = 42


# ---------- 1. Work out the numbers and sentences from the results ----------

fit = pd.read_csv(FIT_FILE).set_index("light_level")
n_all = int(fit.loc["all", "n_species"])
n_high = int(fit.loc["H", "n_species"])
n_low = int(fit.loc["L", "n_species"])


def strength(r):
    """Turn a correlation r into a word."""
    r = abs(r)
    if r < 0.2:
        return "no clear"
    if r < 0.4:
        return "weak"
    if r < 0.7:
        return "moderate"
    return "strong"


def trend_sentence(level, name):
    """One sentence about the fit for one light level."""
    slope = fit.loc[level, "slope_hz_per_10x_mass"]
    r = fit.loc[level, "correlation_r"]
    if strength(r) == "no clear":
        return (f"{name} there is no clear trend "
                f"({slope:+.2f} Hz per 10x body mass, r = {r:+.2f}).")
    direction = "lower" if slope < 0 else "higher"
    return (f"{name} heavier animals tend to have a {direction} CFF, by "
            f"{abs(slope):.1f} Hz for every tenfold increase in body mass "
            f"(r = {r:+.2f}, {strength(r)} correlation).")


results_text = " ".join([
    trend_sentence("H", "In bright light,"),
    trend_sentence("L", "In low light"),
    trend_sentence("all", "For all species together"),
])
# If one light level is clearly stronger than the pooled fit, say why.
if abs(fit.loc["H", "correlation_r"]) > abs(fit.loc["all", "correlation_r"]) + 0.2:
    results_text += (" Pooling all species hides the pattern, because the two "
                     "light levels are mixed together.")

# The table: one row per fit
TABLE_HEADER = ["Light level", "Species", "Change in CFF per 10x body mass", "Correlation r"]
TABLE_ROWS = []
for level, name in [("all", "All"), ("H", "Bright (H)"), ("L", "Low (L)")]:
    row = fit.loc[level]
    TABLE_ROWS.append([
        name,
        str(int(row["n_species"])),
        f"{row['slope_hz_per_10x_mass']:+.2f} Hz",
        f"{row['correlation_r']:+.2f}",
    ])

# ---------- 2. The text of the report (edit the wording here) ----------

# (heading, paragraph). The Results section also gets the table and the plot.
SECTIONS = [
    ("Question",
     "Do animals with bigger bodies see flicker more slowly? Critical flicker "
     "fusion frequency (CFF) is the rate at which a blinking light starts to "
     "look steady, so a higher CFF means an animal can follow faster changes. "
     f"I tested whether CFF changes with body mass across {n_all} vertebrate "
     "species, and whether the light level changes the answer."),
    ("Data",
     "The data come from Table 1 of Healy, McNally, Ruxton, Cooper & Jackson "
     "(2013), Animal Behaviour 86(4):685-696. For each species it gives CFF in "
     f"Hz, body mass in grams and the light level of the measurement: {n_high} "
     f"species in bright light (H) and {n_low} in low light (L). The raw table "
     "is never edited; every step is done by a script."),
    ("Method",
     "For each light level, and for all species together, I fitted a straight "
     "line of CFF against log10(body mass) and calculated the correlation r. "
     "I used the logarithm because body masses span several orders of "
     "magnitude. The slope then reads as the change in CFF for every tenfold "
     "increase in body mass. The fit is done in Python with pandas and numpy."),
    ("Results", results_text),
    ("Limits",
     "The groups are small, and related species share ancestry, so they are not "
     "fully independent data points. The paper also uses metabolic rate, which "
     "I did not include. The result suggests a pattern; it does not prove one."),
    ("Reproducibility and website",
     "One command, python scripts/run_all.py, rebuilds the fit, the plot, the "
     "website data, the vision pictures and this report from the raw table. "
     "Package versions are pinned in requirements.txt, and I tested the project "
     "in a fresh clone. The website shows all 34 animals, an interactive plot "
     "with trend lines, and a viewer that shows a meadow as eight animals might "
     "see it. The vision pictures are simple models, and the gecko and seal "
     "acuity values are stand-ins from related species. Every photo is credited "
     "in site/images/CREDITS.md."),
    ("Use of AI assistance",
     "I used Claude, an AI assistant, to help find the source paper, to draft "
     "the scripts and to explain the Git steps. The website and data "
     "visualization were also built with Claude's help."),
]


# ---------- 3. Write the Markdown version ----------

def write_markdown():
    lines = [f"# {TITLE}", "", AUTHOR, ""]
    for heading, text in SECTIONS:
        lines += [f"## {heading}", "", text, ""]
        if heading == "Results":
            lines.append("| " + " | ".join(TABLE_HEADER) + " |")
            lines.append("|" + "---|" * len(TABLE_HEADER))
            for row in TABLE_ROWS:
                lines.append("| " + " | ".join(row) + " |")
            lines += ["", f"![CFF against body mass]({PLOT_FILE.name})", ""]
    MD_FILE.write_text("\n".join(lines), encoding="utf-8")
    print("Saved:", MD_FILE)


# ---------- 4. Write the PDF version (one A4 page, drawn with matplotlib) ----------

PAGE_W, PAGE_H = 8.27, 11.69   # A4 in inches
MARGIN = 0.7                   # inches on every side
BODY_SIZE = 9                   # font size in points
MAX_PLOT_WIDTH = 4.0           # inches; the plot is smaller if the page is full
MIN_PLOT_WIDTH = 2.0           # below this the plot is too small to read


def draw_page(plot_w):
    """Draw the whole page. Returns the figure and the height left at the bottom.

    plot_w is the width of the plot in inches (0 = leave the plot out).
    """
    fig = plt.figure(figsize=(PAGE_W, PAGE_H))
    renderer = fig.canvas.get_renderer()
    text_width = PAGE_W - 2 * MARGIN
    y = PAGE_H - MARGIN          # current height on the page, in inches

    def width_of(text, size, weight="normal"):
        """How wide a piece of text is, in inches."""
        t = fig.text(0, 0, text, fontsize=size, fontweight=weight)
        w = t.get_window_extent(renderer).width / fig.dpi
        t.remove()
        return w

    def wrap(text, size):
        """Break a paragraph into lines that fit the page width."""
        lines, line = [], ""
        for word in text.split():
            trial = f"{line} {word}".strip()
            if width_of(trial, size) <= text_width:
                line = trial
            else:
                lines.append(line)
                line = word
        lines.append(line)
        return lines

    def put(text, size=BODY_SIZE, weight="normal", gap_after=0.12):
        """Write a paragraph at the current height, then move down."""
        nonlocal y
        for line in wrap(text, size):
            y -= size * 1.4 / 72
            fig.text(MARGIN / PAGE_W, y / PAGE_H, line, fontsize=size, fontweight=weight)
        y -= gap_after

    put(TITLE, size=16, weight="bold", gap_after=0.02)
    put(AUTHOR, size=9, gap_after=0.18)

    for heading, text in SECTIONS:
        put(heading, size=11, weight="bold", gap_after=0.0)
        put(text)
        if heading == "Results":
            y = draw_table(fig, y, text_width)
            if plot_w > 0:
                y = draw_plot(fig, y, plot_w)

    return fig, y


def write_pdf():
    # Fonts differ a little between computers, so the text can take more or
    # less room. First draw the page without the plot to see how much space
    # is left, then make the plot as big as that space allows.
    bottom = MARGIN * 0.6                          # keep this much empty at the bottom
    image = mpimg.imread(PLOT_FILE)
    aspect = image.shape[0] / image.shape[1]       # height divided by width
    fig, y_without_plot = draw_page(0)
    plt.close(fig)
    room = y_without_plot - bottom - 0.2           # inches left for the plot
    plot_w = min(MAX_PLOT_WIDTH, room / aspect)
    if plot_w < MIN_PLOT_WIDTH:
        raise SystemExit("The report does not fit on one page with a readable plot. "
                         "Shorten the text.")
    fig, _ = draw_page(plot_w)
    fig.savefig(PDF_FILE)
    plt.close(fig)
    print(f"Saved: {PDF_FILE} (plot {plot_w:.1f} inches wide)")


def draw_table(fig, y, text_width):
    """Draw the small results table and return the new height."""
    col_x = [0.0, 1.4, 2.3, 5.2]          # where each column starts, in inches
    row_h = 0.2
    y -= 0.03
    for i, row in enumerate([TABLE_HEADER] + TABLE_ROWS):
        y -= row_h
        weight = "bold" if i == 0 else "normal"
        for x, cell in zip(col_x, row):
            fig.text((MARGIN + x) / PAGE_W, y / PAGE_H, cell,
                     fontsize=BODY_SIZE - 0.5, fontweight=weight)
        # thin line under each row
        fig.add_artist(plt.Line2D([MARGIN / PAGE_W, (MARGIN + text_width) / PAGE_W],
                                  [(y - 0.06) / PAGE_H] * 2, color="0.75", linewidth=0.6))
    return y - 0.15


def draw_plot(fig, y, plot_w):
    """Draw the picture of the results (plot_w inches wide); return the new height."""
    image = mpimg.imread(PLOT_FILE)
    plot_h = plot_w * image.shape[0] / image.shape[1]
    left = (PAGE_W - plot_w) / 2
    ax = fig.add_axes([left / PAGE_W, (y - plot_h) / PAGE_H, plot_w / PAGE_W, plot_h / PAGE_H])
    ax.imshow(image)
    ax.axis("off")
    return y - plot_h - 0.2


write_markdown()
write_pdf()