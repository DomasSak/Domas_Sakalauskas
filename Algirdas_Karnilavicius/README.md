# When are road crashes in France most likely and most deadly?

Project for CERN Methods of Data Analysis by Algirdas Karnilavičius, VU FF. 

## Topics
When do road crashes in France happen, how random they are and in which conditions are they deadlier

## Data 

Data is taken from source below.

Annual Road Traffic Injury Databases - Years 2005 to 2025: https://data.europa.eu/data/datasets/53698f4ca3a729239d2036df?locale=en

French national road accident database (BAAC), Ministère de l'Intérieur, Licence Ouverte (landing page and the data itself):
https://www.data.gouv.fr/datasets/bases-de-donnees-annuelles-des-accidents-corporels-de-la-circulation-routiere-annees-de-2005-a-2025.
The data is downloaded with a script, not stored in this repository.

This project uses the years 2019 – 2025.
Earlier years are left out because the file format and several codes changed in 2019, so 2005 – 2018 cannot be combined with later years without recoding them.

 The settings are in `src/config.py`, used to change which year or table you want to download the data from:
- `YEARS`: the years that are downloaded
- `TABLES`: the three files used for each year:
  - `characteristics` (caract): when and where the crash happened, lighting and weather
  - `places` (lieux): the road, including its surface. Some crashes are listed on several roads; `clean_data.py` keeps the first road's surface for each crash.
  - `road_users` (usagers): the people involved, including injury severity
- `FILES`: the download link for each year and table

## How to run

Tested with Python 3.12. Create the environment with `py -3.12 -m venv .venv` and activate it with `.venv\Scripts\activate`.
Run everything at once with `python run_all.py`, or step by step:

1. `pip install -r requirements.txt` installs the required libraries.
2. `python src/download.py` downloads the data into data/raw.
3. `python src/clean_data.py` cleans the data into data/processed/crashes.csv (382,721 crashes, one row per crash).
4. `python src/timing.py` makes the hour, weekday, crashes-per-day, season and minute figures (crashes_per_hour.png, crashes_per_weekday.png, crashes_per_day.png with 2023 day by day and a chance-alone band, season.png, crashes_per_minute.png) in results/figures and writes every fitted number to results/numbers.txt.
5. `python src/deadliness.py` makes fatal_share_lighting.png and fatal_share_surface.png and writes results/deadliness.txt.
6. `python src/trend.py` makes crashes_per_year.png and writes results/trend.txt.
7. `pytest tests` checks that the maths functions in src/stats.py give known answers.

## Results

Most numbers come from results/numbers.txt, results/deadliness.txt and results/trend.txt (± is one standard error). 2020 is left out of the per-day, season and trend fits because of the COVID lockdowns.

### When are crashes most likely?
- The busiest hour is 17:00–17:59 (32,825 crashes). Against "every hour equal", χ² = 108,553/23, so the pattern is not chance.
- The evening peak is at 17:33 ± 18 min on weekdays and 17:39 ± 18 min at weekends. The ± is how much the peak moves between five fits with different shapes and windows.
- Friday has the most crashes (63,051) and Sunday the fewest (46,189); χ² = 2,840/6.
- A typical day has 153 crashes with a spread of 30, while chance alone would give 12. Even similar days (Tuesday–Thursday in October) spread by 26 against 13, so the calendar, not chance, drives most day-to-day differences.
- Over the year there are 152 crashes a day on average, swinging by ± 15. The fitted cosine is lowest in winter and peaks around 7 August, but the data does not follow it: January has the fewest crashes (130 a day), June the most (181), and August drops to 141, 30 error bars below the fit, possibly because commuting stops during the summer holidays. The cosine does not fit (χ² = 1,643/9).
- Police often round the crash time: 27 % of crashes are written at :00 or :30, where exact times would give 3 %. That is why the analysis uses whole hours.

<p>
  <img src="results/figures/crashes_per_hour.png" alt="Crashes per hour" width="49%">
  <img src="results/figures/crashes_per_weekday.png" alt="Crashes per weekday" width="49%">
</p>
<p>
  <img src="results/figures/crashes_per_day.png" alt="Crashes per day, 2023" width="100%">
</p>
<p>
  <img src="results/figures/season.png" alt="Season" width="49%">
  <img src="results/figures/crashes_per_minute.png" alt="Crashes per minute" width="49%">
</p>

### When are crashes most deadly?
- On unlit roads at night 12.98 ± 0.16 % of crashes kill someone, against 4.96 ± 0.04 % in daylight and 3.59 ± 0.08 % on lit roads at night. Unlit roads are mostly fast rural roads, so darkness and speed cannot be separated with this data.
- Unlit-night crashes are mostly outside towns: 78 % of them, against 36 % in daylight and 9 % on lit roads at night. This is a likely reason they are deadlier.
- On snow or ice 7.99 ± 0.61 % of crashes are fatal, against 5.69 ± 0.04 % on dry roads. Wet roads (5.87 ± 0.09 %) are not clearly different from dry ones.

<p>
  <img src="results/figures/fatal_share_lighting.png" alt="Fatal share by lighting" width="49%">
  <img src="results/figures/fatal_share_surface.png" alt="Fatal share by road surface" width="49%">
</p>

### Are roads getting safer?
- Without 2020, crashes fall by 670 ± 172 a year (about 1.2 % a year), but a straight line fits poorly (χ² = 49/4): 2025 is back above the line (pull +4.5). 2020 lies 44 error bars below it.

<p>
  <img src="results/figures/crashes_per_year.png" alt="Crashes per year" width="60%">
</p>

### Limitation
The data contains only crashes, not how many cars were on the road, so a busy time can't be told apart from a dangerous one. The fatal shares avoid this problem, because they don't depend on the amount of traffic.

