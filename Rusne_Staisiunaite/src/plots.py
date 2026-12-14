from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import to_rgb
from matplotlib.ticker import FormatStrFormatter

from src.analysis import load_and_analyze

OI_BLACK = "#000000"
OI_ORANGE = "#E69F00"
OI_SKY_BLUE = "#56B4E9"
OI_BLUISH_GREEN = "#009E73"
OI_YELLOW = "#F0E442"
OI_BLUE = "#0072B2"
OI_VERMILLION = "#D55E00"

RESULTS_DIR = Path(__file__).resolve().parents[1] / "results"


def main() -> None:
    df = load_and_analyze()
    total_planets = len(df)
    ins1 = int(df["in_hz"].sum())
    ins2 = int((df["in_hz"] & df["is_terrestrial"]).sum())
    candidates = df[df["in_hz"] & df["is_terrestrial"] & df["is_stable"]]
    ins3 = len(candidates)

    #planet habitability filter plot

    fig1, ax1 = plt.subplots(figsize=(9, 4.5))
    stages = [
        "All planets",
        "Habitable zone",
        "Terrestrial",
        "Stable eccentricity",
    ]
    counts = [total_planets, ins1, ins2, ins3]
    colors = [OI_VERMILLION, OI_BLUE, OI_BLUISH_GREEN, OI_ORANGE]
    bars = ax1.barh(stages[::-1], counts[::-1], color=colors[::-1], edgecolor=OI_BLACK)
    ax1.set_xscale("log")
    ax1.set_xlim(1, total_planets * 6)
    ax1.set_xlabel("Number of exoplanets (log scale)")
    ax1.set_title("Planet habitability filter", fontweight="bold")
    ax1.grid(axis="x", linestyle=":", alpha=0.35)
    ax1.set_axisbelow(True)
    for bar, count in zip(bars, counts[::-1]):
        is_total = count == total_planets
        ax1.text(
            count * 1.03 if is_total else max(count * 1.15, 1.1),
            bar.get_y() + bar.get_height() / 2,
            f"{count:,} ({count / total_planets * 100:.2f}%)",
            ha="left",
            va="center",
            color=OI_BLACK,
            fontsize=9,
            fontweight="bold",
        )

    #host star types plot

    fig2, ax2 = plt.subplots(figsize=(9, 6))
    t_grid = np.linspace(2500, 6800, 300)
    dt = t_grid - 5780.0
    s_in_curve = (
        1.107 + 1.332e-4 * dt + 1.580e-8 * dt**2
        - 8.308e-12 * dt**3 - 1.931e-15 * dt**4
    )
    s_out_curve = (
        0.356 + 6.171e-5 * dt + 1.698e-9 * dt**2
        - 3.198e-12 * dt**3 - 5.575e-16 * dt**4
    )
    ax2.fill_betweenx(
        t_grid,
        s_in_curve,
        1.5,
        color=OI_VERMILLION,
        alpha=0.13,
        label="Outside habitable zone",
    )
    ax2.fill_betweenx(
        t_grid,
        0.1,
        s_out_curve,
        color=OI_VERMILLION,
        alpha=0.13,
        label="_nolegend_",
    )
    ax2.fill_betweenx(
        t_grid,
        s_out_curve,
        s_in_curve,
        color=OI_BLUISH_GREEN,
        alpha=0.2,
        label="Habitable zone",
    )
    ax2.plot(
        t_grid,
        s_in_curve,
        color=OI_VERMILLION,
        linestyle="--",
        linewidth=1.3,
        label="_nolegend_",
    )
    ax2.plot(
        t_grid,
        s_out_curve,
        color=OI_VERMILLION,
        linestyle="--",
        linewidth=1.3,
        label="_nolegend_",
    )
    ax2.scatter(
        df["insol"],
        df["st_teff"],
        color=OI_SKY_BLUE,
        alpha=0.5,
        s=14,
        label="Other exoplanets",
    )
    ax2.scatter(
        candidates["insol"],
        candidates["st_teff"],
        color=OI_VERMILLION,
        edgecolor=OI_BLACK,
        s=45,
        zorder=4,
        label="Stable rocky HZ",
    )
    ax2.scatter(
        [1.0], [5778], color=OI_BLUE, marker="*", s=180, zorder=5, label="Earth (Sun)"
    )
    ax2.set_xlim(1.5, 0.1)
    ax2.set_ylim(2500, 6800)
    ax2.set_xlabel("Starlight received (Earth = 1.0) [Hotter ← → Cooler]")
    ax2.set_ylabel("Host star temperature (K)")
    ax2.set_title("Exoplanet distribution by starlight and host-star temperature", fontweight="bold")
    ax2.grid(alpha=0.2)
    ax2.set_axisbelow(True)
    ax2.legend(loc="upper left", fontsize=8)

    #orbit shape plot

    fig3, ax3 = plt.subplots(figsize=(9, 6))
    rocky_hz = df[df["in_hz"] & df["is_terrestrial"]]
    stable_mask = rocky_hz["ecc"] < 0.2
    measured_ecc = rocky_hz["pl_orbeccen"].notna()
    ax3.scatter(
        rocky_hz.loc[stable_mask & measured_ecc, "insol"],
        rocky_hz.loc[stable_mask & measured_ecc, "ecc"],
        color=OI_BLUE,
        edgecolor=OI_BLACK,
        s=65,
        clip_on=False,
        zorder=3,
        label="Measured eccentricity",
    )
    ax3.scatter(
        rocky_hz.loc[stable_mask & ~measured_ecc, "insol"],
        rocky_hz.loc[stable_mask & ~measured_ecc, "ecc"],
        color=OI_ORANGE,
        edgecolor=OI_BLACK,
        s=65,
        clip_on=False,
        zorder=3,
        label="Unknown eccentricity (shown as 0)",
    )
    ax3.scatter(
        rocky_hz.loc[~stable_mask, "insol"],
        rocky_hz.loc[~stable_mask, "ecc"],
        color=OI_VERMILLION,
        marker="x",
        s=60,
        linewidths=2,
        zorder=3,
        label="Unstable (ecc ≥ 0.2)",
    )
    ax3.axhline(
        0.2,
        color=OI_VERMILLION,
        linestyle="--",
        linewidth=1.4,
        label="Stability threshold (ecc = 0.2)",
    )
    if not rocky_hz.empty:
        min_insol = rocky_hz["insol"].min()
        max_insol = rocky_hz["insol"].max()
        insol_padding = max((max_insol - min_insol) * 0.05, 0.03)
        max_ecc = rocky_hz["ecc"].max()
        ax3.set_xlim(max(1.3, max_insol + insol_padding), min(0.25, min_insol - insol_padding))
        ax3.set_ylim(
            0,
            max(0.25, max_ecc + 0.05),
        )
    else:
        ax3.set_xlim(1.3, 0.2)
        ax3.set_ylim(0, 0.25)
    x_min, x_max = sorted(ax3.get_xlim())
    gradient_x = np.linspace(x_min, x_max, 256)
    gradient_colors = np.ones((len(gradient_x), 3))
    cooler_side = gradient_x < 1.0
    cooler_strength = (1.0 - gradient_x[cooler_side]) / (1.0 - x_min)
    gradient_colors[cooler_side] += cooler_strength[:, None] * (
        np.array(to_rgb(OI_SKY_BLUE)) - 1
    )
    hotter_side = gradient_x > 1.0
    hotter_strength = (gradient_x[hotter_side] - 1.0) / (x_max - 1.0)
    gradient_colors[hotter_side] += hotter_strength[:, None] * (
        np.array(to_rgb(OI_YELLOW)) - 1
    )
    gradient_image = np.tile(gradient_colors[np.newaxis, :, :], (32, 1, 1))
    ax3.imshow(
        gradient_image,
        extent=(x_min, x_max, 0, 0.2),
        origin="lower",
        aspect="auto",
        interpolation="bilinear",
        zorder=0.4,
    )
    ax3.plot(
        [1.0, 1.0],
        [0, 0.2],
        color=OI_BLACK,
        linestyle=":",
        linewidth=1.4,
        zorder=2,
        label="Earth-equivalent (1.0)",
    )
    ax3.yaxis.set_major_formatter(FormatStrFormatter("%.2f"))
    ax3.set_xlabel("Starlight received (Earth = 1.0) [Hotter ← → Cooler]")
    ax3.set_ylabel("Orbital eccentricity")
    ax3.set_title("Orbit shapes of candidates", fontweight="bold")
    ax3.grid(alpha=0.2)
    ax3.set_axisbelow(True)
    ax3.legend(fontsize=8)

    #radio travel time plot

    fig4, ax4 = plt.subplots(figsize=(10, 5.5))
    plot_candidates = candidates.sort_values(
        "light_travel_yr", na_position="last"
    ).reset_index(drop=True)
    y_positions = np.arange(len(plot_candidates))
    known_mask = plot_candidates["light_travel_yr"].notna()
    known_distances = plot_candidates.loc[known_mask, "light_travel_yr"]
    max_distance = known_distances.max() if not known_distances.empty else 0
    x_limit = max(max_distance, 100) * 1.15

    known_y_positions = y_positions[known_mask.to_numpy()]
    ax4.hlines(
        known_y_positions,
        xmin=0,
        xmax=known_distances.to_numpy(),
        color=OI_BLUE,
        linewidth=3.5,
        label="Known distance",
    )
    ax4.scatter(
        known_distances.to_numpy(),
        known_y_positions,
        s=110,
        color=OI_BLUE,
        edgecolor=OI_BLACK,
    )
    for distance, position in zip(known_distances, known_y_positions):
        ax4.annotate(
            f"{distance:.0f} ly",
            (distance, position),
            xytext=(6, 0),
            textcoords="offset points",
            va="center",
            fontsize=10,
            fontweight="bold",
        )
    ax4.grid(axis="x", linestyle=":", alpha=0.35)
    ax4.set_axisbelow(True)
    ax4.set_xlim(0, x_limit)

    ax4.axvspan(0, 100, color=OI_BLUISH_GREEN, alpha=0.08, label="Within 100 light-years")
    ax4.axvline(100, color=OI_VERMILLION, linestyle="--", label="_nolegend_")
    if not known_distances.empty:
        median_distance = known_distances.median()
        ax4.axvline(
            median_distance,
            color=OI_ORANGE,
            linestyle="-.",
            label=f"Median: {median_distance:.1f} light-years",
        )
    candidate_labels = [
        f"{name}\n(Unknown)" if not has_distance else name
        for name, has_distance in zip(plot_candidates["pl_name"], known_mask)
    ]
    ax4.set_yticks(y_positions, labels=candidate_labels)
    ax4.invert_yaxis()
    ax4.set_ylim(len(plot_candidates) - 0.4, -0.5)
    ax4.set_xlabel("One-way signal travel time (light-years)")
    ax4.set_title("Radio travel time for all candidates", fontweight="bold")
    ax4.tick_params(axis="y", labelsize=9, pad=8)
    ax4.legend(fontsize=8, loc="lower right")

    for figure in (fig1, fig2, fig3, fig4):
        figure.tight_layout()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    for figure, filename in zip(
        (fig1, fig2, fig3, fig4),
        (
            "planet_habitability_filter.png",
            "exoplanet_distribution.png",
            "orbit_shapes.png",
            "radio_travel_time.png",
        ),
    ):
        figure.savefig(RESULTS_DIR / filename, dpi=300, bbox_inches="tight")

    plt.show()


if __name__ == "__main__":
    main()
