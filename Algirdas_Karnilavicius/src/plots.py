"""Plots formatting, to save time"""
import numpy as np
import matplotlib.pyplot as plt
from config import FIGURES_DIR


def bar_with_errors(counts, xlabel, title, filename, labels=None):
    """Bar chart of crash counts with ±√n error bars, saved into results/figures."""
    errors = np.sqrt(counts.values)
    plt.bar(counts.index, counts.values, yerr=errors, capsize=2)
    if labels is not None:
        plt.xticks(counts.index, labels)     # replace 0, 1, 2 ... with names
    plt.xlabel(xlabel)
    plt.ylabel("Number of crashes, 2019–2025")
    plt.title(title)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    plt.savefig(FIGURES_DIR / filename, dpi=150)
    plt.close()



def histogram_with_fit(counts, edges, function, params, xlabel, title, filename):
    """Histogram with ±√n error bars and the fitted curve on top, saved into results/figures."""
    centres = (edges[:-1] + edges[1:]) / 2
    plt.errorbar(centres, counts, yerr=np.sqrt(counts), fmt="o", capsize=2, label="data")
    x = np.linspace(edges[0], edges[-1], 300)
    plt.plot(x, function(x, *params), label="Gaussian fit")
    plt.xlabel(xlabel)
    plt.ylabel("Number of days")
    plt.title(title)
    plt.legend()
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    plt.savefig(FIGURES_DIR / filename, dpi=150)
    plt.close()

def points_with_fit(x, y, y_errors, function, params, xlabel, ylabel, title, filename, labels=None):
    """Data points with error bars and the fitted curve on top, saved into results/figures."""
    plt.errorbar(x, y, yerr=y_errors, fmt="o", capsize=2, label="data")
    smooth_x = np.linspace(min(x), max(x), 300)
    plt.plot(smooth_x, function(smooth_x, *params), label="fit")
    if labels is not None:
        plt.xticks(x, labels)
    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    plt.title(title)
    plt.legend()
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    plt.savefig(FIGURES_DIR / filename, dpi=150)
    plt.close()