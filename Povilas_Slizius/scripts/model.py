#!/usr/bin/env python3
"""Can tonight's HRV (and RHR) be predicted in the evening?

A linear model uses what is known in the evening: my baseline, last night's HRV,
sleep and skin temperature, day length and today's training. It is fitted on the
nights before `test_from` and tested on the rest against two simple guesses, then
fitted on all nights to show what moves HRV. Reads data/processed/days.csv; writes
results/model_summary.json, results/numbers_model.md and results/tables/model_*.csv.

Run from the project folder: python3 scripts/model.py
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from analyse import rounded

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results"
DAY_TYPES = ["hard", "double", "meet", "break"]     # compared with rest days (Sunday)


def ols(X, y):
    """Least-squares fit y = X @ beta. X already has a column of ones."""
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta


def boot_ci(X, y, rng, n_boot, dates=None, unit="week"):
    """95% interval of each coefficient: refit on whole weeks drawn with replacement
    (single rows if no dates are given or unit is "night")."""
    if dates is None or unit != "week":
        groups = [np.array([i]) for i in range(len(y))]
    else:
        days = pd.DatetimeIndex(dates).normalize()
        monday = (days - pd.to_timedelta(days.weekday, unit="D")).to_numpy()   # the Monday of each night's week
        groups = [np.flatnonzero(monday == m) for m in np.unique(monday)]
    k = len(groups)
    draws = []
    for _ in range(n_boot):
        i = np.concatenate([groups[g] for g in rng.integers(0, k, k)])
        draws.append(ols(X[i], y[i]))
    draws = np.array(draws)
    return np.percentile(draws, 2.5, axis=0), np.percentile(draws, 97.5, axis=0)


def design(df, cols):
    return np.column_stack([np.ones(len(df))] + [df[c].to_numpy(float) for c in cols])


# --------------------------------------------------------------------- model


def predict(rows, target, features, test_from, rng, n_boot, unit="week"):
    train, test = rows[rows.index < test_from], rows[rows.index >= test_from]
    beta = ols(design(train, features), train[target].to_numpy(float))
    pred = design(test, features) @ beta
    y = test[target].to_numpy(float)

    def scores(p):
        err = y - p
        return {"mae": float(np.mean(np.abs(err))),
                "r2": float(1 - np.sum(err ** 2) / np.sum((y - y.mean()) ** 2))}

    base_col, last_col = target + "_base", target.replace("after_", "before_")
    no_training = [f for f in features if f not in DAY_TYPES]
    beta_nt = ols(design(train, no_training), train[target].to_numpy(float))
    miss = train[target].to_numpy(float) - design(train, features) @ beta
    result = {
        "n_train": int(len(train)), "n_test": int(len(test)), "n_parameters": int(len(beta)),
        "train_first": f"{train.index.min():%Y-%m-%d}", "train_last": f"{train.index.max():%Y-%m-%d}",
        "test_first": f"{test.index.min():%Y-%m-%d}", "test_last": f"{test.index.max():%Y-%m-%d}",
        # sigma: the typical miss of one night on the training nights (n - parameters in the denominator)
        "sigma_train": float(np.sqrt(np.sum(miss ** 2) / (len(miss) - len(beta)))),
        "model": scores(pred),
        "model_without_training_type": scores(design(test, no_training) @ beta_nt),
        "guess_baseline": scores(test[base_col].to_numpy(float)),
        "guess_last_night": scores(test[last_col].to_numpy(float)),
    }
    # Coefficients from all nights, with bootstrap intervals.
    X, yall = design(rows, features), rows[target].to_numpy(float)
    b = ols(X, yall)
    lo, hi = boot_ci(X, yall, rng, n_boot, rows.index, unit)
    coefs = pd.DataFrame({"term": ["intercept"] + features, "estimate": b, "lo": lo, "hi": hi})
    preds = pd.DataFrame({"actual": y, "model": pred, "baseline": test[base_col].to_numpy(float)},
                         index=test.index)
    return result, coefs, preds


def main():
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    mc, a = cfg["model"], cfg["analysis"]
    (OUT / "tables").mkdir(parents=True, exist_ok=True)
    days = pd.read_csv(ROOT / "data/processed/days.csv", parse_dates=["date"], index_col="date")
    for c in ["after_ill", "before_ill", "rest_mode"]:
        days[c] = days[c].astype("boolean").fillna(False).astype(bool)
    summary = {}

    rows = days[~days["after_ill"] & ~days["before_ill"] & ~days["rest_mode"]].copy()
    for t in DAY_TYPES:
        rows[t] = (rows["planned"] == t).astype(int)
    test_from = pd.Timestamp(mc["test_from"])
    summary["model"] = {}
    for i, m in enumerate(["hrv", "rhr"]):
        rng = np.random.default_rng([a["seed"], i])      # each model its own fixed draws
        feats = [f"after_{m}_base", f"before_{m}_dev", "before_sleep_h", "before_temp_dev",
                 "day_length_h"] + DAY_TYPES
        data = rows.dropna(subset=[f"after_{m}"] + feats)
        res, coefs, preds = predict(data, f"after_{m}", feats, test_from, rng, a["bootstrap_samples"],
                                    a.get("bootstrap_unit", "week"))
        summary["model"][m] = res
        coefs.round(4).to_csv(OUT / f"tables/model_coefficients_{m}.csv", index=False)
        preds.round(2).to_csv(OUT / f"tables/model_test_predictions_{m}.csv", index_label="date")
    (OUT / "model_summary.json").write_text(json.dumps(rounded(summary), indent=2), encoding="utf-8")

    md = summary["model"]

    names = {"after_hrv_base": "my baseline (ms)", "before_hrv_dev": "last night's HRV vs baseline (ms)",
             "after_rhr_base": "my baseline (bpm)", "before_rhr_dev": "last night's RHR vs baseline (bpm)",
             "before_sleep_h": "last night's sleep (h)", "before_temp_dev": "last night's skin temp (deg C)",
             "day_length_h": "day length (h)", "hard": "hard day (vs rest)", "double": "double day (vs rest)",
             "meet": "meet day (vs rest)", "break": "holiday day (vs rest)", "intercept": "intercept"}
    lines = ["# Prediction model", "", f"## Predicting tonight's value in the evening (trained before {mc['test_from']}, "
              f"tested on {md['hrv']['n_test']} nights after)", "",
              "Mean absolute error on the test nights (lower is better):", ""]
    for m, unit in [("hrv", "ms"), ("rhr", "bpm")]:
        r = md[m]
        lines.append(f"- {m.upper()}: model {r['model']['mae']:.2f} {unit} (R² {r['model']['r2']:.2f}); "
                     f"without training type {r['model_without_training_type']['mae']:.2f}; "
                     f"guess = my baseline {r['guess_baseline']['mae']:.2f}; "
                     f"guess = last night {r['guess_last_night']['mae']:.2f}")
    for m, unit in [("hrv", "ms"), ("rhr", "bpm")]:
        c = pd.read_csv(OUT / f"tables/model_coefficients_{m}.csv")
        lines += ["", f"What moves tonight's {m.upper()} ({unit} per unit, all nights):", ""]
        for _, r in c[c["term"] != "intercept"].iterrows():
            lines.append(f"- {names.get(r['term'], r['term'])}: {r['estimate']:+.2f} "
                         f"(95% CI {r['lo']:+.2f} to {r['hi']:+.2f})")

    # The checklist for reporting a fit, for the HRV model.
    h = md["hrv"]
    c = pd.read_csv(OUT / "tables/model_coefficients_hrv.csv").set_index("term")
    lines += ["", "## Reporting the HRV model", "",
              "| What a reader needs | The HRV model |", "| --- | --- |",
              "| the model | tonight's HRV = a + b1·baseline + b2·last night's HRV vs baseline + b3·last night's sleep"
              " + b4·last night's skin temperature + b5·day length + one shift per day type (hard, double, meet,"
              " holiday; rest is the reference) |",
              f"| the data | {h['n_train']} nights {h['train_first']} to {h['train_last']} to fit, "
              f"{h['n_test']} nights {h['test_first']} to {h['test_last']} to test; ill and Rest Mode nights left out |",
              f"| σ, and where it comes from | {h['sigma_train']:.1f} ms: the scatter of the misses on the "
              f"{h['n_train']} fitting nights ({h['n_parameters']} parameters) |",
              f"| the method | least squares; each ± is a 95% bootstrap interval ({a['bootstrap_samples']} resamples "
              f"of whole {a.get('bootstrap_unit', 'week')}s, seed {a['seed']}) |",
              f"| each parameter ± uncertainty, unit | hard day {c.loc['hard', 'estimate']:+.1f} ms "
              f"[{c.loc['hard', 'lo']:+.1f} to {c.loc['hard', 'hi']:+.1f}], double day {c.loc['double', 'estimate']:+.1f} ms "
              f"[{c.loc['double', 'lo']:+.1f} to {c.loc['double', 'hi']:+.1f}] compared with a rest day; all terms in the list above |",
              f"| how well it predicts | mean miss {h['model']['mae']:.1f} ms on the test nights; "
              f"guessing my baseline: {h['guess_baseline']['mae']:.1f} ms |",
              "| a figure | `fig09_predicted_vs_actual.png` (each test night against the perfect line), "
              "`fig10_what_moves_hrv.png` (each term with its ±) |",
              "| what the ± leaves out | (1) nights alike across more than a week (a whole training block, a season): "
              "drawing whole weeks only covers the likeness inside a week; (2) the ring's own measuring error; (3) the training "
              "actually done: the day type is the plan; (4) anything special about Sunday nights, since almost every "
              "rest day is a Sunday; (5) a model that is not a straight line or changes over the year |"]
    (OUT / "numbers_model.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
