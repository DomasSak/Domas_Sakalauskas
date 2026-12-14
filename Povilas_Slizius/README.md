# Does my training show up in my body?

Hard swim sessions, morning practices, HRV and heart rate during sleep, from one year of my own Oura Ring data (29 November 2025 to 5 December 2026).

- **One-page report:** [`results/report.md`](results/report.md)
- **Video (36 s):** [`project_video.mp4`](project_video.mp4)
- **Figures:** [`results/figures/`](results/figures/)

## Questions

1. After a hard training day, is that night's HRV lower and resting heart rate (RHR, Oura's lowest heart rate of the night) higher than my own baseline? Does the average heart rate through the night agree?
2. How do morning practices change my sleep the night before (wake time, sleep length) and the night after?
3. Can illness be seen in the data (skin temperature, breathing rate, heart rate)?
4. Can tonight's HRV and RHR be predicted in the evening from what is already known?

## Data

- **Oura Ring** (`data/oura/`): three small tables made by `scripts/reduce.py` from my own Oura export, with only what the analysis uses:
  - `sleep.csv`: one row per night (372): bed and wake time, sleep length, average HRV, lowest and average heart rate, breathing rate, efficiency, readiness score, skin temperature, and when in the night the heart rate was lowest. Naps are not included.
  - `workout.csv`: the start time of each swim Oura detected (all other workouts are left out).
  - `rest_mode.csv`: the Rest Mode periods (days I was ill or resting).

  The raw export it comes from (`data/raw/oura/*.json`, downloaded with `scripts/oura_script.py`) is **not in the repository**; only its `manifest.json` (row counts and checksums of the download) is. See *Data and privacy* below.
- **Meets** (`data/raw/meets.csv`): the 13 meets I swam since November 2025 (dates from my Swimcloud profile). Meet days are their own day type, not hard/double/rest.
- **Day length** in Vilnius, one input of the prediction model, calculated for every date from the sun's position (`scripts/daylight.py`, no download; checked against published values: 7 h 13 min on 21 December, 17 h 18 min on 21 June).
- **Training schedule** (`config.json`): Tue/Thu/Sat **hard** (hardest sets; Tue/Thu evening, Sat morning), Mon/Wed/Fri **double** (06:00 and 17:00, easier), Sun **rest** (`usual_week`). Which days have a morning practice is set in `morning_practice`: every double day at 06:00, and the hard Saturday at 08-09. No training 13 July to 16 August 2026 (holiday): the control period (`no_training`). Days that differ from the usual week can be listed in `data/raw/training_exceptions.csv` (`date,day_type,note`).

## Data and privacy

The raw Oura export is a year of my own health data in detail: heart rate and HRV every 5 minutes, movement every 30 seconds and sleep phases for 752 sleep periods (3.2 MB). This repository is public, and the analysis needs only a summary per night, so the raw export stays on my computer (`.gitignore`), and `reduce.py` writes the reduced tables in `data/oura/` (about 70 KB), which are committed:

| | Raw export (not committed) | `data/oura/` (committed) |
|---|---|---|
| sleep | every sleep period with its 5-minute heart rate and HRV, 30-second movement, sleep phases, ring ID | one row per night, 13 summary columns |
| workouts | every workout with distance, calories, intensity | start times of swims only |
| Rest Mode | periods with episodes | start and end |

Everything from `clean.py` on reads only `data/oura/`, so the project rebuilds from the repository alone; a test runs the whole analysis with the raw export deleted. The one value that needs the 5-minute heart rate (when in the night it was lowest) is worked out in `reduce.py`, and only that number is kept.

## Left out, and why

Every count is written by `analyse.py` to the end of `results/numbers.md`.

- **7 of 372 days** have no night recorded after them (ring not worn or not charged); they drop out of every comparison.
- **12 probably-ill nights** (3 illnesses) and the **15 days next to them** are left out of the training and morning comparisons; the main results are repeated once with them kept in, as a check.
- **0 days in Rest Mode.** The only Rest Mode period in the data was switched off the moment it started, so `clean.py` treats it as switched on by mistake.
- **32 meet days** are their own day type, counted neither as training nor as rest.
- **146 of 258 planned training days** (hard and double days; meet days not counted) had a swim seen by Oura. The main tables use the plan; the `confirmed_only` tables repeat them on the seen days only.
- **67 of 130 planned 06:00 mornings** count as practice mornings: only those with the swim seen (see Method).
- **Naps** are not used: each morning gets one main sleep.

## How to run

Nothing needs downloading: the reduced data the analysis uses is in `data/oura/`.

