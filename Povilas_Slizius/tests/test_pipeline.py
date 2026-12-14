"""Checks of the whole pipeline (reduce, clean, analyse, model, plots, report) on
fake data with known effects (see make_fake_data.py). Run from the project folder:

    python3 -m unittest discover tests
"""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(PROJECT / "scripts"))
import make_fake_data


class PipelineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        shutil.copytree(PROJECT / "scripts", cls.tmp / "scripts")
        shutil.copy(PROJECT / "config.json", cls.tmp / "config.json")
        make_fake_data.write(cls.tmp / "data/raw/oura")
        subprocess.run([sys.executable, str(cls.tmp / "scripts/reduce.py")], check=True, capture_output=True)
        shutil.rmtree(cls.tmp / "data/raw/oura")          # as on GitHub: only the reduced tables are there
        for script in ["clean.py", "analyse.py", "model.py", "plots.py", "report.py"]:
            subprocess.run([sys.executable, str(cls.tmp / "scripts" / script)], check=True,
                           capture_output=True)
        cls.summary = json.loads((cls.tmp / "results/summary.json").read_text(encoding="utf-8"))
        cls.model = json.loads((cls.tmp / "results/model_summary.json").read_text(encoding="utf-8"))
        cls.nights = pd.read_csv(cls.tmp / "data/processed/nights.csv", parse_dates=["wake_date"],
                                 index_col="wake_date")
        cls.days = pd.read_csv(cls.tmp / "data/processed/days.csv", parse_dates=["date"], index_col="date")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def test_one_main_night_per_morning_naps_ignored(self):
        self.assertTrue(self.nights.index.is_unique)
        self.assertGreater(self.nights["hrv"].min(), 30, "a 20 ms nap slipped in")

    def test_baseline_uses_only_earlier_nights(self):
        n = self.nights.asfreq("D")
        d = n.index[60]
        expected = n["hrv"].loc[d - pd.Timedelta(days=28): d - pd.Timedelta(days=1)].median()
        self.assertAlmostEqual(n.loc[d, "hrv_base"], expected, places=3)

    def test_labels(self):
        self.assertEqual(self.days.loc["2026-07-14", "planned"], "break")        # Tuesday in the holiday
        self.assertEqual(self.days.loc["2026-07-07", "planned"], "hard")         # a normal Tuesday
        self.assertTrue(self.days.loc["2026-02-11", "rest_mode"])
        # The night after Tuesday 7 July is the one that ends on Wednesday morning.
        self.assertEqual(self.days.loc["2026-07-07", "after_hrv"], self.nights.loc["2026-07-08", "hrv"])

    def test_all_figures_drawn(self):
        listed = [line.split()[0] for line in (PROJECT / "scripts/plots.py").read_text(encoding="utf-8").splitlines()
                  if line.startswith("fig") and ".png" in line.split()[0]]
        drawn = sorted(p.name for p in (self.tmp / "results/figures").glob("*.png"))
        self.assertEqual(sorted(listed), drawn)
        self.assertEqual(len(drawn), 10)

    def test_day_length_vilnius(self):
        from daylight import day_length_hours
        d = day_length_hours(pd.to_datetime(["2026-12-21", "2026-06-21"]), 54.6872)
        self.assertAlmostEqual(d.iloc[0], 7 + 13 / 60, delta=5 / 60)    # published: 7 h 13 min
        self.assertAlmostEqual(d.iloc[1], 17 + 18 / 60, delta=5 / 60)   # published: 17 h 18 min

    def test_model_finds_hard_day_effect(self):
        c = pd.read_csv(self.tmp / "results/tables/model_coefficients_hrv.csv").set_index("term")
        self.assertTrue(-11 < c.loc["hard", "estimate"] < -5)           # built in: -8 ms (-9 on Saturdays)
        self.assertTrue(c.loc["hard", "hi"] < 0)
        self.assertGreater(self.model["model"]["hrv"]["n_test"], 50)

    def test_reduced_data_holds_only_what_is_used(self):
        """The repository holds only data/oura/*.csv: a summary per night, swim start
        times and Rest Mode dates. No 5-minute heart rate, movement or ring IDs."""
        from reduce import REST_COLS, SLEEP_COLS, WORKOUT_COLS
        data = self.tmp / "data/oura"
        self.assertEqual(list(pd.read_csv(data / "sleep.csv").columns), SLEEP_COLS)
        workout = pd.read_csv(data / "workout.csv")
        self.assertEqual(list(workout.columns), WORKOUT_COLS)
        self.assertEqual(set(workout["activity"]), {"swimming"})           # only swims
        self.assertEqual(list(pd.read_csv(data / "rest_mode.csv").columns), REST_COLS)
        columns = set(pd.read_csv(data / "sleep.csv").columns)
        for raw_only in ["heart_rate", "hrv", "movement_30_sec", "sleep_phase_5_min", "ring_id", "id"]:
            self.assertNotIn(raw_only, columns)                            # the detailed series stay out
        self.assertFalse((self.tmp / "data/raw/oura").exists())           # the rest ran without the raw export

    def test_finds_the_fever(self):
        ill = self.nights.index[self.nights["ill"].astype(bool)]
        expected = pd.date_range("2026-03-03", "2026-03-06")
        self.assertTrue(expected.isin(ill).all(), "fever nights not flagged")
        self.assertLessEqual(len(ill), 6, "too many healthy nights flagged")
        self.assertEqual(self.nights.loc[expected, "ill_episode"].nunique(), 1)
        diff = self.summary["illness"]["ill_minus_normal_rhr_dev"]["diff"]
        self.assertTrue(4 < diff < 8)                                           # built in: +6 bpm
        self.assertGreater(self.summary["n_days_left_out_ill"], 0)
        breath = self.summary["illness"]["ill_minus_normal_breath_dev"]["diff"]
        self.assertTrue(1.0 < breath < 2.0)                                     # built in: +1.5 per min

    def test_timing_of_lowest_heart_rate(self):
        n = self.nights
        healthy = n.loc[~n["ill"].astype(bool), "low_hr_frac"]
        self.assertAlmostEqual(healthy.median(), 0.5, delta=0.05)               # built in: halfway
        fever = n.loc[pd.date_range("2026-03-03", "2026-03-06"), "low_hr_frac"]
        self.assertTrue((fever > 0.7).all())                                    # built in: 80% of the night

    def test_finds_the_built_in_effects(self):
        q1 = self.summary["q1"]
        self.assertTrue(-10 < q1["hrv_dev"]["hard_minus_rest"]["diff"] < -6)    # built in: -8 ms
        self.assertTrue(1 < q1["rhr_dev"]["hard_minus_rest"]["diff"] < 3)       # built in: +2 bpm
        self.assertLess(q1["hrv_dev"]["did_hard_vs_double"]["hi"], 0)           # survives the weekday control
        wake = self.summary["q2"]["wake_clock"]["diff"]
        self.assertTrue(-2.4 < wake < -1.9)                                     # built in: about -2.2 h


