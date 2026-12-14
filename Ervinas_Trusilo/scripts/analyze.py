"""Step 3: compare products that make a claim with ordinary products of the same category.

Input:  data/processed/products.csv   (written by clean.py)
Output: results/summary.csv            one row per comparison and nutrient
        results/sweeteners.csv         which sweeteners the sodas contain
        results/claim_thresholds.csv   how many products meet the EU "sugar-free" / "fat-free" limit
        results/fig*.svg / fig*.png    the figures

For each comparison (e.g. "zero" sodas against regular sodas) and each nutrient:
- the median of both groups (the middle product: half have less, half more;
  unlike the mean it is not pulled by a few extreme products);
- the difference of the medians with a 95 % bootstrap interval: the products
  are resampled 2000 times and the middle 95 % of the differences is kept;
- a Mann-Whitney U test: how likely a difference this big would be if the
  claim made no difference at all (the p-value).
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "processed" / "products.csv"
RES = ROOT / "results"
SEED = 2026                       # fixed, so the bootstrap gives the same interval every run
N_BOOT = 2000

# (category, claim group, nutrients to compare)
COMPARISONS = [
    ("sodas", "zero", ["sugars_100g", "energy-kcal_100g"]),
    ("yogurts", "zero", ["sugars_100g", "energy-kcal_100g", "fat_100g"]),
    ("yogurts", "light", ["fat_100g", "sugars_100g", "energy-kcal_100g"]),
    ("yogurts", "protein", ["proteins_100g", "sugars_100g", "energy-kcal_100g"]),
    ("breakfast-cereals", "protein", ["proteins_100g", "sugars_100g", "energy-kcal_100g"]),
    ("bars", "protein", ["proteins_100g", "sugars_100g", "energy-kcal_100g"]),
]
LABEL = {"sugars_100g": "Sugar (g/100 g)", "energy-kcal_100g": "Energy (kcal/100 g)",
         "fat_100g": "Fat (g/100 g)", "proteins_100g": "Protein (g/100 g)"}
NICE = {"sodas": "Sodas", "yogurts": "Yogurts", "breakfast-cereals": "Breakfast cereals", "bars": "Bars"}
SWEETENERS = {"en:e951": "Aspartame (E951)", "en:e950": "Acesulfame K (E950)",
              "en:e955": "Sucralose (E955)", "en:e960": "Steviol glycosides (E960)",
              "en:e952": "Cyclamate (E952)", "en:e954": "Saccharin (E954)"}

# EU Regulation 1924/2006: "sugar-free" and "fat-free" may be claimed only up to 0.5 g per 100 g (or 100 ml)
FREE_LIMIT = 0.5

# colours: validated categorical slots 1, 2 and 3 of the dataviz reference palette
REGULAR, CLAIM, CLAIM2 = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
    "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "svg.fonttype": "none", "figure.dpi": 150,
})


def boot_median_diff(a, b, rng):
    """95 % bootstrap interval for median(b) - median(a)."""
    da = rng.choice(a, (N_BOOT, len(a)))
    db = rng.choice(b, (N_BOOT, len(b)))
    diffs = np.median(db, axis=1) - np.median(da, axis=1)
    return np.percentile(diffs, [2.5, 97.5])


def compare(df):
    rng = np.random.default_rng(SEED)
    rows = []
    for cat, claim, nutrients in COMPARISONS:
        reg = df[(df.category == cat) & (df.group == "regular")]
        cla = df[(df.category == cat) & (df.group == claim)]
        for n in nutrients:
            a, b = reg[n].to_numpy(), cla[n].to_numpy()
            lo, hi = boot_median_diff(a, b, rng)
            rows.append({
                "category": cat, "claim": claim, "nutrient": n,
                "n_regular": len(a), "n_claim": len(b),
                "median_regular": np.median(a), "median_claim": np.median(b),
                "median_diff": np.median(b) - np.median(a), "diff_ci95_low": lo, "diff_ci95_high": hi,
                "p_value": mannwhitneyu(a, b).pvalue,
            })
    return pd.DataFrame(rows)


def save(fig, name):
    fig.savefig(RES / f"{name}.svg", bbox_inches="tight")
    fig.savefig(RES / f"{name}.png", bbox_inches="tight", dpi=200)
    plt.close(fig)


def strip_box(ax, groups, colors, labels, ylabel):
    """Every product as a faint dot, the box = middle half, the line = median."""
    rng = np.random.default_rng(SEED)
    for i, (vals, col) in enumerate(zip(groups, colors)):
        ax.scatter(i + rng.uniform(-0.18, 0.18, len(vals)), vals, s=8, color=col, alpha=0.25, linewidths=0)
        q1, med, q3 = np.percentile(vals, [25, 50, 75])
        ax.add_patch(plt.Rectangle((i - 0.28, q1), 0.56, q3 - q1, fill=False, edgecolor=INK, linewidth=1.2))
        ax.plot([i - 0.28, i + 0.28], [med, med], color=INK, linewidth=2.2)
        ax.annotate(f"median {med:.1f}", (i + 0.32, med), va="center", fontsize=9, color=INK)
    ax.set_xticks(range(len(groups)), labels)
    ax.set_xlim(-0.6, len(groups) - 0.1)
    ax.set_ylabel(ylabel)
    ax.grid(axis="x", visible=False)


def fig_zero_sodas(df):
    s = df[df.category == "sodas"]
    reg, zero = s[s.group == "regular"], s[s.group == "zero"]
    fig, axes = plt.subplots(1, 2, figsize=(9, 4))
    for ax, n in zip(axes, ["sugars_100g", "energy-kcal_100g"]):
        strip_box(ax, [reg[n], zero[n]], [REGULAR, CLAIM],
                  [f"Regular\n(n={len(reg)})", f"Zero / diet\n(n={len(zero)})"], LABEL[n].replace("100 g", "100 ml"))
    fig.suptitle("Zero and diet sodas against regular sodas", x=0.02, ha="left", fontsize=12, color=INK)
    save(fig, "fig1_zero_sodas")


def sweetener_table(df):
    s = df[df.category == "sodas"]
    rows = []
    for code, name in SWEETENERS.items():
        for grp in ["regular", "zero"]:
            g = s[s.group == grp]
            has = g["additives"].fillna("").apply(lambda t: any(x.startswith(code) for x in t.split(",")))
            rows.append({"sweetener": name, "group": grp, "share_percent": 100 * has.mean(), "n_products": len(g)})
    t = pd.DataFrame(rows)
    t.to_csv(RES / "sweeteners.csv", index=False)
    return t


def fig_sweeteners(t):
    w = t.pivot(index="sweetener", columns="group", values="share_percent").sort_values("zero")
    y = np.arange(len(w))
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.barh(y + 0.2, w["zero"], height=0.38, color=CLAIM, label="Zero / diet sodas")
    ax.barh(y - 0.2, w["regular"], height=0.38, color=REGULAR, label="Regular sodas")
    for yi, v in zip(y, w["zero"]):
        ax.annotate(f"{v:.0f} %", (v + 0.8, yi + 0.2), va="center", fontsize=9, color=INK)
    ax.set_yticks(y, w.index)
    ax.set_xlabel("Share of products listing the sweetener (%)")
    ax.grid(axis="y", visible=False)
    ax.legend(frameon=False, loc="lower right")
    ax.set_title("What replaces the sugar? Sweeteners in sodas", loc="left", fontsize=12, color=INK)
    save(fig, "fig2_sweeteners")


def threshold_table(df):
    """Share of products at or below the EU limit for "sugar-free" and "fat-free" (0.5 g per 100 g)."""
    rows = []
    for cat, grp in [("sodas", "regular"), ("sodas", "zero"),
                     ("yogurts", "regular"), ("yogurts", "zero"), ("yogurts", "light")]:
        g = df[(df.category == cat) & (df.group == grp)]
        rows.append({"category": cat, "group": grp, "n_products": len(g),
                     "sugar_free_percent": 100 * (g["sugars_100g"] <= FREE_LIMIT).mean(),
                     "fat_free_percent": 100 * (g["fat_100g"] <= FREE_LIMIT).mean()})
    t = pd.DataFrame(rows)
    t.to_csv(RES / "claim_thresholds.csv", index=False, float_format="%.1f")
    return t


def median_panel(ax, groups, n, show_names):
    """One panel: for each group a dot at the median and a line over the middle half (25-75 %)."""
    for k, (lab, g, col) in enumerate(groups):
        q1, med, q3 = np.percentile(g[n], [25, 50, 75])
        ax.plot([k, k], [q1, q3], color=col, linewidth=2, solid_capstyle="round")
        ax.scatter([k], [med], s=60, color=col, zorder=3, edgecolors="white", linewidths=2)
        ax.annotate(f"{med:.1f}", (k + 0.12, med), va="center", fontsize=9, color=INK)
    names = [f"{lab}\nn={len(g)}" for lab, g, _ in groups] if show_names else [""] * len(groups)
    ax.set_xticks(range(len(groups)), names)
    ax.set_xlim(-0.5, len(groups) - 0.3)
    ax.set_ylim(bottom=-0.04 * ax.get_ylim()[1])     # a little room so a median of 0 is not hidden by the axis
    ax.grid(axis="x", visible=False)


FOOTNOTE = "Dot = median product, line = middle half of the products (25th to 75th percentile)."


def fig_protein(df, cats, nutrients):
    """Protein products against regular ones: one row per nutrient, one column per category."""
    fig, axes = plt.subplots(len(nutrients), len(cats), figsize=(3.2 * len(cats), 2.4 * len(nutrients)), squeeze=False)
    for j, cat in enumerate(cats):
        c = df[df.category == cat]
        groups = [("Regular", c[c.group == "regular"], REGULAR), ("Protein", c[c.group == "protein"], CLAIM)]
        for i, n in enumerate(nutrients):
            median_panel(axes[i, j], groups, n, show_names=(i == len(nutrients) - 1))
            if j == 0:
                axes[i, j].set_ylabel(LABEL[n], fontsize=9)
            if i == 0:
                axes[i, j].set_title(NICE[cat], fontsize=11, color=INK)
    fig.suptitle("Protein products against regular products", x=0.02, ha="left", fontsize=12, color=INK)
    fig.text(0.02, -0.01, FOOTNOTE, fontsize=8, color=INK2)
    fig.tight_layout()
    save(fig, "fig3_protein")


def fig_yogurts(df, nutrients):
    """Regular, light and zero yogurts side by side, one panel per nutrient."""
    y = df[df.category == "yogurts"]
    groups = [("Regular", y[y.group == "regular"], REGULAR), ("Light", y[y.group == "light"], CLAIM2),
              ("Zero", y[y.group == "zero"], CLAIM)]
    fig, axes = plt.subplots(1, len(nutrients), figsize=(3.4 * len(nutrients), 3.4))
    for ax, n in zip(axes, nutrients):
        median_panel(ax, groups, n, show_names=True)
        ax.set_title(LABEL[n], fontsize=10, color=INK)
    fig.suptitle("Light and zero yogurts against regular yogurts", x=0.02, ha="left", fontsize=12, color=INK)
    fig.text(0.02, -0.02, FOOTNOTE, fontsize=8, color=INK2)
    fig.tight_layout()
    save(fig, "fig4_light_zero_yogurts")


def main():
    RES.mkdir(exist_ok=True)
    df = pd.read_csv(DATA)
    summary = compare(df)
    summary.to_csv(RES / "summary.csv", index=False, float_format="%.4g")
    fig_zero_sodas(df)
    fig_sweeteners(sweetener_table(df))
    fig_protein(df, ["yogurts", "breakfast-cereals", "bars"], ["proteins_100g", "sugars_100g", "energy-kcal_100g"])
    fig_yogurts(df, ["fat_100g", "sugars_100g", "energy-kcal_100g"])
    thresholds = threshold_table(df)
    pd.set_option("display.width", 200)
    print(summary.round(2).to_string(index=False))
    print(thresholds.round(1).to_string(index=False))


if __name__ == "__main__":
    main()