```bash
git clone https://github.com/slizius/2026_FF_Student_Projects.git
cd 2026_FF_Student_Projects/Povilas_Slizius
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
bash scripts/rebuild.sh
python3 -m unittest discover tests
```

What each line does:

1. `git clone` and `cd`: download the repository and go into this project's folder.
2. `python3 -m venv .venv` and `source .venv/bin/activate`: a clean Python environment (optional, but it shows that nothing outside `requirements.txt` is needed).
3. `pip install -r requirements.txt`: installs pandas, numpy and matplotlib in the exact versions used.
4. `bash scripts/rebuild.sh`: rebuilds `data/processed/` and everything in `results/`. It ends with `Report written to results/report.md`.
5. `python3 -m unittest discover tests`: optional, 14 checks, about 15 s. It ends with `OK`.

Tested with Python 3.12, 3.13 and 3.14 (the course's version): the results come out byte for byte the same on all three.

**On Windows**, use Git Bash (it comes with Git) and type `python` where the lines above say `python3`; the environment is activated with `source .venv/Scripts/activate` instead of `source .venv/bin/activate`. `rebuild.sh` finds the right Python by itself.

With conda instead: `conda env create -f environment.yml && conda activate training-recovery`.

To check reproducibility: delete `data/processed/` and `results/`, run `bash scripts/rebuild.sh` again, and the same numbers and figures come back.

`rebuild.sh` runs five scripts in order and rewrites `data/processed/` and `results/`, which can be deleted at any time:

| Script | Reads | Writes |
|---|---|---|
| `clean.py` | `data/oura/` + `config.json` | `data/processed/nights.csv`, `days.csv` |
| `analyse.py` | `data/processed/` | `results/summary.json`, `results/numbers.md`, `results/tables/` |
| `model.py` | `data/processed/days.csv` | `results/model_summary.json`, `results/numbers_model.md`, `results/tables/` |
| `plots.py` | `data/processed/`, `results/` | `results/figures/fig01`–`fig10`, numbered in the order of the story (list below) |
| `report.py` | `results/` | `results/report.md`, the one-page report |

Two scripts come before this and are run only when new data is downloaded, because they need my Oura account and the raw export: `oura_script.py` downloads it to `data/raw/oura/`, and `reduce.py` writes the reduced tables to `data/oura/`.

## Results

All numbers below come from `results/numbers*.md`; the [one-page report](results/report.md) has the same findings with confidence intervals.

1. **Training lowers HRV, the rest day restores it.** After a training day HRV is about 5 ms lower and the lowest heart rate about 2 bpm higher than after Sunday rest; the average heart rate agrees. The holiday control shows it is training, not the weekday. Hard and double days do not differ. ([fig03](results/figures/fig03_weekend_slopes.png), [fig02](results/figures/fig02_every_night.png))
2. **A 06:00 practice costs about 1 h 25 min of sleep** the night before: I wake about 3 h earlier but go to bed only about 1 h 20 min earlier. ([fig04](results/figures/fig04_sleep_diary.png))
3. **Illness shows in skin temperature and heart rate, hardly in HRV.** Three illnesses; the lowest heart rate was about 7 bpm higher. Breathing was about 0.9 per minute faster, but with only three illnesses that is not clear. ([fig06](results/figures/fig06_illness_episodes.png), [fig08](results/figures/fig08_illness_fingerprint.png))
4. **Explaining is not predicting.** Training clearly lowers HRV on average (a hard day about −6 ms), but single nights cannot be predicted better than my baseline. ([fig09](results/figures/fig09_predicted_vs_actual.png), [fig10](results/figures/fig10_what_moves_hrv.png))

## Figures

| # | File | Shows |
|---|---|---|
| 1 | `fig01_calendar` | HRV the night after every day of the year: lower after training than after rest |
| 2 | `fig02_every_night` | every night by day type: HRV, lowest and average heart rate |
| 3 | `fig03_weekend_slopes` | every training weekend: HRV jumps after the rest day |
| 4 | `fig04_sleep_diary` | a 06:00 practice costs about 1 h 25 min of sleep |
| 5 | `fig05_week_dumbbell` | before 06:00 practices I get up much earlier, but go to bed only a little earlier |
| 6 | `fig06_illness_episodes` | the three illnesses: temperature, breathing, heart rate, HRV |
| 7 | `fig07_temp_vs_heart_rate` | warm nights come with a higher heart rate |
| 8 | `fig08_illness_fingerprint` | when ill, skin temperature and heart rate react most, HRV hardly |
| 9 | `fig09_predicted_vs_actual` | the model cannot predict single nights |
| 10 | `fig10_what_moves_hrv` | but a hard day clearly lowers HRV on average |

## Method

- **One night per morning.** Each night is dated by the morning I woke up (from the sleep's end time), so "the night after Tuesday" is the sleep that ends on Wednesday morning. Oura's main sleep (`long_sleep`) is used; naps are not used.
- **Personal baseline.** HRV differs a lot between people and drifts over the year, so every night is compared with the median of my previous 28 healthy nights (the night itself and ill nights excluded).
- **Illness detection.** Oura measures skin temperature as degrees above my own normal. A night is *probably ill* when it is at least +0.5 °C warmer on 2 or more nights in a row, or +1.0 °C on a single night (one mildly warm night is more often a warm room or a late meal). Days next to an ill night are left out of the comparisons, and the main results are repeated with them kept in as a check. Thresholds are in `config.json`.
- **Day labels** come from the usual week. A swim detected by Oura marks a day as confirmed; the `confirmed_only` tables repeat the analysis on those days only.
- **Morning practices** count only when Oura saw the morning swim. On planned 06:00 days with no swim seen I usually woke around 08:00, so I probably skipped those; counting them would hide most of the effect. The table `night_before_morning_practice_as_planned.csv` shows the result if every planned morning is counted.
- **Heart rate during sleep.** The lowest heart rate of the night is the main measure (Oura calls it resting heart rate); the average through the night is a check. **When the lowest point came** is taken from the heart rate Oura stores every 5 minutes, smoothed over 15 minutes, as a fraction of the night (0 = falling asleep, 1 = waking up).
- **Breathing rate** (breaths per minute during sleep) is compared between ill and healthy nights. The **illness fingerprint** puts every signal on one scale: how far it moves on ill nights, in standard deviations of healthy nights.
- **Control.** In the holiday the same weekdays had no training. If Tue/Thu/Sat nights also look different there, it is a weekday effect (weekend, timetable), not training. The "weekday effect removed" number subtracts it (difference in differences).
- **Prediction model.** A linear model predicts tonight's HRV (and RHR) from what is known in the evening: my baseline, last night's value, sleep length and skin temperature, today's day length and today's day type. It is fitted on nights before 1 September 2026 and tested on the nights after, against two simple guesses (my baseline; last night's value). The full report of the model, in the order of Lecture 9's checklist (model, data, σ and where it comes from, method, parameters with ±, figure, and what the ± leaves out), is at the end of `results/numbers_model.md`.
- **Uncertainty.** Every mean has a 95% bootstrap confidence interval (5000 resamples, fixed seed, so every run gives the same numbers). Neighbouring nights are alike (a tired week gives seven tired nights, and last night's HRV carries into tonight's), so single nights are not independent measurements. The bootstrap therefore draws **whole weeks** (Monday to Sunday) and keeps every night of a drawn week together (a block bootstrap), in `analyse.py` and `model.py`. A difference such as training minus rest is taken inside the same drawn weeks; the training period and the holiday are drawn separately. On test data with weekly ups and downs this gives intervals about √7 wider than drawing single nights (`WeekBootstrapTest`). `"bootstrap_unit": "night"` in `config.json` gives the old intervals, for comparison.

## Limitations

- The day type is the planned one: some days differed from the usual week, and Oura saw a swim on only about half of the planned training days (exact count in `results/report.md`).
- The schedule repeats every week, so the 2nd and 3rd night after a hard day are also the nights after the next days' practices.
- The holiday was travel: different beds, time zones and habits also change sleep, so it is an imperfect control, and it has only five weeks (minus a 3-day meet in the middle).
- Drawing whole weeks covers nights that are alike inside a week, not likeness over longer stretches (a training block, a season). The illness results rest on only three illnesses, so their intervals are wide, and the faster breathing is not clear.
- The project reports many 95% intervals, so by chance about 1 in 20 could exclude 0 even without a real effect; a single interval that only just excludes 0 is a hint, not a finding.
- Oura's HRV and heart rate are estimates from a ring, not a medical ECG.

## Tests

```bash
python3 -m unittest discover tests
```

`test_pipeline.py` writes fake Oura files with known built-in effects (hard day: HRV −8 ms, RHR +2 bpm; waking about 2 h earlier before 06:00 practice; a Saturday-only weekday effect; a 4-night fever with faster breathing and the lowest heart rate late in the night; afternoon naps and dozing before bed that must not replace the main night) and checks that the analysis finds them. It also runs the full pipeline, report included, and checks that every figure listed in `plots.py` is drawn. A second run uses a different week with no holiday and no meets, as for someone else's data, and checks that every script still runs and the report says there is no control. A third test makes nights that are alike within each week and checks that drawing whole weeks gives a wider, honest interval than drawing single nights. The pipeline tests start from fake raw files, run `reduce.py`, delete the raw files, and run the rest, so they also check that the analysis needs only `data/oura/`; one test checks that the reduced tables hold only the columns listed in *Data and privacy*. `test_oura_script.py` runs the downloader against a fake Oura server. Neither needs real data or a network.

## Folder layout

```text
Povilas_Slizius/
├── README.md                  project description, how to run, results
├── config.json                all settings: dates, training week, thresholds, seed
├── requirements.txt           packages for pip (pandas, numpy, matplotlib)
├── environment.yml            the same for conda
├── .gitignore                 what git never uploads (.env, data/processed/, …)
├── .env.example               blank template for the Oura app keys
├── project_video.mp4          the 36-second video
│
├── data/
│   ├── oura/                  reduced Oura data, made by reduce.py (committed)
│   │   ├── sleep.csv              one row per night, 13 summary columns
│   │   ├── workout.csv            start times of swims
│   │   └── rest_mode.csv          ill / rest periods
│   ├── raw/                   input data, never edited
│   │   ├── meets.csv              13 competitions
│   │   └── oura/
│   │       ├── *.json             the raw Oura export (only on my computer, not committed)
│   │       └── manifest.json      row counts + checksums of the download
│   │
│   └── processed/             made by clean.py (not on GitHub)
│       ├── nights.csv             one row per night
│       └── days.csv               one row per day, night before + after
│
├── scripts/
│   ├── rebuild.sh             runs steps 1–5 with one command
│   ├── clean.py           1   raw → processed tables
│   ├── analyse.py         2   training, morning practice, illness
│   ├── model.py           3   prediction model
│   ├── plots.py           4   draws the 10 figures
│   ├── report.py          5   writes the one-page report
│   ├── reduce.py              raw Oura export → data/oura/ (after a download)
│   ├── daylight.py            helper: day length in Vilnius
│   ├── week.py                helper: the training week from config.json
│   └── oura_script.py         downloads the Oura data (separate step)
│
├── results/
│   ├── report.md              one-page report
│   ├── numbers.md             all numbers from analyse.py
│   ├── numbers_model.md       all numbers from model.py
│   ├── summary.json           ┐ the same numbers,
│   ├── model_summary.json     ┘ machine-readable
│   ├── tables/                12 CSV tables
│   └── figures/               10 figures, fig01 … fig10
│
└── tests/
    ├── make_fake_data.py      fake Oura data with known effects
    ├── test_pipeline.py       12 checks: does the analysis find them?
    └── test_oura_script.py    2 checks: downloader vs a fake Oura server
```

## Running it on someone else's Oura data

Work in a copy of the folder, because a run overwrites `data/raw/oura/` and `results/`.

1. Get Oura access for that person (see the next section) and put their Client ID and Secret into `.env`.
2. In `config.json`, set their dates (`oura.start_date`, `end_date`), their week (`training.usual_week`: `hard`, `double` or `rest` for each day), their morning practices (`morning_practice`), a period without training if there was one (`no_training`, or `[]`), their sport as Oura names it (`swim_activity`, e.g. `running`), their city's `latitude`, and `model.test_from` (about two thirds into their date range).
3. Replace `data/raw/meets.csv` with their competitions, or keep only the header line.
4. `python3 scripts/oura_script.py --login` downloads their data, and `python3 scripts/reduce.py` makes the reduced tables in `data/oura/`. `--login` makes them log in, instead of reusing the saved login in `.secrets/`.
5. `bash scripts/rebuild.sh`.

Without a period free of training the analysis still runs, but there is no control for weekday effects, and the report says so. It needs at least a few months of data: the baseline needs 14 earlier nights, and the model needs nights on both sides of `test_from`. Some figure titles and the report's wording (swimming, the Saturday-Sunday-Monday weekend in `fig03`) are written for my week.

## Getting the Oura data again (optional)

Needs an active Oura Membership and an Oura API application (<https://developer.ouraring.com/applications>, redirect URI `http://localhost:8765/callback`). Copy `.env.example` to `.env`, fill in the Client ID and Secret, then run `python3 scripts/oura_script.py`. The first run opens a browser to log in. Then `python3 scripts/reduce.py` makes the reduced tables in `data/oura/` from the new download. `.env`, `.secrets/` and the raw export are never committed.