class NoHolidayTest(unittest.TestCase):
    """Someone else's data: a different week, no period without training and no meets.
    Every script must still run, and the report must say there is no control."""

    def test_runs_without_control_period(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            shutil.copytree(PROJECT / "scripts", tmp / "scripts")
            cfg = json.loads((PROJECT / "config.json").read_text(encoding="utf-8"))
            cfg["training"]["no_training"] = []
            cfg["training"]["meets_file"] = "data/raw/no_meets.csv"
            cfg["training"]["usual_week"] = {"Mon": "hard", "Tue": "double", "Wed": "rest", "Thu": "hard",
                                             "Fri": "double", "Sat": "hard", "Sun": "rest"}
            cfg["training"]["morning_practice"]["late_days"] = ["Thu"]
            (tmp / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
            make_fake_data.write(tmp / "data/raw/oura")
            for script in ["reduce.py", "clean.py", "analyse.py", "model.py", "plots.py", "report.py"]:
                r = subprocess.run([sys.executable, str(tmp / "scripts" / script)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, f"{script} failed:\n{r.stderr[-1500:]}")
            report = (tmp / "results/report.md").read_text(encoding="utf-8")
            self.assertIn("no control for weekday effects", report)
            self.assertIn("rest Wed/Sun", report)
            self.assertNotIn("meets", report.split("## Findings")[0])
            numbers = (tmp / "results/numbers.md").read_text(encoding="utf-8")
            self.assertIn("early (Tue/Fri 06:00)", (tmp / "results/tables/night_before_morning_practice.csv").read_text(encoding="utf-8"))
            self.assertIn("Mon/Tue/Thu/Fri/Sat minus Wed/Sun", numbers)
        finally:
            shutil.rmtree(tmp)


class WeekBootstrapTest(unittest.TestCase):
    """Nights alike within a week are not independent: drawing whole weeks must
    give a wider interval than drawing single nights (Lecture 9: days vs years)."""

    def test_weeks_give_honest_intervals(self):
        sys.path.insert(0, str(PROJECT / "scripts"))
        from analyse import Stats
        rng = np.random.default_rng(1)
        dates = pd.date_range("2026-01-05", periods=52 * 7, freq="D")      # 52 weeks, Monday start
        week_level = np.repeat(rng.normal(0, 5, 52), 7)                     # every week has its own level
        x = pd.Series(week_level + rng.normal(0, 1, len(dates)), index=dates)
        by_night = Stats(2000, 7, "night").mean_ci(x)
        by_week = Stats(2000, 7, "week").mean_ci(x)
        self.assertAlmostEqual(by_night["mean"], by_week["mean"])           # same estimate
        width_night, width_week = by_night["hi"] - by_night["lo"], by_week["hi"] - by_week["lo"]
        self.assertGreater(width_week / width_night, 2)                     # about sqrt(7) wider


if __name__ == "__main__":
    unittest.main()
